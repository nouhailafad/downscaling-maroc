"""Validation : mesurer chaque méthode sur des années qu'elle n'a jamais vues.

Quatre découpages : apprendre sur 1981-2000 et tester sur 2001-2014, puis trois blocs tour à tour.
Le score (compétence) dit si la méthode est bonne. Les barrières disent si elle est acceptable.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass

import numpy as np
import pandas as pd
import xarray as xr

from src.config import charger_config, dossier_donnees
from src.donnees.masques import vers_points
from src.donnees.preparation import ERA5, ouvrir_prepare
from src.science.bcsd import BcsdIndisponible, corriger_bcsd
from src.science.execution import _cle, executer, points_de_calcul
from src.science.metriques import (
    biais_saisonnier,
    competence,
    ecart_jours_humides,
    ecart_signal,
    erreur_distribution,
    erreurs_extremes,
)
from src.science.moteur import Correction, apprendre, reglages_moteur

VERSION_VALIDATION = 1
REFERENCE = "interpolation"
EXTREMES = {"tasmax": ("TXx", "TX35"), "pr": ("RX1", "CDD")}
COLONNES = ["methode", "biais", "distribution", "extremes", "global", "ecart_signal", "ecart_jours_humides", "maximum", "barrieres"]


@dataclass(frozen=True)
class Decoupage:
    """Années pour apprendre et années pour tester. Elles ne se mélangent jamais."""

    nom: str
    apprentissage: tuple[int, ...]
    test: tuple[int, ...]

    def __post_init__(self):
        communes = set(self.apprentissage) & set(self.test)
        if communes:
            raise ValueError(f"Découpage « {self.nom} » : années communes {sorted(communes)}.")


def decoupages() -> list[Decoupage]:
    v = charger_config()["validation"]
    (a0, a1), (t0, t1) = v["apprentissage"], v["test"]
    liste = [Decoupage("récent", tuple(range(a0, a1 + 1)), tuple(range(t0, t1 + 1)))]
    toutes = [y for a, b in v["blocs"] for y in range(a, b + 1)]
    for a, b in v["blocs"]:
        test = tuple(range(a, b + 1))
        liste.append(Decoupage(f"bloc {a}-{b}", tuple(y for y in toutes if y not in test), test))
    return liste


def garder_annees(da: xr.DataArray, annees: tuple[int, ...]) -> xr.DataArray:
    return da.isel(time=np.isin(da.time.dt.year.values, annees))


def apprendre_decoupage(ref: xr.DataArray, passe: xr.DataArray, methode: str, variable: str, d: Decoupage,
                        reglages: dict | None = None) -> Correction:
    """Apprend seulement sur les années d'apprentissage."""
    return apprendre(methode, garder_annees(ref, d.apprentissage), garder_annees(passe, d.apprentissage), variable, reglages)


def mesurer_decoupage(ref: xr.DataArray, passe: xr.DataArray, methode: str, variable: str, d: Decoupage,
                      reglages: dict | None = None) -> dict[str, float]:
    """Erreurs sur les années de test, face à ERA5."""
    corrige = apprendre_decoupage(ref, passe, methode, variable, d, reglages).appliquer(garder_annees(passe, d.test))
    return mesurer_erreurs(corrige, garder_annees(ref, d.test), variable)


def mesurer_erreurs(corrige: xr.DataArray, vrai: xr.DataArray, variable: str) -> dict[str, float]:
    m = {"biais": biais_saisonnier(corrige, vrai), "distribution": erreur_distribution(corrige, vrai),
         **erreurs_extremes(corrige, vrai, variable), "maximum": float(corrige.max()), "vides": float(corrige.isnull().sum())}
    if variable == "pr":
        m["ecart_jours_humides"] = ecart_jours_humides(corrige, vrai, charger_config()["downscaling"]["jour_humide_mm"])
    return m


def _signal(modele: str, variable: str, methode: str, reglages: dict) -> tuple[float, float]:
    """(pire déformation du changement parmi les quatre futurs, maximum atteint). Apprentissage sur tout le passé."""
    brut = executer(modele, variable, REFERENCE, cache=False)
    r = brut if methode == REFERENCE else executer(modele, variable, methode, reglages)
    pire = max(ecart_signal(brut.passe, brut.futurs[f], r.passe, r.futurs[f], variable) for f in brut.futurs)
    return pire, max(float(x.max()) for x in (r.passe, *r.futurs.values()))


def chemin_validation(modele: str, variable: str, methode: str, reglages: dict | None = None):
    cle = _cle(modele, variable, methode, reglages_moteur(None if methode == "BCSD" else reglages), points_de_calcul("zones"))
    plan = json.dumps([VERSION_VALIDATION, [(d.nom, d.test) for d in decoupages()]])
    return dossier_donnees() / "corrige" / f"validation_{modele}_{variable}_{methode}_{cle}_{hashlib.sha256(plan.encode()).hexdigest()[:6]}.json"


def valider(modele: str, variable: str, methode: str, reglages: dict | None = None, cache: bool = True) -> dict:
    """Toutes les mesures d'un modèle avec une méthode : {"decoupages": {nom: erreurs}, "ecart_signal": ..., "maximum": ...}."""
    r = reglages_moteur(None if methode == "BCSD" else reglages)
    chemin = chemin_validation(modele, variable, methode, reglages)
    if cache and chemin.exists():
        try:
            return json.loads(chemin.read_text(encoding="utf-8"))
        except ValueError:
            pass                                                        # fichier abîmé : on recalcule
    masque = points_de_calcul("zones")
    ref, passe = (vers_points(ouvrir_prepare(s, variable), masque) for s in (ERA5, modele))
    if methode == "BCSD":                                               # les quatre découpages en un seul appel
        a, b = charger_config()["periodes"]["passe"]
        taches = [{"apprentissage": d.apprentissage, "experience": "historical", "debut": a, "fin": b, "garder": d.test} for d in decoupages()]
        mesures = {d.nom: mesurer_erreurs(y, garder_annees(ref, d.test), variable)
                   for d, (y, _) in zip(decoupages(), corriger_bcsd(modele, variable, taches, masque), strict=True)}
    else:
        mesures = {d.nom: mesurer_decoupage(ref, passe, methode, variable, d, r) for d in decoupages()}
    signal, maximum = _signal(modele, variable, methode, r)
    resultat = {"decoupages": mesures, "ecart_signal": signal, "maximum": max(maximum, *(m["maximum"] for m in mesures.values()))}
    if cache:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        provisoire = chemin.with_suffix(f".{os.getpid()}.tmp")
        provisoire.write_text(json.dumps(resultat), encoding="utf-8")
        os.replace(provisoire, chemin)
    return resultat


def _competences(mesures: dict, reference: dict, variable: str) -> dict[str, float]:
    """Compétence de chaque mesure, sur la somme des erreurs des quatre découpages, puis score global."""
    def comp(nom: str) -> float:
        erreur, base = (sum(m[nom] for m in x["decoupages"].values()) for x in (mesures, reference))
        return competence(erreur, base) if base > 0 else (0.0 if erreur == 0 else -1.0)

    c = {"biais": comp("biais"), "distribution": comp("distribution"),
         "extremes": float(np.mean([comp(e) for e in EXTREMES[variable]]))}
    poids = charger_config()["validation"]["poids"]
    c["global"] = sum(poids[k] * c[k] for k in poids)
    return c


def barrieres(ligne: dict, variable: str) -> list[str]:
    """Liste des échecs. Vide : la méthode est acceptée."""
    c = charger_config()
    s, limite = c["validation"]["seuils"][variable], c["qualite"][variable]["max"]
    unite, mesure = ("°C", "°C") if variable == "tasmax" else ("points", "mm")
    echecs = []

    def fr(x: float) -> str:
        return f"{x:.2f}".replace(".", ",")

    if not np.isfinite(ligne["global"]) or ligne.get("vides", 0) > 0:
        echecs.append("valeurs vides")
    if ligne["global"] < s["competence_min"]:
        echecs.append(f"compétence {fr(ligne['global'])} < {fr(s['competence_min'])}")
    if ligne["ecart_signal"] > s["ecart_signal_max"]:
        echecs.append(f"signal déformé de {fr(ligne['ecart_signal'])} {unite}, limite {fr(s['ecart_signal_max'])}")
    if variable == "pr" and ligne["ecart_jours_humides"] > s["ecart_jours_humides_max"]:
        echecs.append(f"jours humides faux de {fr(ligne['ecart_jours_humides'])} points, limite {fr(s['ecart_jours_humides_max'])}")
    if ligne["maximum"] > limite:
        echecs.append(f"valeur impossible : {ligne['maximum']:.0f} {mesure}")
    return echecs


def lignes_affichables(t: pd.DataFrame) -> list[dict]:
    """Le tableau des scores en simples nombres, pour l'état partagé et l'interface."""
    nombres = ("biais", "distribution", "extremes", "global", "ecart_signal")
    return [{"methode": x["methode"], **{c: round(float(x[c]) + 0.0, 3) for c in nombres if c in x}, "barrieres": x["barrieres"]} for x in t.to_dict("records")]


def scores_modele(modele: str, variable: str, methodes: list[str], reglages: dict | None = None) -> pd.DataFrame:
    """Une ligne par méthode, pour un seul modèle."""
    reference = valider(modele, variable, REFERENCE)
    lignes = []
    for methode in methodes:
        m = reference if methode == REFERENCE else valider(modele, variable, methode, reglages)
        humides = [x.get("ecart_jours_humides", 0.0) for x in m["decoupages"].values()]
        lignes.append({"modele": modele, "methode": methode, **_competences(m, reference, variable), "ecart_signal": m["ecart_signal"],
                       "ecart_jours_humides": float(np.mean(humides)), "maximum": m["maximum"],
                       "vides": sum(x["vides"] for x in m["decoupages"].values())})
    return pd.DataFrame(lignes)


def tableau_scores(variable: str, modeles: list[str], methodes: list[str] | None = None, reglages: dict | None = None) -> pd.DataFrame:
    """Scores moyens sur les modèles, une ligne par méthode, avec les barrières. Lu par l'agent Downscaler.

    Dans `resultat.attrs` : « detail », les lignes par modèle, et « alertes », par exemple si BCSD ne peut pas tourner.
    """
    methodes, alertes = list(methodes or charger_config()["methodes"]), []
    if "BCSD" in methodes:
        try:
            for m in modeles:
                valider(m, variable, "BCSD")
        except BcsdIndisponible as e:
            methodes.remove("BCSD")
            alertes.append(f"BCSD absente de la comparaison. {e}")
    detail = pd.concat([scores_modele(m, variable, methodes, reglages) for m in modeles], ignore_index=True)
    moyennes = detail.drop(columns=["modele", "maximum", "vides"]).groupby("methode", sort=False).mean()
    moyennes["maximum"] = detail.groupby("methode", sort=False).maximum.max()
    moyennes["vides"] = detail.groupby("methode", sort=False).vides.sum()
    t = moyennes.reset_index()
    t["barrieres"] = ["référence" if ligne["methode"] == REFERENCE else " ; ".join(barrieres(ligne, variable)) or "OK"
                      for ligne in t.to_dict("records")]
    t = t[COLONNES]
    t.attrs |= {"detail": detail.to_dict("records"), "alertes": alertes}
    return t

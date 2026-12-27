"""Note les modèles mondiaux sur le passé, face à ERA5. Ce tableau est lu par l'agent Collecteur.

Cinq critères, avec les poids de config.yaml. Les mesures brutes sont gardées à côté du score :
un score seul cache la taille réelle des erreurs.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from src.config import charger_config, dossier_donnees
from src.donnees.climatologie import JOURS_DU_MOIS, moyenne_annuelle, sur_grille_fine
from src.donnees.manifeste import lire_manifeste, statut_modele
from src.donnees.masques import masque_zone, moyenne_masque, points_utiles
from src.donnees.preparation import ERA5, ouvrir_prepare

# critère → colonne de la mesure brute, et sens : une erreur doit être petite, une corrélation grande
CRITERES = {
    "cycle_tasmax": ("erreur_cycle_tasmax", "petit"),
    "cycle_pr": ("erreur_cycle_pr", "petit"),
    "carte_tasmax": ("correlation_tasmax", "grand"),
    "carte_pr": ("correlation_pr", "grand"),
    "tendance_tasmax": ("erreur_tendance_tasmax", "petit"),
}
COLONNES_COLLECTEUR = ["modele", "institut", "statut", "score_global", "rang_tasmax", "rang_pr", "sensibilite"]


def resumer(source: str, variable: str) -> tuple[xr.DataArray, xr.DataArray]:
    """(climat mensuel, moyenne de chaque année), sur la grille d'origine. Le gros fichier n'est lu qu'une fois."""
    da = ouvrir_prepare(source, variable, accepter_casse=True)
    par_mois = da.groupby("time.month").mean("time").rename(variable).assign_attrs(da.attrs)
    return par_mois, da.groupby("time.year").mean("time").rename(variable)


def erreur_cycle(modele: xr.DataArray, ref: xr.DataArray, masques: list[xr.DataArray]) -> float:
    """Écart absolu moyen sur 12 mois. Calculé zone par zone, puis moyenné : la plus grande zone ne domine pas."""
    ecarts = [abs(moyenne_masque(modele, m) - moyenne_masque(ref, m)) for m in masques]
    return float(np.mean([float((e * JOURS_DU_MOIS).sum() / 365) for e in ecarts]))


def correlation_carte(modele: xr.DataArray, ref: xr.DataArray, masque: xr.DataArray) -> float:
    """Le modèle place-t-il le chaud et l'humide aux bons endroits ? 1 = parfait, 0 = aucun lien."""
    a, b = modele.values[masque.values], ref.values[masque.values]
    if a.std() == 0 or b.std() == 0:
        return 0.0                                          # une carte uniforme ne place rien
    return float(np.corrcoef(a, b)[0, 1])


def tendance(annuel: xr.DataArray, masque: xr.DataArray) -> float:
    """Pente de la droite qui suit le mieux les années, en °C par décennie."""
    y = moyenne_masque(annuel, masque)
    return float(np.polyfit(y.year.values - y.year.values.mean(), y.values, 1)[0] * 10)


def mesurer(modeles: list[str]) -> pd.DataFrame:
    """Mesures brutes de chaque modèle."""
    masques = [m for m in (masque_zone(z) for z in charger_config()["zones"]) if bool(m.any())]
    utiles = points_utiles()
    lignes = {m: {"modele": m} for m in modeles}
    for variable in charger_config()["variables"]:
        ref_mois, ref_an = resumer(ERA5, variable)
        carte_ref = moyenne_annuelle(ref_mois)
        for m in modeles:
            mois, an = (sur_grille_fine(x, ref_mois) for x in resumer(m, variable))
            lignes[m][f"erreur_cycle_{variable}"] = erreur_cycle(mois, ref_mois, masques)
            lignes[m][f"correlation_{variable}"] = correlation_carte(moyenne_annuelle(mois), carte_ref, utiles)
            if variable == "tasmax":
                lignes[m]["biais_tasmax"] = float(moyenne_masque(moyenne_annuelle(mois) - carte_ref, utiles))
                lignes[m]["tendance_tasmax"] = tendance(an, utiles)
                lignes[m]["erreur_tendance_tasmax"] = abs(lignes[m]["tendance_tasmax"] - tendance(ref_an, utiles))
            else:
                r = float(moyenne_masque(carte_ref, utiles))
                lignes[m]["biais_pr_pct"] = 100 * (float(moyenne_masque(moyenne_annuelle(mois), utiles)) / r - 1)
    return pd.DataFrame(list(lignes.values()))


def noter(mesures: pd.DataFrame, refuses: set[str] = frozenset()) -> pd.DataFrame:
    """Transforme chaque mesure en note de 0 (le moins bon) à 1 (le meilleur), puis fait la moyenne pondérée.

    Les modèles refusés ne fixent pas l'échelle : sinon l'énorme erreur de l'un d'eux donnerait
    presque la même note à tous les autres. Leur propre note est bornée entre 0 et 1.
    """
    poids = charger_config()["notation"]
    t = mesures.copy()
    base = ~t.modele.isin(refuses)
    if not base.any():
        base = pd.Series(True, index=t.index)
    for critere, (colonne, sens) in CRITERES.items():
        v = t[colonne] if sens == "grand" else -t[colonne]
        bas, haut = v[base].min(), v[base].max()
        t[f"note_{critere}"] = ((v - bas) / (haut - bas)).clip(0, 1) if haut > bas else 1.0
    t["score_global"] = sum(poids[c] * t[f"note_{c}"] for c in CRITERES)
    for variable in ("tasmax", "pr"):
        criteres = [c for c in CRITERES if c.endswith(variable)]
        partiel = sum(poids[c] * t[f"note_{c}"] for c in criteres)
        t[f"rang_{variable}"] = partiel.round(9).rank(ascending=False, method="min").astype(int)
    return t


def chemin_notation() -> Path:
    return dossier_donnees() / "prepare" / "notation.csv"


def noter_modeles() -> pd.DataFrame:
    """Le tableau complet, du meilleur au moins bon, écrit aussi dans donnees/prepare/notation.csv.

    Un modèle dont le passé manque est gardé dans le tableau, sans score.
    """
    candidats = charger_config()["modeles_candidats"]
    manifeste = lire_manifeste()
    passe = manifeste[(manifeste.experience == "historical") & manifeste.exploitable]
    complets = [m for m in candidats if (passe.source == m).sum() == len(charger_config()["variables"])]
    if not complets:
        raise ValueError("Aucun modèle n'a son passé complet. Lance : python scripts/preparer_donnees.py")
    statuts = {m: statut_modele(manifeste, m) for m in candidats}
    t = noter(mesurer(complets), {m for m in complets if statuts[m][0] == "casse"})
    t = pd.concat([t, pd.DataFrame({"modele": [m for m in candidats if m not in complets]})], ignore_index=True)
    t["institut"] = [candidats[m]["institut"] for m in t.modele]
    t["sensibilite"] = [candidats[m]["sensibilite"] for m in t.modele]
    t["statut"] = [statuts[m][0] for m in t.modele]
    t["raisons"] = [statuts[m][1] for m in t.modele]
    t = t[[*COLONNES_COLLECTEUR, *(c for c in t.columns if c not in (*COLONNES_COLLECTEUR, "raisons")), "raisons"]]
    t[["rang_tasmax", "rang_pr"]] = t[["rang_tasmax", "rang_pr"]].astype("Int64")
    t = t.sort_values("score_global", ascending=False, na_position="last").reset_index(drop=True).round(4)
    chemin = chemin_notation()
    provisoire = chemin.with_suffix(".tmp")
    t.to_csv(provisoire, index=False, encoding="utf-8")
    os.replace(provisoire, chemin)
    return t


def lire_notation() -> pd.DataFrame:
    if not chemin_notation().exists():
        raise FileNotFoundError("Notation absente. Lance : python scripts/noter_modeles.py. Sans les données : python scripts/demo.py")
    return pd.read_csv(chemin_notation(), keep_default_na=False, na_values={"score_global": [""]})

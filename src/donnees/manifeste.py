"""Manifeste : une ligne par fichier, avec son statut. C'est l'inventaire que liront les agents.

Un fichier déjà contrôlé n'est pas refait, sauf s'il a changé, si les règles ont changé,
ou si sa version préparée a disparu.
"""
from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from pathlib import Path

import pandas as pd
import xarray as xr

from src.config import RACINE, boite_attendue, charger_config, chemin_era5, chemin_gcm, dossier_donnees
from src.donnees.preparation import ERA5, chemin_prepare, ecrire_netcdf
from src.donnees.qualite import VERSION_CONTROLES, controler_fichier, nettoyer, verifier_rechauffement

COLONNES = ["source", "variable", "experience", "debut", "fin", "statut", "raisons", "min", "max", "max_utile",
            "moyenne_utile", "exploitable", "fichier", "signature"]
_CLE = ["source", "variable", "experience", "debut", "fin"]


def chemin_manifeste() -> Path:
    return dossier_donnees() / "prepare" / "manifeste.csv"


def lire_manifeste() -> pd.DataFrame:
    chemin = chemin_manifeste()
    if not chemin.exists():
        raise FileNotFoundError("Manifeste absent. Lance : python scripts/preparer_donnees.py. Sans les données : python scripts/demo.py")
    m = pd.read_csv(chemin, keep_default_na=False, na_values={c: [""] for c in ("min", "max", "max_utile", "moyenne_utile")})
    m["exploitable"] = m["exploitable"].astype(str) == "True"
    return m


def _ecrire(lignes: dict[tuple, dict]) -> pd.DataFrame:
    tableau = pd.DataFrame(list(lignes.values()), columns=COLONNES)
    chemin = chemin_manifeste()
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(".tmp")
    tableau.to_csv(provisoire, index=False, encoding="utf-8")
    os.replace(provisoire, chemin)
    return tableau


def _regles() -> str:
    """Empreinte des règles : si un seuil ou une zone change, tout est recontrôlé."""
    c = charger_config()
    zones = {nom: z["boite"] for nom, z in c["zones"].items()}
    texte = json.dumps([VERSION_CONTROLES, c["qualite"], zones, boite_attendue()], sort_keys=True)
    return hashlib.sha256(texte.encode()).hexdigest()[:8]


def _signature(chemin: Path, regles: str) -> str:
    if not chemin.exists():
        return ""
    s = chemin.stat()
    return f"{s.st_size}-{s.st_mtime_ns}-{regles}"


def _empreintes_extraction() -> dict[str, str]:
    """Empreintes notées dans Colab : elles prouvent que la copie sur l'ordinateur est intacte."""
    chemin = dossier_donnees() / "brut" / "cmip6" / "manifeste_extraction.csv"
    if not chemin.exists():
        return {}
    t = pd.read_csv(chemin, dtype=str, keep_default_na=False)
    return {f"{r.modele}_{r.variable}_{r.experience}_{r.debut}_{r.fin}.nc": r.empreinte for r in t.itertuples()}


def _ligne(cle: tuple, chemin: Path, signature: str, statut: str, raisons: list[str], exploitable: bool, mesures: dict) -> dict:
    return {**dict(zip(_CLE, cle, strict=True)), "statut": statut, "raisons": " ; ".join(raisons), "exploitable": exploitable,
            "fichier": chemin.relative_to(RACINE).as_posix() if chemin.is_relative_to(RACINE) else chemin.as_posix(),
            "signature": signature, **{k: round(v, 4) for k, v in mesures.items()}}


def _controler(cle: tuple, chemin: Path, signature: str, empreinte: str = "") -> tuple[dict, xr.DataArray | None]:
    if not chemin.exists():
        return _ligne(cle, chemin, "", "absent", ["fichier absent, voir DATASETS.md"], False, {}), None
    _, variable, _, debut, fin = cle
    r, da = controler_fichier(chemin, variable, debut, fin, empreinte)
    return _ligne(cle, chemin, signature, r.statut, r.raisons, r.exploitable, r.mesures), da


def construire_manifeste(dire: Callable[[str], None] = lambda _: None) -> pd.DataFrame:
    """Contrôle tous les fichiers attendus et prépare ceux qui sont exploitables.

    Le nombre de fichiers contrôlés cette fois est dans `resultat.attrs["refaits"]`.
    """
    c = charger_config()
    regles, empreintes = _regles(), _empreintes_extraction()
    try:
        ancien = {tuple(ligne[k] for k in _CLE): ligne for ligne in lire_manifeste().to_dict("records")}
    except (FileNotFoundError, ValueError, KeyError, AttributeError):
        ancien = {}
    lignes: dict[tuple, dict] = {}
    refaits = 0
    a, b = c["periodes"]["passe"]

    for variable in c["variables"]:                                             # ERA5 : 34 fichiers → un seul
        annees = {(ERA5, variable, "historical", y, y): chemin_era5(variable, y) for y in range(a, b + 1)}
        signatures = {cle: _signature(p, regles) for cle, p in annees.items()}
        prepare = chemin_prepare(ERA5, variable, "historical", a, b)
        a_jour = all(cle in ancien and signatures[cle] and ancien[cle]["signature"] == signatures[cle] for cle in annees)
        if a_jour and (prepare.exists() or not all(ancien[cle]["exploitable"] for cle in annees)):
            lignes |= {cle: ancien[cle] for cle in annees}
            continue
        dire(f"ERA5 {variable} : contrôle de {len(annees)} fichiers")
        morceaux = []
        for cle, chemin in annees.items():
            lignes[cle], da = _controler(cle, chemin, signatures[cle])
            refaits += chemin.exists()
            if lignes[cle]["exploitable"]:
                morceaux.append(nettoyer(da, variable))
        prepare.unlink(missing_ok=True)                                         # jamais de vieille version à côté d'un nouveau statut
        if len(morceaux) == len(annees):
            ecrire_netcdf(xr.concat(morceaux, dim="time").rename(variable), prepare)
        _ecrire({**ancien, **lignes})

    for modele in c["modeles_candidats"]:
        for variable in c["variables"]:
            periodes = [("historical", a, b), *((s, x, y) for s in c["scenarios"] for x, y in c["periodes"]["futurs"].values())]
            change = False
            for experience, x, y in periodes:
                cle = (modele, variable, experience, x, y)
                chemin, prepare = chemin_gcm(modele, variable, experience, x, y), chemin_prepare(*cle)
                signature = _signature(chemin, regles)
                vieux = ancien.get(cle)
                if vieux and signature and vieux["signature"] == signature and (prepare.exists() or not vieux["exploitable"]):
                    lignes[cle] = vieux
                    continue
                change = True
                lignes[cle], da = _controler(cle, chemin, signature, empreintes.get(chemin.name, ""))
                refaits += chemin.exists()
                prepare.unlink(missing_ok=True)
                if lignes[cle]["exploitable"]:
                    ecrire_netcdf(nettoyer(da, variable), prepare)
            if change:
                _comparer_passe_futur(lignes, modele, variable, periodes)
                dire(f"{modele} {variable} : contrôlé")
                _ecrire({**ancien, **lignes})
    resultat = _ecrire(lignes)
    resultat.attrs["refaits"] = refaits
    return resultat


def _comparer_passe_futur(lignes: dict, modele: str, variable: str, periodes: list[tuple]) -> None:
    passe = lignes[(modele, variable, *periodes[0])]
    if variable != "tasmax" or not passe["exploitable"]:
        return
    for p in periodes[1:]:
        futur = lignes[(modele, variable, *p)]
        if p[0] != "ssp585" or not futur["exploitable"]:
            continue
        raison = verifier_rechauffement(passe, futur)
        if raison and raison not in futur["raisons"]:
            futur["raisons"] = " ; ".join(x for x in (futur["raisons"], raison) if x)
            futur["statut"] = "suspect" if futur["statut"] == "ok" else futur["statut"]


def statut_modele(manifeste: pd.DataFrame, modele: str) -> tuple[str, str]:
    """Résumé d'un modèle, sur tous ses fichiers : le pire statut, et ses raisons sans répétition."""
    m = manifeste[manifeste.source == modele]
    ordre = ["ok", "suspect", "casse", "absent"]
    pire = max(m.statut, key=ordre.index) if len(m) else "absent"
    raisons = [f"{r.variable} {r.experience} {r.debut}-{r.fin} : {r.raisons}" for r in m.itertuples() if r.statut == pire and pire != "ok"]
    return pire, " | ".join(raisons)

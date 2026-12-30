"""Corrige un modèle complet : le passé et tous les futurs, avec un cache.

    r = executer("IPSL-CM6A-LR", "tasmax", "QDM")
    r.passe, r.futurs[("ssp585", "2081-2100")]

Le résultat est gardé dans donnees/corrige/. Il est relu tant que rien n'a changé :
modèle, méthode, réglages, données préparées, points, ou version du moteur.
"""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

import xarray as xr

from src.config import charger_config, dossier_donnees
from src.donnees.masques import masque_terre, points_utiles, vers_points
from src.donnees.preparation import ERA5, chemin_prepare, ouvrir_prepare
from src.science.bcsd import VERSION_BCSD, corriger_bcsd
from src.science.moteur import METHODES_MOTEUR, VERSION_MOTEUR, apprendre, reglages_moteur

PASSE = "passe"
METHODES = (*METHODES_MOTEUR, "BCSD")
# Le bruit minuscule ajouté à la pluie dépend de ce numéro. Il reste attaché à la période :
# ajouter 2021-2040 et 2061-2080 n'a donc pas changé un seul nombre des quatre futurs de la version 1.0
_GRAINES = {("historical", 1981): 1, ("ssp245", 2041): 2, ("ssp245", 2081): 3, ("ssp585", 2041): 4, ("ssp585", 2081): 5,
            ("ssp245", 2021): 6, ("ssp245", 2061): 7, ("ssp585", 2021): 8, ("ssp585", 2061): 9}


@dataclass
class Resultat:
    """Séries corrigées, dimensions (time, point)."""

    modele: str
    variable: str
    methode: str
    reglages: dict
    passe: xr.DataArray
    futurs: dict[tuple[str, str], xr.DataArray]
    stats: dict[str, dict] = field(default_factory=dict)     # par période : valeurs plafonnées, pour la pluie
    duree_s: float = 0.0
    cache: bool = False


def _periodes() -> dict[str, tuple[str, int, int]]:
    """Nom interne → (expérience, début, fin)."""
    p = charger_config()["periodes"]
    futurs = {f"{s}_{a}_{b}": (s, a, b) for s in charger_config()["scenarios"] for a, b in p["futurs"].values()}
    return {PASSE: ("historical", *p["passe"]), **futurs}


def points_de_calcul(etendue: str) -> xr.DataArray:
    """« zones » : les points des six zones. « terre » : toute la terre de la carte, plus long."""
    if etendue == "zones":
        return points_utiles()
    if etendue == "terre":
        return masque_terre()
    raise ValueError(f"Étendue inconnue : « {etendue} ». Possibles : zones, terre.")


def _cle(modele: str, variable: str, methode: str, reglages: dict, masque: xr.DataArray) -> str:
    """Empreinte de tout ce qui change le résultat."""
    a, b = charger_config()["periodes"]["passe"]
    fichiers = [chemin_prepare(ERA5, variable, "historical", a, b),
                *(chemin_prepare(modele, variable, e, x, y) for e, x, y in _periodes().values())]
    etats = [(p.name, p.stat().st_size, p.stat().st_mtime_ns) if p.exists() else (p.name, 0, 0) for p in fichiers]
    points = hashlib.sha256(masque.values.tobytes()).hexdigest()
    texte = json.dumps([VERSION_BCSD if methode == "BCSD" else VERSION_MOTEUR, modele, variable, methode, reglages, etats, points], sort_keys=True, default=str)
    return hashlib.sha256(texte.encode()).hexdigest()[:16]


def _ecrire_cache(chemin: Path, series: dict[str, xr.DataArray], stats: dict) -> None:
    """Un seul fichier ; chaque période a son propre axe de temps."""
    ds = xr.Dataset({nom: da.drop_vars(["lat", "lon"]).rename(time=f"temps_{nom}") for nom, da in series.items()},
                    attrs={"stats": json.dumps(stats)})
    premier = series[PASSE]
    ds = ds.assign_coords(lat=("point", premier.lat.values), lon=("point", premier.lon.values))
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(f".{os.getpid()}.tmp")
    try:
        ds.to_netcdf(provisoire, engine="netcdf4", encoding={nom: {"_FillValue": None} for nom in series})
        os.replace(provisoire, chemin)
    finally:
        provisoire.unlink(missing_ok=True)


def _lire_cache(chemin: Path) -> tuple[dict[str, xr.DataArray], dict] | None:
    if not chemin.exists():
        return None
    try:
        with xr.open_dataset(chemin, decode_times=xr.coders.CFDatetimeCoder(use_cftime=True)) as ds:
            series = {nom: ds[nom].load().rename({f"temps_{nom}": "time"}) for nom in _periodes()}
            return series, json.loads(ds.attrs["stats"])
    except (OSError, KeyError, ValueError):                      # fichier abîmé : on recalcule
        return None


def _corriger_avec_bcsd(modele: str, variable: str, masque: xr.DataArray) -> tuple[dict, dict]:
    a, b = charger_config()["periodes"]["passe"]
    taches = [{"apprentissage": tuple(range(a, b + 1)), "experience": e, "debut": x, "fin": y, "garder": tuple(range(x, y + 1))}
              for e, x, y in _periodes().values()]
    resultats = dict(zip(_periodes(), corriger_bcsd(modele, variable, taches, masque), strict=True))
    return {n: r[0] for n, r in resultats.items()}, {n: r[1] for n, r in resultats.items()}


def executer(modele: str, variable: str, methode: str, reglages: dict | None = None, etendue: str = "zones",
             cache: bool = True) -> Resultat:
    """Apprend sur tout le passé (1981-2014), puis corrige le passé et tous les futurs."""
    debut = time.monotonic()
    if methode not in METHODES:
        raise ValueError(f"Méthode inconnue : « {methode} ». Possibles : {', '.join(METHODES)}.")
    r = reglages_moteur(None if methode == "BCSD" else reglages)          # BCSD n'utilise pas les réglages du moteur
    masque = points_de_calcul(etendue)
    chemin = dossier_donnees() / "corrige" / f"{modele}_{variable}_{methode}_{_cle(modele, variable, methode, r, masque)}.nc"
    lu = _lire_cache(chemin) if cache else None
    if lu is None and methode == "BCSD":
        series, stats = _corriger_avec_bcsd(modele, variable, masque)
        if cache:
            _ecrire_cache(chemin, series, stats)
    elif lu is None:
        ref = vers_points(ouvrir_prepare(ERA5, variable), masque)
        correction, series, stats = None, {}, {}
        for rang, (nom, (experience, a, b)) in enumerate(_periodes().items(), 1):
            x = vers_points(ouvrir_prepare(modele, variable, experience, a, b), masque)
            if correction is None:                               # la première période est le passé
                correction = apprendre(methode, ref, x, variable, r)
                del ref
            series[nom] = correction.appliquer(x, _GRAINES.get((experience, a), 10 + rang))
            stats[nom] = dict(correction.stats)
        if cache:
            _ecrire_cache(chemin, series, stats)
    else:
        series, stats = lu
    futurs = {(e, f"{a}-{b}"): series[nom] for nom, (e, a, b) in _periodes().items() if nom != PASSE}
    return Resultat(modele, variable, methode, r, series[PASSE], futurs, stats, time.monotonic() - debut, lu is not None)

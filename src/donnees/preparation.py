"""Données préparées : un format unique, rapide à ouvrir. Le reste du projet ne lit plus les fichiers bruts.

donnees/prepare/ERA5_tasmax_historical_1981_2014.nc     34 années réunies
donnees/prepare/MIROC6_pr_ssp585_2081_2100.nc           grille grossière d'origine
"""
from __future__ import annotations

import os
from pathlib import Path

import xarray as xr

from src.config import charger_config, dossier_donnees, mode_demo

ERA5 = "ERA5"


def chemin_prepare(source: str, variable: str, experience: str, debut: int, fin: int) -> Path:
    return dossier_donnees() / "prepare" / f"{source}_{variable}_{experience}_{debut}_{fin}.nc"


def ecrire_netcdf(da: xr.DataArray, chemin: Path) -> None:
    """Écrit à côté puis renomme : un arrêt en plein milieu ne laisse jamais un fichier à moitié écrit."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(f".{os.getpid()}.tmp")
    da = da.copy(deep=False)
    da.encoding = {}
    try:
        da.to_netcdf(provisoire, engine="netcdf4", encoding={
            da.name: {"dtype": "float32", "_FillValue": None},
            "time": {"units": f"days since {da.indexes['time'][0].year}-01-01 12:00:00", "calendar": "noleap", "dtype": "int32"}})
        os.replace(provisoire, chemin)
    finally:
        provisoire.unlink(missing_ok=True)


def ouvrir_prepare(source: str, variable: str, experience: str = "historical", debut: int | None = None, fin: int | None = None,
                   accepter_casse: bool = False) -> xr.DataArray:
    """Ouvre une donnée préparée. `source` : « ERA5 » ou le nom d'un modèle.

    Sans dates : toute la période du passé. Un fichier « casse » est refusé, sauf demande explicite
    (par exemple pour dessiner la carte qui montre le problème).
    """
    from src.donnees.manifeste import lire_manifeste

    passe = charger_config()["periodes"]["passe"]
    debut, fin = debut or passe[0], fin or passe[1]
    a, b = (passe if experience == "historical" else (debut, fin))
    chemin = chemin_prepare(source, variable, experience, a, b)
    if not accepter_casse:
        m = lire_manifeste()
        lignes = m[(m.source == source) & (m.variable == variable) & (m.experience == experience) & (m.statut == "casse")
                   & (m.debut >= a) & (m.fin <= b)]
        if len(lignes):
            raise ValueError(f"{source} {variable} {experience} est refusé par le contrôle qualité : {lignes.iloc[0].raisons}")
    if mode_demo():
        raise FileNotFoundError("Démonstration : ce calcul demande les données complètes, voir DATASETS.md.")
    if not chemin.exists():
        raise FileNotFoundError(f"Donnée préparée absente : {chemin.name}. Lance : python scripts/preparer_donnees.py")
    with xr.open_dataset(chemin) as ds:
        da = ds[variable]
        if (debut, fin) != (a, b):
            da = da.sel(time=slice(f"{debut}-01-01", f"{fin}-12-31"))
        return da.load()

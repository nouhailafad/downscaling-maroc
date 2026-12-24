"""Ouverture des fichiers bruts, déjà convertis aux conventions du projet.

Conventions de sortie : dimensions (time, lat, lon), calendrier noleap, float32,
tasmax en °C, pr en mm/jour, latitudes et longitudes croissantes.
"""
from __future__ import annotations

import xarray as xr

from src.config import charger_config, chemin_era5, chemin_gcm
from src.donnees.grilles import normaliser_grille, vers_noleap
from src.donnees.unites import vers_unite_projet


def normaliser(da: xr.DataArray, variable: str) -> xr.DataArray:
    """Applique toutes les conventions : noms, grille, calendrier, unité."""
    da = normaliser_grille(da).reset_coords(drop=True)
    da = vers_noleap(da)
    return vers_unite_projet(da, variable).transpose("time", "lat", "lon")


def charger_gcm(modele: str, variable: str, experience: str, debut: int, fin: int) -> xr.DataArray:
    """Charge un modèle mondial sur sa grille grossière d'origine."""
    chemin = chemin_gcm(modele, variable, experience, debut, fin)
    if not chemin.exists():
        raise FileNotFoundError(f"Fichier absent : {chemin}. Voir DATASETS.md, partie CMIP6.")
    with xr.open_dataset(chemin) as ds:
        return normaliser(ds[variable].load(), variable)


def charger_era5(variable: str, debut: int | None = None, fin: int | None = None) -> xr.DataArray:
    """Assemble les années d'ERA5. Une année manquante lève une erreur : jamais de trou silencieux."""
    passe = charger_config()["periodes"]["passe"]
    annees = range(debut or passe[0], (fin or passe[1]) + 1)
    absentes = [a for a in annees if not chemin_era5(variable, a).exists()]
    if absentes:
        raise FileNotFoundError(f"ERA5 {variable} : années absentes {absentes}. Voir DATASETS.md, partie ERA5.")
    morceaux = []
    for annee in annees:
        with xr.open_dataset(chemin_era5(variable, annee)) as ds:
            morceaux.append(normaliser(ds[variable].load(), variable))
    return xr.concat(morceaux, dim="time")

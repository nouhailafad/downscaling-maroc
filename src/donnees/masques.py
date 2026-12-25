"""Où calculer : terre ou mer, et quelle zone.

Le trait de côte est dans le dépôt : aucun téléchargement. Il ne contient AUCUNE frontière.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import shapely
import xarray as xr
from shapely.geometry import shape

from src.config import boite_attendue, charger_config
from src.donnees.grilles import grille_cible

FICHIER_COTES = Path(__file__).parent / "ressources" / "trait_de_cote.geojson"


@lru_cache(maxsize=1)
def terres() -> shapely.MultiPolygon:
    """Polygones de terre : Natural Earth 1:10m, domaine public, découpé autour du Maroc."""
    objet = json.loads(FICHIER_COTES.read_text(encoding="utf-8"))
    return shape(objet["features"][0]["geometry"])


def masque_terre(grille: xr.DataArray | xr.Dataset | None = None) -> xr.DataArray:
    """Vrai si le CENTRE de la case est sur la terre. Par défaut : la grille d'ERA5."""
    if grille is None:
        grille = _grille()
    lon, lat = np.meshgrid(grille.lon.values, grille.lat.values)
    return xr.DataArray(shapely.contains_xy(terres(), lon, lat), dims=("lat", "lon"),
                        coords={"lat": grille.lat.values, "lon": grille.lon.values}, name="terre")


def _grille() -> xr.Dataset:
    g = grille_cible()
    lat0, lat1, lon0, lon1 = boite_attendue()          # plus petite avec les fausses données
    return g.sel(lat=slice(lat0, lat1), lon=slice(lon0, lon1))


def masque_zone(nom: str, grille: xr.DataArray | xr.Dataset | None = None) -> xr.DataArray:
    """Points de terre d'une zone de config.yaml."""
    zones = charger_config()["zones"]
    if nom not in zones:
        raise ValueError(f"Zone inconnue : « {nom} ». Zones : {', '.join(zones)}.")
    lat0, lat1, lon0, lon1 = zones[nom]["boite"]
    terre = masque_terre(grille)
    return terre & (terre.lat >= lat0) & (terre.lat <= lat1) & (terre.lon >= lon0) & (terre.lon <= lon1)


def points_utiles(grille: xr.DataArray | xr.Dataset | None = None) -> xr.DataArray:
    """Points de terre d'au moins une zone : les seuls qui comptent dans les résultats."""
    masques = [masque_zone(nom, grille) for nom in charger_config()["zones"]]
    total = masques[0]
    for m in masques[1:]:
        total = total | m
    return total.rename("utile")


def moyenne_masque(da: xr.DataArray, masque: xr.DataArray) -> xr.DataArray:
    """Moyenne sur les points choisis, pondérée par la surface des cases."""
    if not bool(masque.any()):
        raise ValueError("Le masque ne contient aucun point.")
    return da.where(masque).weighted(np.cos(np.deg2rad(da.lat))).mean(["lat", "lon"])


def vers_points(da: xr.DataArray, masque: xr.DataArray) -> xr.DataArray:
    """Garde seulement les points du masque : (time, point). Un modèle grossier est interpolé en ces points.

    Avec 436 points au lieu de 3 965, tout le reste va neuf fois plus vite.
    """
    i, j = np.nonzero(masque.values)
    lat = xr.DataArray(masque.lat.values[i], dims="point")
    lon = xr.DataArray(masque.lon.values[j], dims="point")
    memes = np.isin(lat.values, da.lat.values).all() and np.isin(lon.values, da.lon.values).all()
    if memes:
        sortie = da.sel(lat=lat, lon=lon)
    else:
        if (float(da.lat.min()) > float(lat.min()) or float(da.lat.max()) < float(lat.max())
                or float(da.lon.min()) > float(lon.min()) or float(da.lon.max()) < float(lon.max())):
            raise ValueError("Le modèle ne couvre pas tous les points demandés.")
        sortie = da.interp(lat=lat, lon=lon, method="linear")
    return sortie.astype("float32").assign_attrs(da.attrs).transpose("time", "point")


def vers_carte(da: xr.DataArray, masque: xr.DataArray) -> xr.DataArray:
    """Opération inverse, pour dessiner : (…, lat, lon), vide hors du masque."""
    i, j = np.nonzero(masque.values)
    autres = [d for d in da.dims if d != "point"]
    valeurs = np.full((*(da.sizes[d] for d in autres), *masque.shape), np.nan, dtype="float32")
    valeurs[..., i, j] = da.transpose(*autres, "point").values
    coords = {d: da[d] for d in autres if d in da.coords}
    return xr.DataArray(valeurs, dims=(*autres, "lat", "lon"), coords={**coords, "lat": masque.lat, "lon": masque.lon},
                        name=da.name, attrs=da.attrs)

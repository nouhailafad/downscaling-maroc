"""Longitudes, latitudes, calendrier, interpolation et moyennes de zone."""
from __future__ import annotations

import cftime
import numpy as np
import xarray as xr

from src.config import charger_config

_NOMS = {"latitude": "lat", "longitude": "lon", "valid_time": "time"}


def renommer_dimensions(da: xr.DataArray) -> xr.DataArray:
    """Donne toujours les noms time, lat, lon (ERA5 utilise latitude, longitude, valid_time)."""
    return da.rename({a: b for a, b in _NOMS.items() if a in da.dims or a in da.coords})


def normaliser_grille(da: xr.DataArray) -> xr.DataArray:
    """Longitudes de -180 à 180, puis latitudes et longitudes croissantes."""
    da = renommer_dimensions(da)
    da = da.assign_coords(lon=((da.lon + 180) % 360) - 180)
    return da.sortby("lon").sortby("lat")


def vers_noleap(da: xr.DataArray) -> xr.DataArray:
    """Calendrier sans 29 février, une date par jour, à midi.

    Tous les fichiers passent par ici : cela évite de mélanger `cftime` et `datetime64`.
    """
    da = da.convert_calendar("noleap", dim="time", align_on="date", use_cftime=True)
    midi = [cftime.DatetimeNoLeap(t.year, t.month, t.day, 12) for t in da.indexes["time"]]
    return da.assign_coords(time=midi)


def grille_cible() -> xr.Dataset:
    """Centres des pixels d'ERA5 définis dans config.yaml."""
    g = charger_config()["grille"]
    n_lat = round((g["lat_max"] - g["lat_min"]) / g["pas"]) + 1
    n_lon = round((g["lon_max"] - g["lon_min"]) / g["pas"]) + 1
    return xr.Dataset(coords={
        "lat": np.linspace(g["lat_min"], g["lat_max"], n_lat),
        "lon": np.linspace(g["lon_min"], g["lon_max"], n_lon),
    })


def interpoler(da: xr.DataArray, cible: xr.Dataset | xr.DataArray) -> xr.DataArray:
    """Interpolation bilinéaire vers la grille fine. Refuse d'extrapoler en silence."""
    if (float(da.lat.min()) > float(cible.lat.min()) or float(da.lat.max()) < float(cible.lat.max())
            or float(da.lon.min()) > float(cible.lon.min()) or float(da.lon.max()) < float(cible.lon.max())):
        raise ValueError("Le modèle ne couvre pas toute la grille cible : extrais-le avec une marge plus grande.")
    sortie = da.interp(lat=cible.lat, lon=cible.lon, method="linear").astype("float32")
    sortie.attrs = dict(da.attrs)
    return sortie


def moyenne_zone(da: xr.DataArray, boite: list[float], masque_terre: xr.DataArray | None = None) -> xr.DataArray:
    """Moyenne pondérée par la surface des cases (cosinus de la latitude), sur la terre si un masque est donné.

    `boite` = [lat_min, lat_max, lon_min, lon_max], comme dans config.yaml.
    """
    lat_min, lat_max, lon_min, lon_max = boite
    zone = da.sel(lat=slice(lat_min, lat_max), lon=slice(lon_min, lon_max))
    if zone.sizes["lat"] == 0 or zone.sizes["lon"] == 0:
        raise ValueError(f"La zone {boite} ne contient aucun point des données.")
    if masque_terre is not None:
        zone = zone.where(masque_terre.sel(lat=zone.lat, lon=zone.lon))
    return zone.weighted(np.cos(np.deg2rad(zone.lat))).mean(["lat", "lon"])

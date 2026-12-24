"""Conversions d'unités. Convention du projet : tasmax en °C, pr en mm/jour."""
from __future__ import annotations

import xarray as xr

UNITES_PROJET = {"tasmax": "degC", "pr": "mm/d"}


def vers_unite_projet(da: xr.DataArray, variable: str) -> xr.DataArray:
    """Convertit selon l'attribut `units`. Une unité inconnue lève une erreur : on ne devine jamais."""
    unite = str(da.attrs.get("units", "")).strip()
    if variable == "tasmax":
        if unite in ("K", "kelvin", "Kelvin"):
            sortie = da - 273.15
        elif unite in ("degC", "°C", "C", "celsius"):
            sortie = da
        else:
            raise ValueError(f"Unité inconnue pour tasmax : « {unite} ».")
    elif variable == "pr":
        if unite in ("kg m-2 s-1", "kg/m2/s"):
            sortie = da * 86400.0      # 1 kg/m² d'eau = 1 mm ; 86 400 secondes par jour
        elif unite == "m":
            sortie = da * 1000.0       # ERA5 : total du jour en mètres
        elif unite in ("mm/d", "mm/day", "mm d-1"):
            sortie = da
        else:
            raise ValueError(f"Unité inconnue pour pr : « {unite} ».")
    else:
        raise ValueError(f"Variable inconnue : « {variable} ».")
    sortie = sortie.astype("float32")
    sortie.attrs = {**da.attrs, "units": UNITES_PROJET[variable]}
    return sortie.rename(variable)

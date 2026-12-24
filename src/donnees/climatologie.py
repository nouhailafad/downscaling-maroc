"""Climatologie : le climat moyen, mois par mois, sur les 34 années du passé.

On compare les modèles et ERA5 sur ces moyennes, jamais jour par jour.
"""
from __future__ import annotations

import xarray as xr

from src.config import charger_config
from src.donnees.grilles import interpoler
from src.donnees.preparation import ERA5, ouvrir_prepare

JOURS_DU_MOIS = xr.DataArray([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31], dims="month", coords={"month": range(1, 13)})


def climatologie(source: str, variable: str) -> xr.DataArray:
    """Moyenne de chaque mois du calendrier : dimensions (month, lat, lon), grille d'origine.

    `tasmax` en °C, `pr` en mm/jour. Un modèle refusé est lu quand même : il faut pouvoir montrer pourquoi.
    """
    da = ouvrir_prepare(source, variable, accepter_casse=True)
    c = da.groupby("time.month").mean("time").astype("float32")
    return c.assign_attrs(da.attrs, source=source).rename(variable)


def sur_grille_fine(clim: xr.DataArray, reference: xr.DataArray) -> xr.DataArray:
    """Même grille qu'ERA5. Interpoler la moyenne ou moyenner l'interpolation donne le même résultat."""
    return interpoler(clim, reference)


def moyenne_annuelle(clim: xr.DataArray) -> xr.DataArray:
    """tasmax : moyenne de l'année, en °C. pr : total de l'année, en mm. Chaque mois compte selon son nombre de jours."""
    total = (clim * JOURS_DU_MOIS).sum("month")
    return (total if clim.name == "pr" else total / 365).rename(clim.name)


def climatologies(variable: str) -> dict[str, xr.DataArray]:
    """ERA5 et tous les modèles candidats, chacun sur sa grille."""
    return {s: climatologie(s, variable) for s in (ERA5, *charger_config()["modeles_candidats"])}

"""Mesures de qualité : biais saisonnier, distribution, compétence, signal.

Les extrêmes et les barrières sont ajoutés à l'étape 3.2, puis complétés à l'étape 6.3.
"""
from __future__ import annotations

import numpy as np
import xarray as xr


def _moyenne_surface(da: xr.DataArray) -> float:
    """Moyenne pondérée par la surface des cases (cosinus de la latitude)."""
    return float(da.weighted(np.cos(np.deg2rad(da.lat))).mean())


def biais_saisonnier(corrige: xr.DataArray, ref: xr.DataArray) -> float:
    """Moyenne des |corrigé - ERA5| sur les 4 saisons et tous les points.

    La valeur absolue est prise PAR saison et PAR point : sinon un été trop chaud et un
    hiver trop froid s'annulent, et le modèle semble parfait.
    """
    ecart = corrige.groupby("time.season").mean("time") - ref.groupby("time.season").mean("time")
    return _moyenne_surface(abs(ecart))


def erreur_distribution(corrige: xr.DataArray, ref: xr.DataArray) -> float:
    """Écart absolu moyen entre les quantiles 5 %, 10 %, ... 95 %, point par point."""
    q = np.arange(5, 100, 5) / 100
    ecart = corrige.quantile(q, dim="time") - ref.quantile(q, dim="time")
    return _moyenne_surface(abs(ecart))


def competence(erreur_methode: float, erreur_interpolation: float) -> float:
    """1 = parfait ; 0 = pas mieux que l'interpolation ; négatif = pire."""
    if erreur_interpolation == 0:
        raise ValueError("L'erreur de l'interpolation est nulle : compétence non définie.")
    return 1.0 - erreur_methode / erreur_interpolation


def changement(futur: xr.DataArray, passe: xr.DataArray, variable: str) -> float:
    """Changement moyen : en °C pour tasmax, en % pour pr.

    Les deux séries viennent du MÊME modèle et de la MÊME méthode.
    """
    f, p = _moyenne_surface(futur.mean("time")), _moyenne_surface(passe.mean("time"))
    return f - p if variable == "tasmax" else 100.0 * (f / p - 1.0)


def ecart_signal(passe_brut, futur_brut, passe_corrige, futur_corrige, variable: str) -> float:
    """Déformation du changement futur par la correction. 0 = signal intact."""
    return abs(changement(futur_corrige, passe_corrige, variable) - changement(futur_brut, passe_brut, variable))

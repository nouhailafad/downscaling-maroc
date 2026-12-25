"""Mesures de qualité : biais saisonnier, distribution, extrêmes, compétence, signal.

Les données ont les dimensions (time, lat, lon) ou (time, point), avec une coordonnée `lat`.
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
    carte = ref.transpose("time", ...).isel(time=0, drop=True)

    def quantiles(da: xr.DataArray) -> np.ndarray:
        v = da.transpose("time", ...).values
        return np.quantile(np.ascontiguousarray(v.reshape(len(v), -1).T), q, axis=1)      # beaucoup plus rapide que da.quantile

    ecart = np.abs(quantiles(corrige) - quantiles(ref)).mean(axis=0)
    return _moyenne_surface(carte.copy(data=ecart.reshape(carte.shape)))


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


def par_annee(da: xr.DataArray) -> np.ndarray:
    """Tableau (années, 365 jours, points). Possible car toutes les années ont 365 jours."""
    v = da.transpose("time", ...).values
    if len(v) % 365:
        raise ValueError(f"{len(v)} jours : il faut des années complètes de 365 jours.")
    return v.reshape(-1, 365, int(np.prod(v.shape[1:])))


def plus_longue_serie(vrai: np.ndarray, axe: int = 0) -> np.ndarray:
    """Longueur de la plus longue suite de « vrai » le long d'un axe."""
    vrai = np.moveaxis(vrai, axe, 0)
    courante = np.zeros(vrai.shape[1:], dtype=np.int32)
    meilleure = courante.copy()
    for jour in vrai:
        courante = np.where(jour, courante + 1, 0)
        np.maximum(meilleure, courante, out=meilleure)
    return meilleure


def extremes(da: xr.DataArray, variable: str, seuil_chaud: float = 35.0, jour_humide: float = 1.0) -> dict[str, np.ndarray]:
    """Deux extrêmes par point, en moyenne sur les années.

    tasmax : jour le plus chaud (°C), jours au-dessus de 35 °C
    pr     : pluie maximale d'un jour (mm), plus longue série de jours secs
    """
    v = par_annee(da)
    if variable == "tasmax":
        return {"TXx": v.max(axis=1).mean(axis=0), "TX35": (v > seuil_chaud).sum(axis=1).mean(axis=0)}
    return {"RX1": v.max(axis=1).mean(axis=0), "CDD": plus_longue_serie(v < jour_humide, axe=1).mean(axis=0)}


def erreurs_extremes(corrige: xr.DataArray, ref: xr.DataArray, variable: str) -> dict[str, float]:
    """Écart absolu moyen de chaque extrême, pondéré par la surface."""
    a, b = extremes(corrige, variable), extremes(ref, variable)
    carte = ref.transpose("time", ...).isel(time=0, drop=True)
    return {nom: _moyenne_surface(abs(carte.copy(data=(a[nom] - b[nom]).reshape(carte.shape)))) for nom in a}


def ecart_jours_humides(corrige: xr.DataArray, ref: xr.DataArray, jour_humide: float = 1.0) -> float:
    """Écart absolu moyen de la fréquence des jours humides, en points de pourcentage."""
    return 100.0 * _moyenne_surface(abs((corrige >= jour_humide).mean("time") - (ref >= jour_humide).mean("time")))

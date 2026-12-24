"""QM et QDM écrits à la main pour la température, venant du premier notebook du projet.

Rôle : TÉMOIN. Le projet utilise `xsdba` (methodes.py). Ce fichier sert à vérifier que
la bibliothèque donne bien le résultat attendu, et à expliquer la méthode ligne par ligne.
Ne pas l'utiliser pour la pluie : la correction est additive et créerait des valeurs négatives.
"""
from __future__ import annotations

import numpy as np
import xarray as xr

NIVEAUX = np.linspace(0.01, 0.99, 99)      # 99 centiles


def _indices_mois(a: xr.DataArray, mois: int) -> np.ndarray:
    return np.where(a.time.dt.month.values == mois)[0]


def _quantiles_par_mois(a: xr.DataArray) -> dict[int, np.ndarray]:
    """Pour chaque mois : tableau (99 centiles, nombre de points)."""
    sortie = {}
    for mois in range(1, 13):
        x = a.isel(time=_indices_mois(a, mois)).values
        sortie[mois] = np.quantile(x.reshape(x.shape[0], -1), NIVEAUX, axis=0)
    return sortie


def _appliquer(a: xr.DataArray, corriger_colonne) -> xr.DataArray:
    a = a.transpose("time", "lat", "lon")
    resultat = a.values.copy()
    for mois in range(1, 13):
        idx = _indices_mois(a, mois)
        if len(idx) == 0:
            continue
        x = a.values[idx].reshape(len(idx), -1)
        y = np.stack([corriger_colonne(x[:, j], mois, j) for j in range(x.shape[1])], axis=1)
        resultat[idx] = y.reshape((len(idx),) + a.shape[1:])
    return a.copy(data=resultat)


def qm_manuel(a_corriger: xr.DataArray, passe: xr.DataArray, ref: xr.DataArray) -> xr.DataArray:
    """QM : une valeur au 90e centile du modèle devient la valeur au 90e centile d'ERA5."""
    q_mod = _quantiles_par_mois(passe.transpose("time", "lat", "lon"))
    q_ref = _quantiles_par_mois(ref.transpose("time", "lat", "lon"))

    def colonne(x, mois, j):
        xp, fp = q_mod[mois][:, j], q_ref[mois][:, j]
        y = np.interp(x, xp, fp)
        y = np.where(x < xp[0], x - xp[0] + fp[0], y)        # hors du domaine appris :
        return np.where(x > xp[-1], x - xp[-1] + fp[-1], y)  # décalage constant

    return _appliquer(a_corriger, colonne)


def qdm_manuel(a_corriger: xr.DataArray, passe: xr.DataArray, ref: xr.DataArray) -> xr.DataArray:
    """QDM : valeur d'ERA5 au même rang + évolution du modèle à ce rang."""
    q_mod = _quantiles_par_mois(passe.transpose("time", "lat", "lon"))
    q_ref = _quantiles_par_mois(ref.transpose("time", "lat", "lon"))

    def colonne(x, mois, j):
        rang = (x.argsort().argsort() + 0.5) / len(x)                # 1. rang dans SA période
        mod_passe = np.interp(rang, NIVEAUX, q_mod[mois][:, j])      # 2. modèle passé au même rang
        era5 = np.interp(rang, NIVEAUX, q_ref[mois][:, j])           # 3. ERA5 au même rang
        return era5 + (x - mod_passe)

    return _appliquer(a_corriger, colonne)

"""EQM et QDM avec la bibliothèque `xsdba`, derrière une seule fonction : `corriger`.

Rôle : TÉMOIN. Les calculs du projet passent par moteur.py, bien plus rapide. Les tests vérifient
que les deux donnent le même résultat. Ici, la pluie n'est pas plafonnée.

Règle importante : on ne compare jamais un jour simulé au même jour réel. Un modèle
climatique reproduit des statistiques, pas le calendrier. Tout se fait par distribution.
"""
from __future__ import annotations

import warnings

import numpy as np
import xarray as xr
import xsdba

from src.config import charger_config

_GRAINE = 20261222      # bruit toujours identique : le résultat est reproductible


def reglages_par_defaut() -> dict:
    """Réglages de config.yaml utiles à la correction."""
    r = charger_config()["downscaling"]
    return {k: r[k] for k in ("regroupement", "n_quantiles", "interpolation_facteurs",
                              "pluie_bruit_mm", "pluie_zero_mm", "fenetre_jours")}


def ajouter_bruit_pluie(da: xr.DataArray, seuil: float, graine: int = _GRAINE) -> xr.DataArray:
    """Remplace les valeurs sous `seuil` par un bruit minuscule.

    Sans cela, la correction multiplicative divise par des quantiles nuls et crée des vides.
    """
    bruit = np.random.default_rng(graine).uniform(seuil * 1e-3, seuil, da.shape).astype("float32")
    return da.where(~(da < seuil), xr.DataArray(bruit, dims=da.dims, coords=da.coords)).assign_attrs(da.attrs)


def _groupe(reglages: dict):
    if reglages["regroupement"] == "time.dayofyear":
        return xsdba.Grouper("time.dayofyear", window=reglages["fenetre_jours"])
    return reglages["regroupement"]


def _quantiles(classe, ref, passe, futur, variable: str, r: dict):
    genre = "+" if variable == "tasmax" else "*"
    if variable == "pr":
        ref, passe, futur = (ajouter_bruit_pluie(x, r["pluie_bruit_mm"], _GRAINE + i)
                             for i, x in enumerate((ref, passe, futur)))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        modele = classe.train(ref, passe, nquantiles=r["n_quantiles"], group=_groupe(r), kind=genre)
        sorties = [modele.adjust(x, interp=r["interpolation_facteurs"]).load() for x in (passe, futur)]
    if variable == "pr":
        sorties = [x.where(~(x < r["pluie_zero_mm"]), 0.0) for x in sorties]
    return [x.transpose("time", "lat", "lon").astype("float32").assign_attrs(ref.attrs).rename(variable)
            for x in sorties]


def corriger(methode: str, ref: xr.DataArray, passe: xr.DataArray, futur: xr.DataArray,
             variable: str, reglages: dict | None = None) -> tuple[xr.DataArray, xr.DataArray]:
    """Renvoie (passé corrigé, futur corrigé).

    ref    : ERA5 sur la période d'apprentissage, grille fine
    passe  : modèle, même période, déjà interpolé sur la grille fine
    futur  : modèle à corriger, déjà interpolé sur la grille fine
    """
    if ref.sizes["lat"] != passe.sizes["lat"] or ref.sizes["lon"] != passe.sizes["lon"]:
        raise ValueError("ref et passe doivent être sur la même grille : interpole d'abord le modèle.")
    if ref.attrs.get("units") != passe.attrs.get("units") or ref.attrs.get("units") != futur.attrs.get("units"):
        raise ValueError("Les unités de ref, passe et futur sont différentes.")
    r = {**reglages_par_defaut(), **(reglages or {})}
    if methode == "interpolation":
        return passe, futur
    if methode == "EQM":
        return tuple(_quantiles(xsdba.EmpiricalQuantileMapping, ref, passe, futur, variable, r))
    if methode == "QDM":
        return tuple(_quantiles(xsdba.QuantileDeltaMapping, ref, passe, futur, variable, r))
    if methode == "BCSD":
        raise NotImplementedError("BCSD est ajouté à l'étape 3.3, dans son environnement séparé.")
    raise ValueError(f"Méthode inconnue : « {methode} ».")

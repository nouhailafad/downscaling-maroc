"""Moteur de correction : EQM et QDM pour tous les points à la fois.

On apprend une fois sur le passé, puis on applique au passé et à chaque futur.

    correction = apprendre("QDM", era5, modele_passe, "tasmax")
    futur_corrige = correction.appliquer(modele_futur)

Les tableaux ont le temps en premier, puis n'importe quelles dimensions : (time, lat, lon) ou (time, point).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import xarray as xr

from src.config import charger_config

VERSION_MOTEUR = 2             # à augmenter si le calcul change : le cache est alors refait
METHODES_MOTEUR = ("interpolation", "EQM", "QDM")
PLAFOND_MINIMAL_MM = 10.0      # dans les lieux très secs, le maximum local ne veut presque rien dire
_PETIT = 1e-6
_PAS_CENTRES = 5               # avec time.dayofyear : une correction tous les 5 jours


def reglages_moteur(reglages: dict | None = None) -> dict:
    """Réglages de config.yaml, avec les changements demandés. Un nom inconnu est refusé."""
    c = charger_config()["downscaling"]
    r = {k: v for k, v in c.items() if k != "alternatives"}
    inconnus = set(reglages or {}) - set(r)
    if inconnus:
        raise ValueError(f"Réglages inconnus : {sorted(inconnus)}. Possibles : {sorted(r)}.")
    return {**r, **(reglages or {})}


# ---------------------------------------------------------------- outils sur les tableaux (points, jours)

def _colonnes(da: xr.DataArray) -> np.ndarray:
    """Tableau (points, jours) : les calculs suivent la mémoire et vont beaucoup plus vite."""
    da = da.transpose("time", ...)
    return np.ascontiguousarray(da.values.reshape(da.sizes["time"], -1).T, dtype=np.float32)


def _bruiter(v: np.ndarray, seuil: float, graine: int) -> np.ndarray:
    """Remplace les pluies sous `seuil` par un bruit minuscule : diviser par zéro devient impossible."""
    bruit = np.random.default_rng(graine).random(v.shape, dtype=np.float32) * seuil
    return np.where(v < seuil, np.maximum(bruit, seuil * 1e-3), v)


def _niveaux(r: dict) -> np.ndarray:
    """n niveaux réguliers, puis quelques niveaux très hauts.

    Avec 50 niveaux, le dernier est 99 %. Au Sahara, presque toute la pluie tombe dans le dernier 1 % des jours :
    sans niveaux plus hauts, un tiers de cette pluie disparaissait.
    """
    n = r["n_quantiles"]
    reguliers, hauts = (np.arange(n) + 0.5) / n, np.asarray(sorted(r["quantiles_hauts"]), dtype=float)
    return np.concatenate([reguliers[reguliers < hauts[0] - 1e-9], hauts]) if len(hauts) else reguliers


def _quantiles(v: np.ndarray, niveaux: np.ndarray) -> np.ndarray:
    """Quantiles de chaque ligne. Identique à np.quantile, en plus rapide."""
    v = np.sort(v, axis=1)
    position = niveaux * (v.shape[1] - 1)
    bas = position.astype(int)
    part = (position - bas).astype(np.float32)
    return v[:, bas] * (1 - part) + v[:, np.minimum(bas + 1, v.shape[1] - 1)] * part


def _lire(q: np.ndarray, rang: np.ndarray, niveaux: np.ndarray, proche: bool) -> np.ndarray:
    """Valeur des quantiles `q` (points, n) aux rangs demandés (points, jours)."""
    n = q.shape[1]
    z = np.interp(rang, niveaux, np.arange(n))             # position entre deux niveaux ; bloquée aux extrémités
    ligne = np.arange(len(q))[:, None]
    if proche:
        return q[ligne, np.rint(z).astype(int)]
    i = np.minimum(z.astype(int), n - 2)
    part = (z - i).astype(np.float32)
    return q[ligne, i] * (1 - part) + q[ligne, i + 1] * part


def _groupes(temps: xr.DataArray, r: dict) -> list[tuple[np.ndarray, np.ndarray]]:
    """Liste de (jours à corriger, jours qui servent à compter les rangs).

    time.month     : 12 groupes, les mêmes jours dans les deux rôles
    time.dayofyear : une fenêtre glissante de 31 jours, centrée tous les 5 jours
    """
    if r["regroupement"] == "time.month":
        mois = temps.dt.month.values
        return [(np.flatnonzero(mois == m),) * 2 for m in range(1, 13)]
    if r["regroupement"] != "time.dayofyear":
        raise ValueError(f"Regroupement inconnu : {r['regroupement']}.")
    jour = temps.dt.dayofyear.values - 1
    sortie = []
    for debut in range(0, 365, _PAS_CENTRES):
        centre = debut + _PAS_CENTRES // 2
        distance = np.abs(jour - centre)
        distance = np.minimum(distance, 365 - distance)                      # décembre touche janvier
        sortie.append((np.flatnonzero(jour // _PAS_CENTRES == debut // _PAS_CENTRES),
                       np.flatnonzero(distance <= r["fenetre_jours"] // 2)))
    return sortie


# ---------------------------------------------------------------- correction

@dataclass
class Correction:
    """Une correction apprise. Elle ne contient que des quantiles d'années d'apprentissage."""

    methode: str
    variable: str
    reglages: dict
    q_ref: np.ndarray | None = None        # (groupes, points, quantiles) : ERA5
    q_mod: np.ndarray | None = None        # idem : modèle passé
    plafond: np.ndarray | None = None      # (points,) : pluie maximale acceptée, en mm
    stats: dict = field(default_factory=dict)

    def appliquer(self, x: xr.DataArray, graine: int = 2) -> xr.DataArray:
        """Corrige une période du même modèle. `stats` contient ensuite le nombre de valeurs plafonnées."""
        x = x.transpose("time", ...)
        if self.methode == "interpolation":
            return x
        r, pluie = self.reglages, self.variable == "pr"
        v = _colonnes(x)
        if v.shape[0] != self.q_ref.shape[1]:
            raise ValueError(f"{v.shape[0]} points reçus, {self.q_ref.shape[1]} appris.")
        _refuser_les_vides(v, "x")
        if pluie:
            v = _bruiter(v, r["pluie_bruit_mm"], graine)
        niveaux, proche = _niveaux(r), r["interpolation_facteurs"] == "nearest"
        y = np.empty_like(v)
        rapports_plafonnes = 0
        for g, (jours, voisins) in enumerate(_groupes(x.time, r)):
            if len(jours) == 0:
                continue
            a_corriger, q_ref, q_mod = v[:, jours], self.q_ref[g], self.q_mod[g]
            if self.methode == "QDM":                                        # rang dans SA période
                echantillon = np.sort(v[:, voisins], axis=1)
                rang = np.stack([np.searchsorted(e, c) for e, c in zip(echantillon, a_corriger, strict=True)])
                rang = (rang + 0.5) / echantillon.shape[1]
            else:                                                            # EQM : rang dans le passé du modèle
                rang = np.stack([np.interp(c, q, niveaux) for c, q in zip(a_corriger, q_mod, strict=True)])
            era5, passe = _lire(q_ref, rang, niveaux, proche), _lire(q_mod, rang, niveaux, proche)
            if not pluie:
                y[:, jours] = era5 + (a_corriger - passe)
                continue
            rapport = a_corriger / np.maximum(passe, _PETIT)
            trop = rapport > r["pluie_rapport_max"]
            rapports_plafonnes += int((trop & (era5 * rapport >= r["pluie_zero_mm"])).sum())
            y[:, jours] = era5 * np.minimum(rapport, r["pluie_rapport_max"])
        if pluie:
            trop = y > self.plafond[:, None]
            y = np.minimum(y, self.plafond[:, None])
            y[y < r["pluie_zero_mm"]] = 0.0
            self.stats = {"valeurs": y.size, "jours_de_pluie": int((y > 0).sum()), "rapports_plafonnes": rapports_plafonnes,
                          "valeurs_plafonnees": int(trop.sum())}
        return x.copy(data=y.T.reshape(x.shape)).assign_attrs(x.attrs)


def _refuser_les_vides(v: np.ndarray, nom: str) -> None:
    if not np.isfinite(v).all():
        raise ValueError(f"{nom} contient {int((~np.isfinite(v)).sum())} valeur(s) vide(s) : lance le contrôle qualité.")


def apprendre(methode: str, ref: xr.DataArray, passe: xr.DataArray, variable: str, reglages: dict | None = None) -> Correction:
    """Apprend la correction. `ref` (ERA5) et `passe` (modèle) couvrent les mêmes années et les mêmes points."""
    r = reglages_moteur(reglages)
    if methode not in METHODES_MOTEUR:
        raise ValueError(f"Méthode inconnue du moteur : « {methode} ». Possibles : {', '.join(METHODES_MOTEUR)}.")
    if ref.attrs.get("units") != passe.attrs.get("units"):
        raise ValueError(f"Unités différentes : {ref.attrs.get('units')} et {passe.attrs.get('units')}.")
    if methode == "interpolation":
        return Correction(methode, variable, r)
    a, b = _colonnes(ref), _colonnes(passe)
    if a.shape != b.shape:
        raise ValueError(f"ref {a.shape} et passe {b.shape} n'ont pas les mêmes points ou les mêmes jours.")
    _refuser_les_vides(a, "ref")
    _refuser_les_vides(b, "passe")
    plafond = None
    if variable == "pr":
        plafond = r["pluie_multiple_max"] * np.maximum(a.max(axis=1), PLAFOND_MINIMAL_MM)
        a, b = _bruiter(a, r["pluie_bruit_mm"], 0), _bruiter(b, r["pluie_bruit_mm"], 1)
    niveaux = _niveaux(r)
    voisins = [g[1] for g in _groupes(ref.time, r)]
    if min(map(len, voisins)) < 30:
        raise ValueError("Trop peu de jours par groupe pour apprendre : au moins une année complète est nécessaire.")
    return Correction(methode, variable, r, np.stack([_quantiles(a[:, j], niveaux) for j in voisins]),
                      np.stack([_quantiles(b[:, j], niveaux) for j in voisins]), plafond)

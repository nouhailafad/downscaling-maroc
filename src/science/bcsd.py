"""BCSD, la méthode citée par le catalogue, avec `scikit-downscale` dans son environnement Python 3.9.

1. ERA5 et le modèle sont mis en moyennes mensuelles, sur la grille GROSSIÈRE du modèle.
2. scikit-downscale corrige ces moyennes (bcsd_env/bcsd.py).
3. L'écart (tasmax) ou le rapport (pr) à la moyenne est interpolé vers les points fins.
4. On le recombine avec la moyenne mensuelle FINE d'ERA5 : c'est elle qui apporte le relief.
5. Les jours du mois viennent du modèle, ajustés pour respecter la moyenne corrigée.

Deux pièges de la bibliothèque, vérifiés par des tests :
- elle attend des données MENSUELLES : en quotidien, elle gonfle la variabilité de 40 % ;
- pour la pluie, elle classe chaque période par rapport à elle-même. Le futur prédit seul perd
  tout son changement, sans message. Passé et futur sont donc prédits ENSEMBLE.
"""
from __future__ import annotations

import os
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import xarray as xr

from src.config import RACINE, charger_config
from src.donnees.masques import vers_points
from src.donnees.preparation import ERA5, ouvrir_prepare
from src.science.moteur import PLAFOND_MINIMAL_MM

VERSION_BCSD = 1
LIMITE_S = 600
PLUIE_MINIMALE = 1e-3          # mm/jour : la bibliothèque refuse une moyenne mensuelle nulle
RAPPORT_MOIS_MAX = 20.0        # sécurité sur le rapport mensuel ; compté dans les statistiques
_DEBUTS_MOIS = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334])
_LONGUEURS = np.array([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31])


class BcsdIndisponible(RuntimeError):
    """L'environnement Python 3.9 manque ou échoue. Les autres méthodes continuent."""


def python_bcsd() -> Path:
    """Python de l'environnement séparé, selon le système."""
    return RACINE / "bcsd_env" / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def disponible() -> bool:
    return python_bcsd().exists()


# ---------------------------------------------------------------- mois et cases

def en_mois(da: xr.DataArray) -> tuple[np.ndarray, np.ndarray]:
    """(moyennes de chaque mois, codes année * 12 + mois - 1). Années complètes de 365 jours."""
    v = da.transpose("time", ...).values
    if len(v) % 365:
        raise ValueError(f"{len(v)} jours : il faut des années complètes.")
    annees = da.time.dt.year.values[::365]
    debuts = (np.arange(len(annees))[:, None] * 365 + _DEBUTS_MOIS).ravel()
    longueurs = np.tile(_LONGUEURS, len(annees)).reshape(-1, *([1] * (v.ndim - 1)))
    moyennes = np.add.reduceat(v, debuts, axis=0, dtype="float64") / longueurs
    return moyennes.astype("float32"), (annees[:, None] * 12 + np.arange(12)).ravel()


def _plus_proche(axe: np.ndarray, valeurs: np.ndarray) -> np.ndarray:
    return np.abs(axe[:, None] - valeurs[None, :]).argmin(axis=0)


@dataclass
class Grossier:
    """Cases du modèle nécessaires aux points, et ERA5 moyenné dans ces cases."""

    lat: np.ndarray
    lon: np.ndarray
    masque: np.ndarray           # (lat, lon) : cases utilisées
    era5: np.ndarray             # (mois, case)
    mois: np.ndarray

    def valeurs(self, da: xr.DataArray) -> np.ndarray:
        return en_mois(da)[0][:, self.masque]

    def vers_points(self, v: np.ndarray, masque_points: xr.DataArray) -> np.ndarray:
        """Interpole (mois, case) vers les points. Une case sans valeur prend celle de la case la plus proche."""
        i, j = np.nonzero(self.masque)
        lat, lon = np.meshgrid(np.arange(len(self.lat)), np.arange(len(self.lon)), indexing="ij")
        proche = ((lat.ravel()[:, None] - i) ** 2 + (lon.ravel()[:, None] - j) ** 2).argmin(axis=1)
        champ = xr.DataArray(v[:, proche].reshape(len(v), *self.masque.shape), dims=("time", "lat", "lon"),
                             coords={"lat": self.lat, "lon": self.lon})
        return vers_points(champ, masque_points).values


def preparer_grossier(modele: xr.DataArray, ref: xr.DataArray, masque_points: xr.DataArray) -> Grossier:
    """Moyenne ERA5 dans chaque case du modèle. Seules les cases voisines des points sont gardées."""
    lat, lon = modele.lat.values, modele.lon.values
    i, j = np.nonzero(masque_points.values)
    utile = np.zeros((len(lat), len(lon)), dtype=bool)
    a = np.clip(np.searchsorted(lat, masque_points.lat.values[i]) - 1, 0, len(lat) - 2)
    b = np.clip(np.searchsorted(lon, masque_points.lon.values[j]) - 1, 0, len(lon) - 2)
    for da in (0, 1):
        for db in (0, 1):
            utile[a + da, b + db] = True
    mensuel, mois = en_mois(ref)
    case = (_plus_proche(lat, ref.lat.values)[:, None] * len(lon) + _plus_proche(lon, ref.lon.values)[None, :]).ravel()
    nombre = np.bincount(case, minlength=utile.size)
    plat = mensuel.reshape(len(mensuel), -1)
    somme = np.stack([np.bincount(case, weights=m, minlength=utile.size) for m in plat])
    utile &= nombre.reshape(utile.shape) > 0                  # au bord, une case peut ne contenir aucun point d'ERA5
    choix = utile.ravel()
    return Grossier(lat, lon, utile, (somme[:, choix] / nombre[choix]).astype("float32"), mois)


# ---------------------------------------------------------------- appel de l'autre environnement

def lancer(travaux: list[dict], variable: str) -> list[np.ndarray]:
    """Envoie les travaux à scikit-downscale. Deux fichiers NetCDF servent d'échange."""
    if not disponible():
        raise BcsdIndisponible("Environnement BCSD absent. Lance : python scripts/installer_bcsd.py")
    with tempfile.TemporaryDirectory() as dossier:
        entree, sortie = Path(dossier) / "entree.nc", Path(dossier) / "sortie.nc"
        ds = xr.Dataset(attrs={"variable": variable, "travaux": len(travaux)})
        for i, t in enumerate(travaux):
            for nom in ("x_fit", "y_fit", "x_pred"):
                v = np.maximum(t[nom], PLUIE_MINIMALE) if variable == "pr" else t[nom]
                ds[f"{nom}_{i}"] = ((f"{'p' if nom == 'x_pred' else 'f'}_{i}", "case"), np.asarray(v, dtype="float32"))
            ds[f"mois_fit_{i}"] = (f"f_{i}", np.asarray(t["mois_fit"], dtype="int32"))
            ds[f"mois_pred_{i}"] = (f"p_{i}", np.asarray(t["mois_pred"], dtype="int32"))
        ds.to_netcdf(entree, engine="netcdf4", encoding={n: {"_FillValue": None} for n in ds.data_vars})
        try:
            r = subprocess.run([str(python_bcsd()), "-W", "ignore", str(RACINE / "bcsd_env" / "bcsd.py"), str(entree), str(sortie)],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=LIMITE_S, env={**os.environ, "PYTHONUTF8": "1"})
        except (OSError, subprocess.TimeoutExpired) as e:
            raise BcsdIndisponible(f"BCSD n'a pas pu tourner : {type(e).__name__}.") from e
        if r.returncode or not sortie.exists():
            raise BcsdIndisponible("BCSD a échoué : " + r.stdout.decode("utf-8", "replace").strip()[-400:])
        with xr.open_dataset(sortie) as s:
            return [s[f"anomalie_{i}"].values for i in range(len(travaux))]


# ---------------------------------------------------------------- recombinaison

def _moyenne_par_mois(v: np.ndarray, mois: np.ndarray) -> np.ndarray:
    """(12, points) : moyenne de chaque mois du calendrier."""
    return np.stack([v[mois % 12 == m].mean(axis=0) for m in range(12)])


def desagreger(quotidien: xr.DataArray, cible: np.ndarray, variable: str, plafond: np.ndarray | None) -> tuple[xr.DataArray, dict]:
    """Garde les jours du modèle, mais force la moyenne de chaque mois à valoir `cible` (mois, point)."""
    v = quotidien.transpose("time", "point").values
    moyenne, _ = en_mois(quotidien)
    annees = len(v) // 365
    numero = (np.repeat(np.arange(12), _LONGUEURS)[None, :] + 12 * np.arange(annees)[:, None]).ravel()    # mois de chaque jour
    if variable == "tasmax":
        return quotidien.copy(data=(v + (cible - moyenne)[numero]).astype("float32")), {}
    rapport = cible / np.maximum(moyenne, PLUIE_MINIMALE)
    y = v * np.minimum(rapport, RAPPORT_MOIS_MAX)[numero]
    trop = y > plafond
    y = np.minimum(y, plafond)
    y[y < charger_config()["downscaling"]["pluie_zero_mm"]] = 0.0
    stats = {"valeurs": y.size, "jours_de_pluie": int((y > 0).sum()), "valeurs_plafonnees": int(trop.sum()),
             "rapports_plafonnes": int(((rapport > RAPPORT_MOIS_MAX)[numero] & (y > 0)).sum())}
    return quotidien.copy(data=y.astype("float32")), stats


def corriger_bcsd(modele: str, variable: str, taches: list[dict], masque: xr.DataArray) -> list[tuple[xr.DataArray, dict]]:
    """Corrige plusieurs périodes en un seul appel à l'autre environnement.

    Chaque tâche : {"apprentissage": années, "experience", "debut", "fin", "garder": années}
    Pour la pluie, la période est toujours prédite avec les années d'apprentissage.
    """
    ref = ouvrir_prepare(ERA5, variable)
    passe = ouvrir_prepare(modele, variable)
    g = preparer_grossier(passe, ref, masque)
    x_passe = g.valeurs(passe)
    ref_points = vers_points(ref, masque)
    fin_ref, _ = en_mois(ref_points)
    jours_max = ref_points.values
    annees_jours = ref_points.time.dt.year.values
    travaux, quotidiens = [], []
    for t in taches:
        appris = np.isin(g.mois // 12, t["apprentissage"])
        da = passe if t["experience"] == "historical" else ouvrir_prepare(modele, variable, t["experience"], t["debut"], t["fin"])
        da = da.isel(time=np.isin(da.time.dt.year.values, t["garder"]))
        x, mois = g.valeurs(da), en_mois(da)[1]
        if variable == "pr" and not set(mois) <= set(g.mois[appris]):          # ensemble, trié par date
            neuf = ~np.isin(mois, g.mois[appris])
            x, mois = np.concatenate([x_passe[appris], x[neuf]]), np.concatenate([g.mois[appris], mois[neuf]])
            ordre = np.argsort(mois)
            x, mois = x[ordre], mois[ordre]
        travaux.append({"x_fit": x_passe[appris], "y_fit": g.era5[appris], "mois_fit": g.mois[appris], "x_pred": x, "mois_pred": mois})
        quotidiens.append(vers_points(da, masque))
    sorties = []
    for t, w, q, anomalie in zip(taches, travaux, quotidiens, lancer(travaux, variable), strict=True):
        appris = np.isin(g.mois // 12, t["apprentissage"])
        if variable == "pr":                                                    # le passé corrigé doit avoir une moyenne de 1
            dans = np.isin(w["mois_pred"], g.mois[appris])
            base = _moyenne_par_mois(anomalie[dans], w["mois_pred"][dans])
            anomalie = anomalie / np.maximum(base, 1e-6)[w["mois_pred"] % 12]
        garder = np.isin(w["mois_pred"] // 12, t["garder"])
        fine = g.vers_points(anomalie[garder], masque)
        climat = _moyenne_par_mois(fin_ref[appris], g.mois[appris])[w["mois_pred"][garder] % 12]
        cible = climat + fine if variable == "tasmax" else climat * np.maximum(fine, 0)
        plafond = None
        if variable == "pr":
            maxi = jours_max[np.isin(annees_jours, t["apprentissage"])].max(axis=0)
            plafond = charger_config()["downscaling"]["pluie_multiple_max"] * np.maximum(maxi, PLAFOND_MINIMAL_MM)
        sorties.append(desagreger(q, cible, variable, plafond))
    return sorties

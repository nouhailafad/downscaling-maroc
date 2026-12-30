"""Les huit indicateurs : de « température corrigée » à « combien de jours au-dessus de 35 °C en plus ? ».

Ordre toujours respecté :
  indicateur par point et par année → moyenne sur la période → moyenne de zone → différence
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass

import numpy as np
import xarray as xr

from src.agents.contrats import variable_de
from src.config import charger_config, dossier_donnees
from src.donnees.masques import masque_zone, moyenne_masque, vers_carte, vers_points
from src.donnees.preparation import ERA5, ouvrir_prepare
from src.science.execution import PASSE, VERSION_BCSD, VERSION_MOTEUR, _cle, _periodes, executer, points_de_calcul
from src.science.metriques import par_annee, plus_longue_serie

VERSION_INDICES = 1
SEUIL_CHAUD = 35.0             # °C, pour TX35
JOURS_CANICULE = 3             # longueur minimale d'une série, pour VCJ
NOMS = {
    "TXmoy": "Température maximale moyenne", "TXx": "Jour le plus chaud de l'année", "TX35": "Jours au-dessus de 35 °C",
    "VCJ": "Jours de vague de chaleur", "PRtot": "Pluie totale de l'année", "R1": "Jours de pluie",
    "CDD": "Plus longue série de jours secs", "RX1": "Plus forte pluie en un jour",
}
UNITES = {"TXmoy": "°C", "TXx": "°C", "TX35": "jours", "VCJ": "jours", "PRtot": "mm", "R1": "jours", "CDD": "jours", "RX1": "mm"}
EN_POURCENTAGE = ("PRtot", "RX1")


# ---------------------------------------------------------------- indicateurs

def seuil_canicule(passe: xr.DataArray) -> np.ndarray:
    """90e centile de mai à septembre, par point. Calculé sur le passé corrigé du même modèle."""
    ete = passe.transpose("time", "point").values[np.isin(passe.time.dt.month.values, range(5, 10))]
    return np.quantile(ete.T, 0.9, axis=1).astype("float32")


def jours_en_serie(vrai: np.ndarray, minimum: int) -> np.ndarray:
    """Garde seulement les « vrai » qui appartiennent à une série d'au moins `minimum` jours. Axe 0 : le temps."""
    longueur = np.zeros(vrai.shape, dtype=np.int32)
    courante = np.zeros(vrai.shape[1:], dtype=np.int32)
    for i, jour in enumerate(vrai):                                    # longueur de la série jusqu'à ce jour
        courante = np.where(jour, courante + 1, 0)
        longueur[i] = courante
    finale = np.zeros(vrai.shape[1:], dtype=np.int32)
    for i in range(len(vrai) - 1, -1, -1):                             # en remontant : longueur totale de la série
        finale = np.where(vrai[i], np.maximum(finale, longueur[i]), 0)
        longueur[i] = finale
    return longueur >= minimum


def indices_annuels(da: xr.DataArray, variable: str, seuil_vcj: np.ndarray | None = None) -> xr.Dataset:
    """Les quatre indicateurs d'une variable, dimensions (annee, point).

    CDD est compté par année civile : la saison sèche du Maroc va de mai à octobre, elle n'est donc pas coupée.
    """
    da = da.transpose("time", "point")
    v = par_annee(da)
    if variable == "tasmax":
        if seuil_vcj is None:
            raise ValueError("VCJ demande le seuil du passé corrigé : utilise seuil_canicule.")
        chaud = jours_en_serie(da.values > seuil_vcj, JOURS_CANICULE)
        t = {"TXmoy": v.mean(axis=1), "TXx": v.max(axis=1), "TX35": (v > SEUIL_CHAUD).sum(axis=1),
             "VCJ": chaud.reshape(v.shape).sum(axis=1)}
    else:
        humide = charger_config()["downscaling"]["jour_humide_mm"]
        t = {"PRtot": v.sum(axis=1), "R1": (v >= humide).sum(axis=1), "CDD": plus_longue_serie(v < humide, axe=1), "RX1": v.max(axis=1)}
    annees = da.time.dt.year.values[::365]
    return xr.Dataset({k: (("annee", "point"), x.astype("float32"), {"units": UNITES[k]}) for k, x in t.items()},
                      coords={"annee": annees, "lat": ("point", da.lat.values), "lon": ("point", da.lon.values)})


# ---------------------------------------------------------------- calcul complet, avec cache

def _chemin(nom: str, cle: list):
    empreinte = hashlib.sha256(json.dumps([VERSION_INDICES, SEUIL_CHAUD, JOURS_CANICULE, *cle], default=str).encode()).hexdigest()[:16]
    return dossier_donnees() / "indices" / f"{nom}_{empreinte}.nc"


def _garder(chemin, series: dict[str, xr.Dataset]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    tout = xr.merge([ds.rename({"annee": f"annee_{p}", **{k: f"{k}__{p}" for k in ds.data_vars}}) for p, ds in series.items()], compat="override")
    provisoire = chemin.with_suffix(f".{os.getpid()}.tmp")
    try:
        tout.to_netcdf(provisoire, engine="netcdf4")
        os.replace(provisoire, chemin)
    finally:
        provisoire.unlink(missing_ok=True)


def _relire(chemin, periodes: list[str]) -> dict[str, xr.Dataset] | None:
    if not chemin.exists():
        return None
    try:
        with xr.open_dataset(chemin) as ds:
            ds = ds.load()
        return {p: ds[[k for k in ds.data_vars if str(k).endswith(f"__{p}")]].rename(
            {f"annee_{p}": "annee", **{k: str(k).split("__")[0] for k in ds.data_vars if str(k).endswith(f"__{p}")}}) for p in periodes}
    except (OSError, KeyError, ValueError):
        return None


def calculer_indices(modele: str, variable: str, methode: str, reglages: dict | None = None, etendue: str = "terre") -> dict[str, xr.Dataset]:
    """Indicateurs annuels du passé et de tous les futurs : {"passe": ..., "ssp585_2081_2100": ...}.

    On calcule sur toute la terre de la carte : les cartes et les moyennes de zone viennent des mêmes nombres.
    Seuls les indicateurs sont gardés, pas les 26 Go de données quotidiennes.
    """
    masque = points_de_calcul(etendue)
    chemin = _chemin(f"{modele}_{variable}_{methode}", [_cle(modele, variable, methode, reglages or {}, masque), VERSION_MOTEUR, VERSION_BCSD])
    relu = _relire(chemin, list(_periodes()))
    if relu is not None:
        return relu
    r = executer(modele, variable, methode, reglages, etendue, cache=etendue == "zones")       # la validation a déjà corrigé ces points
    seuil = seuil_canicule(r.passe) if variable == "tasmax" else None
    series = {PASSE: r.passe, **{f"{s}_{p.replace('-', '_')}": da for (s, p), da in r.futurs.items()}}
    resultat = {nom: indices_annuels(da, variable, seuil) for nom, da in series.items()}
    _garder(chemin, resultat)
    return resultat


def indices_era5(variable: str, etendue: str = "terre") -> xr.Dataset:
    """Les mêmes indicateurs dans ERA5, pour comparer avec le passé corrigé."""
    da = vers_points(ouvrir_prepare(ERA5, variable), points_de_calcul(etendue))
    return indices_annuels(da, variable, seuil_canicule(da) if variable == "tasmax" else None)


# ---------------------------------------------------------------- changements

@dataclass(frozen=True)
class Changement:
    code: str
    zone: str
    passe: float               # moyenne du passé, dans l'unité de l'indicateur
    futur: float
    valeur: float              # changement
    unite: str                 # unité du changement : °C, jours, % ou mm
    zone_seche: bool = False   # moins de 50 mm par an : un pourcentage n'aurait pas de sens


def cle_futur(scenario: str, periode: str) -> str:
    return f"{scenario}_{periode.replace('-', '_')}"


def moyenne_zone(ds: xr.Dataset, code: str, masque_zone: xr.DataArray, masque_calcul: xr.DataArray) -> float:
    """Moyenne sur les années, puis sur la zone, pondérée par la surface."""
    return float(moyenne_masque(vers_carte(ds[code].mean("annee"), masque_calcul), masque_zone))


def changement(passe: xr.Dataset, futur: xr.Dataset, code: str, zone: str, masque_zone: xr.DataArray, masque_calcul: xr.DataArray) -> Changement:
    """Futur corrigé moins passé corrigé, même modèle et même méthode.

    Un pourcentage est le rapport des moyennes de zone, jamais la moyenne des pourcentages :
    un point du désert qui passe de 1 à 3 mm (+200 %) écraserait tous les autres.
    """
    variable_de(code)                                                   # refuse un code inconnu
    a, b = (moyenne_zone(x, code, masque_zone, masque_calcul) for x in (passe, futur))
    seche = "PRtot" in passe and moyenne_zone(passe, "PRtot", masque_zone, masque_calcul) < charger_config()["pluie_seche_mm_an"]
    if code in EN_POURCENTAGE and not seche:
        return Changement(code, zone, a, b, 100.0 * (b / a - 1.0), "%", seche)
    return Changement(code, zone, a, b, b - a, UNITES[code], seche)


def chemin_des_changements(modele: str, variable: str, methode: str, reglages: dict | None = None):
    c = charger_config()
    cle = [_cle(modele, variable, methode, reglages or {}, points_de_calcul("zones")), VERSION_MOTEUR, VERSION_BCSD, c["zones"], c["pluie_seche_mm_an"]]
    return _chemin(f"{modele}_{variable}_{methode}_zones", cle).with_suffix(".json")


def changements_par_zone(modele: str, variable: str, methode: str, reglages: dict | None = None) -> dict[tuple[str, str, str, str], tuple[float, str]]:
    """(indicateur, zone, période, scénario) → (changement, unité), pour les six zones.

    Le résultat tient dans un petit fichier : une question relit 30 petits fichiers au lieu de 30 fichiers d'indicateurs.
    """
    c, calcul = charger_config(), points_de_calcul("zones")
    chemin = chemin_des_changements(modele, variable, methode, reglages)
    if chemin.exists():
        try:
            return {tuple(k.split("|")): (float(v), u) for k, (v, u) in json.loads(chemin.read_text(encoding="utf-8")).items()}
        except (ValueError, TypeError, AttributeError):
            pass                                                        # fichier abîmé : on recalcule
    series, sortie = calculer_indices(modele, variable, methode, reglages, etendue="zones"), {}
    for zone in c["zones"]:
        masque = masque_zone(zone)
        for code in c["indicateurs_par_variable"][variable]:
            for periode in c["periodes"]["futurs"]:
                for s in c["scenarios"]:
                    x = changement(series[PASSE], series[cle_futur(s, periode)], code, zone, masque, calcul)
                    sortie[code, zone, periode, s] = (x.valeur, x.unite)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(f".{os.getpid()}.tmp")
    try:
        provisoire.write_text(json.dumps({"|".join(k): v for k, v in sortie.items()}), encoding="utf-8")
        os.replace(provisoire, chemin)
    finally:
        provisoire.unlink(missing_ok=True)
    return sortie


def carte_changement(passe: xr.Dataset, futur: xr.Dataset, code: str, masque_calcul: xr.DataArray) -> xr.DataArray:
    """Changement en chaque point, pour une carte. En %, les lieux trop secs restent vides."""
    a, b = (vers_carte(x[code].mean("annee"), masque_calcul) for x in (passe, futur))
    if code not in EN_POURCENTAGE:
        return b - a
    pluie = vers_carte(passe["PRtot"].mean("annee"), masque_calcul)
    return (100.0 * (b / a - 1.0)).where(pluie >= charger_config()["pluie_seche_mm_an"])

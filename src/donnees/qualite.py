"""Contrôle qualité : un statut pour chaque fichier, avec des raisons précises.

ok      : utilisable
suspect : utilisable, mais à signaler au lecteur
casse   : ne pas utiliser
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import xarray as xr

from src.config import boite_attendue, charger_config
from src.donnees.chargement import normaliser

VERSION_CONTROLES = 1          # à augmenter si une règle change : tous les fichiers seront recontrôlés
MARGE_COORDONNEES = 1e-3


@dataclass
class ResultatQualite:
    """`exploitable` : la structure est bonne (dates, vides, grille). Seules des valeurs peuvent être fausses."""

    statut: str = "ok"
    raisons: list[str] = field(default_factory=list)
    mesures: dict[str, float] = field(default_factory=dict)
    exploitable: bool = True

    def casser(self, raison: str, structure: bool = False) -> None:
        self.statut = "casse"
        self.raisons.append(raison)
        if structure:
            self.exploitable = False

    def soupconner(self, raison: str) -> None:
        if self.statut == "ok":
            self.statut = "suspect"
        self.raisons.append(raison)


def zone_utile(da: xr.DataArray) -> xr.DataArray:
    """Points qui influencent nos zones : leurs rectangles, élargis d'une maille.

    L'interpolation utilise les voisins : une valeur fausse juste à côté d'une zone entre dans son résultat.
    """
    pas_lat, pas_lon = (float(abs(da[d].diff(d)).max()) if da.sizes[d] > 1 else 0.0 for d in ("lat", "lon"))
    masque = xr.zeros_like(da.isel(time=0, drop=True), dtype=bool)
    for z in charger_config()["zones"].values():
        lat0, lat1, lon0, lon1 = z["boite"]
        masque |= ((da.lat >= lat0 - pas_lat) & (da.lat <= lat1 + pas_lat)
                   & (da.lon >= lon0 - pas_lon) & (da.lon <= lon1 + pas_lon))
    return masque


def _nombre(x: float, chiffres: int = 1) -> str:
    return f"{x:.{chiffres}f}".replace(".", ",")


def _lieu(lat: float, lon: float) -> str:
    texte = f"{_nombre(abs(lat))}° {'N' if lat >= 0 else 'S'}, {_nombre(abs(lon))}° {'O' if lon < 0 else 'E'}"
    for z in charger_config()["zones"].values():
        lat0, lat1, lon0, lon1 = z["boite"]
        if lat0 <= lat <= lat1 and lon0 <= lon <= lon1:
            return f"{texte}, zone {z['nom']}"
    proches = {z["nom"]: max(z["boite"][0] - lat, lat - z["boite"][1], 0) + max(z["boite"][2] - lon, lon - z["boite"][3], 0)
               for z in charger_config()["zones"].values()}
    voisine = min(proches, key=proches.get)
    return f"{texte}, à côté de la zone {voisine}" if proches[voisine] <= 3 else texte


def _controler_dates(da: xr.DataArray, debut: int, fin: int, r: ResultatQualite) -> None:
    dates = da.indexes["time"]
    attendus = (fin - debut + 1) * 365
    if len(dates) != attendus:
        r.casser(f"{len(dates)} jours trouvés, {attendus} attendus de {debut} à {fin}", structure=True)
    if not dates.is_unique:
        r.casser(f"{len(dates) - dates.nunique()} date(s) en double", structure=True)
    if not dates.is_monotonic_increasing:
        r.casser("dates dans le désordre", structure=True)
    if len(dates) and (dates.min().year, dates.max().year) != (debut, fin):
        r.casser(f"période {dates.min().year}-{dates.max().year} au lieu de {debut}-{fin}", structure=True)


def _controler_couverture(da: xr.DataArray, r: ResultatQualite) -> None:
    lat0, lat1, lon0, lon1 = boite_attendue()
    m = MARGE_COORDONNEES
    if (float(da.lat.min()) > lat0 + m or float(da.lat.max()) < lat1 - m
            or float(da.lon.min()) > lon0 + m or float(da.lon.max()) < lon1 - m):
        r.casser(f"grille trop petite : latitudes {_nombre(float(da.lat.min()))} à {_nombre(float(da.lat.max()))}, "
                 f"longitudes {_nombre(float(da.lon.min()))} à {_nombre(float(da.lon.max()))}", structure=True)


def _controler_plage(da: xr.DataArray, utile: xr.DataArray, regles: dict, unite: str, r: ResultatQualite) -> None:
    """Une valeur impossible casse le fichier dans la zone utile, et le rend suspect ailleurs."""
    bas = regles.get("negatif_tolere", regles["min"])
    for nom, extreme, limite, depasse in (("maximum", da.max("time"), regles["max"], lambda x: x > regles["max"]),
                                          ("minimum", da.min("time"), bas, lambda x: x < bas)):
        for masque, ou, signaler in ((utile, "", r.casser), (~utile, " (hors de la zone utile)", r.soupconner)):   # le plus grave d'abord
            champ = extreme.where(masque & depasse(extreme))
            if not bool(champ.notnull().any()):
                continue
            pire = champ.where(champ == (champ.max() if nom == "maximum" else champ.min()), drop=True).stack(p=("lat", "lon")).dropna("p")[0]
            signaler(f"{nom} impossible : {_nombre(float(pire))} {unite} à {_lieu(float(pire.lat), float(pire.lon))}{ou}, limite {limite:g}")
            break


def controler(da: xr.DataArray, variable: str, debut: int, fin: int) -> ResultatQualite:
    """Contrôle un fichier déjà converti aux conventions du projet."""
    r = ResultatQualite()
    regles = charger_config()["qualite"][variable]
    unite = {"tasmax": "°C", "pr": "mm/jour"}[variable]
    _controler_dates(da, debut, fin, r)
    _controler_couverture(da, r)
    vides = int(da.isnull().sum())
    if vides:
        r.casser(f"{vides} valeur(s) vide(s)", structure=True)
    if da.size == 0 or vides == da.size:
        return r

    utile = zone_utile(da)
    if not bool(utile.any()):
        return r
    dedans = da.values[:, utile.transpose("lat", "lon").values]              # (jours, points utiles)
    moyenne = float(np.nanmean(dedans, dtype="float64"))
    r.mesures = {"min": float(da.min()), "max": float(da.max()), "max_utile": float(np.nanmax(dedans)), "moyenne_utile": moyenne}

    if variable == "tasmax" and moyenne > 150:
        r.casser(f"moyenne de {_nombre(moyenne)} : ce sont des kelvins, étiquetés °C", structure=True)
        return r
    if variable == "pr" and 0 <= moyenne * 365 < 1:
        r.casser(f"{_nombre(moyenne * 365, 4)} mm par an : l'unité est sans doute fausse", structure=True)
        return r
    _controler_plage(da, utile, regles, unite, r)
    if variable == "pr":
        total = moyenne * 365
        if total > regles["total_annuel_max"]:
            r.soupconner(f"{total:.0f} mm par an en moyenne, limite {regles['total_annuel_max']:.0f}")
        return r

    if not regles["moyenne_min"] <= moyenne <= regles["moyenne_max"]:
        r.soupconner(f"moyenne inhabituelle : {_nombre(moyenne)} °C")
    mois = da.time.dt.month.values
    if (mois == 1).any() and (mois == 7).any():
        if np.nanmean(dedans[mois == 7]) <= np.nanmean(dedans[mois == 1]):
            r.casser("juillet n'est pas plus chaud que janvier : dates ou hémisphère faux")
        if float(da.lat.max() - da.lat.min()) >= 8:          # sur une petite zone, le relief compte plus que la latitude
            hiver = np.nanmean(da.values[mois == 1], axis=(0, 2))
            n = max(1, da.sizes["lat"] // 4)
            if hiver[:n].mean() <= hiver[-n:].mean():
                r.casser("en janvier, le sud est plus froid que le nord : latitudes inversées")
    return r


def controler_fichier(chemin: Path, variable: str, debut: int, fin: int,
                      empreinte: str = "") -> tuple[ResultatQualite, xr.DataArray | None]:
    """Ouvre puis contrôle un fichier brut. Un fichier illisible est « casse », il n'arrête pas le programme."""
    r = ResultatQualite()
    if empreinte and hashlib.sha256(chemin.read_bytes()).hexdigest()[:len(empreinte)] != empreinte:
        r.casser("fichier différent de celui qui a été extrait : copie abîmée", structure=True)
        return r, None
    try:
        with xr.open_dataset(chemin) as ds:
            da = normaliser(ds[variable].load(), variable)
    except Exception as e:                                   # noqa: BLE001 : HDF5, encodage, variable absente, unité inconnue...
        r.casser(f"fichier illisible : {type(e).__name__}, {str(e)[:120]}", structure=True)
        return r, None
    return controler(da, variable, debut, fin), da


def verifier_rechauffement(passe: dict[str, float], futur: dict[str, float]) -> str | None:
    """Sous SSP5-8.5, un futur plus froid que le passé signale un fichier mal étiqueté."""
    if futur["moyenne_utile"] < passe["moyenne_utile"]:
        ecart = _nombre(passe["moyenne_utile"] - futur["moyenne_utile"])
        return f"SSP5-8.5 plus froid que le passé de {ecart} °C : fichiers peut-être échangés"
    return None


def nettoyer(da: xr.DataArray, variable: str) -> xr.DataArray:
    """Met à zéro les pluies négatives minuscules, dues au codage des nombres."""
    if variable != "pr":
        return da
    return da.clip(min=0.0, keep_attrs=True).astype(np.float32)

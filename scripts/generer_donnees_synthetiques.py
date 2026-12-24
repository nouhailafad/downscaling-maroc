"""Fabrique de fausses données au même format que les vraies.

But : coder et tester sans attendre la fin des téléchargements.
Zone couverte : 30,75-33,75 N et 9-6 O (Casablanca-Settat en partie, Marrakech-Haut Atlas en partie).

Lancer :  python scripts/generer_donnees_synthetiques.py
Utiliser : variable d'environnement MODE_DONNEES=synthetiques

ATTENTION : ces valeurs sont INVENTÉES. Elles ne doivent jamais apparaître dans le rapport.
"""
from __future__ import annotations

import _commun  # noqa: F401
import cftime
import numpy as np
import pandas as pd
import xarray as xr

from src.config import RACINE, charger_config

SORTIE = RACINE / "donnees_synthetiques" / "brut"


def _dates(debut: int, fin: int, noleap: bool):
    if noleap:
        return xr.date_range(f"{debut}-01-01T12", f"{fin}-12-31T12", freq="D", calendar="noleap", use_cftime=True)
    return pd.date_range(f"{debut}-01-01T12", f"{fin}-12-31T12", freq="D")


def _saison(temps) -> np.ndarray:
    jour = np.array([int(t.strftime("%j")) for t in temps])
    return np.cos(2 * np.pi * (jour - 205) / 365)[:, None, None]      # maximum fin juillet


def _temperature(temps, lat, lon, decalage, ecart_type, rng):
    relief = 6.0 * np.exp(-((lat[:, None] - 31.2) ** 2 + (lon[None, :] + 7.9) ** 2))      # un faux Atlas, plus frais
    base = 25.0 - 0.6 * (lat[:, None] - 32) - relief
    bruit = rng.normal(0, 1, (len(temps), len(lat), len(lon)))
    return base[None] + 9.0 * _saison(temps) + decalage + ecart_type * bruit


def _pluie(temps, lat, lon, facteur, prob, echelle, rng):
    p = np.clip(prob * (1 - 0.85 * _saison(temps)), 0.01, 0.9)        # hiver humide, été sec
    forme = (len(temps), len(lat), len(lon))
    return facteur * rng.gamma(0.7, echelle, forme) * (rng.random(forme) < p)


def _ecrire(valeurs, temps, lat, lon, variable, unite, chemin, noms=("time", "lat", "lon")):
    da = xr.DataArray(valeurs.astype("float32"), dims=noms, name=variable,
                      coords={noms[0]: temps, noms[1]: lat, noms[2]: lon}, attrs={"units": unite})
    chemin.parent.mkdir(parents=True, exist_ok=True)
    da.to_netcdf(chemin)


def main() -> None:
    c = charger_config()
    debut, fin = c["periodes"]["passe"]
    lat, lon = np.arange(30.75, 33.76, 0.25), np.arange(-9.0, -5.99, 0.25)
    rng = np.random.default_rng(1)
    for annee in range(debut, fin + 1):
        t = _dates(annee, annee, False)
        _ecrire(_temperature(t, lat, lon, 0.02 * (annee - debut), 2.5, rng), t, lat, lon, "tasmax", "degC",
                SORTIE / "era5" / f"era5_tasmax_{annee}.nc")
        _ecrire(_pluie(t, lat, lon, 1.0, 0.18, 7.0, rng), t, lat, lon, "pr", "mm/d",
                SORTIE / "era5" / f"era5_pr_{annee}.nc")

    glat, glon = np.arange(28.0, 37.1, 1.5), np.arange(348.0, 357.1, 1.5)      # longitudes 0-360, comme CMIP6
    lignes = []
    for i, (modele, infos) in enumerate(c["modeles_candidats"].items()):
        rng = np.random.default_rng(100 + i)
        noleap = modele in ("INM-CM5-0", "GFDL-ESM4", "NorESM2-MM")
        biais, sd = rng.uniform(-3, 3), rng.uniform(2.5, 4.5)
        prob, echelle, pente_pluie = rng.uniform(0.25, 0.45), rng.uniform(3, 5), rng.uniform(-0.25, 0.06)
        experiences = [("historical", debut, fin, 0.0)]
        for sc in c["scenarios"]:
            force = {"ssp245": 0.55, "ssp585": 1.0}[sc]
            experiences += [(sc, a, b, force * (0.45 if a < 2060 else 1.0)) for a, b in c["periodes"]["futurs"].values()]
        for exp, a, b, force in experiences:
            t = _dates(a, b, noleap)
            lon180 = glon - 360
            tx = _temperature(t, glat, lon180, biais + force * infos["sensibilite"] * 1.1, sd, rng) + 273.15
            pr = _pluie(t, glat, lon180, 1 + pente_pluie * force * 2, prob, echelle, rng) / 86400.0
            for var, val, unite in (("tasmax", tx, "K"), ("pr", pr, "kg m-2 s-1")):
                nom = f"{modele}_{var}_{exp}_{a}_{b}.nc"
                _ecrire(val, t, glat, glon, var, unite, SORTIE / "cmip6" / nom)
                lignes.append(dict(modele=modele, experience=exp, variable=var, debut=a, fin=b, n_jours=len(t),
                                   unite=unite, calendrier="noleap" if noleap else "standard",
                                   version="synthetique", empreinte="", statut="ok", raison=""))
    pd.DataFrame(lignes).to_csv(SORTIE / "cmip6" / "manifeste_extraction.csv", index=False)
    taille = sum(f.stat().st_size for f in SORTIE.rglob("*.nc")) / 1e6
    print(f"Données SYNTHÉTIQUES écrites dans {SORTIE} : {len(list(SORTIE.rglob('*.nc')))} fichiers, {taille:.0f} Mo.")


if __name__ == "__main__":
    main()

"""ERA5 par Google Earth Engine : une requête par année et par variable (68 au total).

Lancer un essai :   python scripts/telecharger_era5_gee.py --essai
Tout télécharger :  python scripts/telecharger_era5_gee.py
Relancer après une coupure : même commande, les années déjà présentes sont sautées.
"""
from __future__ import annotations

import argparse
import os
import time

import _commun  # noqa: F401
import numpy as np
import pandas as pd
import xarray as xr

from src.config import RACINE, charger_config, chemin_era5
from src.donnees.grilles import grille_cible

COLLECTION = "ECMWF/ERA5/DAILY"
BANDES = {"tasmax": "maximum_2m_air_temperature", "pr": "total_precipitation"}


def grille_requete() -> dict:
    """Grille demandée à Earth Engine. L'origine est le COIN du pixel, pas son centre."""
    g, cible = charger_config()["grille"], grille_cible()
    demi = g["pas"] / 2
    return {
        "dimensions": {"width": cible.sizes["lon"], "height": cible.sizes["lat"]},
        "affineTransform": {"scaleX": g["pas"], "shearX": 0, "translateX": g["lon_min"] - demi,
                            "shearY": 0, "scaleY": -g["pas"], "translateY": g["lat_max"] + demi},
        "crsCode": "EPSG:4326",
    }


def tableau_vers_annee(tableau: np.ndarray, variable: str, annee: int) -> xr.DataArray:
    """Tableau structuré d'Earth Engine (un champ par jour, nord en haut) -> DataArray du projet."""
    dates = pd.date_range(f"{annee}-01-01", f"{annee}-12-31", freq="D")
    if len(tableau.dtype.names) != len(dates):
        raise ValueError(f"{variable} {annee} : {len(tableau.dtype.names)} jours reçus, {len(dates)} attendus.")
    valeurs = np.stack([tableau[nom] for nom in tableau.dtype.names]).astype("float32")[:, ::-1, :]
    valeurs = valeurs - 273.15 if variable == "tasmax" else valeurs * 1000.0
    cible = grille_cible()
    return xr.DataArray(valeurs.astype("float32"), dims=("time", "lat", "lon"), name=variable,
                        coords={"time": dates, "lat": cible.lat.values, "lon": cible.lon.values},
                        attrs={"units": "degC" if variable == "tasmax" else "mm/d", "source": COLLECTION})


# tasmax ERA5 du 1er août 2010, en °C, lue dans une AUTRE copie d'ERA5 (Open-Meteo) : (lat, lon) -> valeur
REPERES = {
    (33.50, -7.50): 30.3, (33.75, -7.75): 25.9, (33.50, -8.00): 24.8, (33.25, -8.25): 26.5, (33.00, -8.50): 28.6,
    (34.00, -7.00): 28.0, (31.00, -8.00): 30.2, (33.50, -5.00): 31.0, (33.50, -7.25): 31.5, (33.25, -7.50): 32.3,
}


def plus_grand_ecart(da: xr.DataArray) -> float:
    """Plus grand écart avec les repères. Un décalage d'une seule case donne plusieurs degrés près de la côte."""
    jour = da.sel(time="2010-08-01").squeeze()
    return max(abs(float(jour.sel(lat=lat, lon=lon)) - attendu) for (lat, lon), attendu in REPERES.items())


def _calculer_pixels(ee, requete: dict) -> np.ndarray:
    """Appelle Earth Engine. Une année = 365 champs : l'en-tête dépasse la limite par défaut de `np.load`."""
    original = np.load
    np.load = lambda *args, **kwargs: original(*args, **{"max_header_size": 100_000, **kwargs})
    try:
        return ee.data.computePixels(requete)
    finally:
        np.load = original


def telecharger_annee(ee, variable: str, annee: int, essais: int = 5) -> str:
    chemin = chemin_era5(variable, annee)
    if chemin.exists():
        return "déjà présent"
    images = (ee.ImageCollection(COLLECTION).select(BANDES[variable])
              .filterDate(f"{annee}-01-01", f"{annee + 1}-01-01").sort("system:time_start"))
    requete = {"expression": images.toBands(), "fileFormat": "NUMPY_NDARRAY", "grid": grille_requete()}
    for essai in range(essais):
        try:
            tableau = _calculer_pixels(ee, requete)
            break
        except ee.EEException as erreur:
            passagere = any(m in str(erreur).lower() for m in ("too many", "429", "quota", "timed out", "unavailable", "internal"))
            if not passagere or essai == essais - 1:
                raise
            time.sleep(10 * 2 ** essai)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    temporaire = chemin.with_suffix(".tmp")
    tableau_vers_annee(tableau, variable, annee).to_netcdf(temporaire)
    os.replace(temporaire, chemin)          # jamais de fichier à moitié écrit
    return "téléchargé"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--essai", action="store_true", help="une seule année, puis une comparaison sur 10 lieux")
    args = p.parse_args()

    import ee
    from dotenv import load_dotenv

    load_dotenv(RACINE / ".env")
    projet = os.environ.get("EARTHENGINE_PROJET", "")
    if not projet:
        raise SystemExit("Remplis EARTHENGINE_PROJET dans le fichier .env (voir SETUP.md).")
    ee.Initialize(project=projet)

    if args.essai:
        print("tasmax 2010 :", telecharger_annee(ee, "tasmax", 2010))
        with xr.open_dataset(chemin_era5("tasmax", 2010)) as ds:
            ecart = plus_grand_ecart(ds.tasmax)
        print(f"1er août 2010, {len(REPERES)} lieux comparés à une autre copie d'ERA5 : plus grand écart {ecart:.2f} °C")
        print("OK" if ecart < 0.3 else "ÉCART : arrête-toi, la grille ou les unités sont fausses.")
        return

    debut, fin = charger_config()["periodes"]["passe"]
    for variable in BANDES:
        for annee in range(debut, fin + 1):
            print(f"{variable} {annee} : {telecharger_annee(ee, variable, annee)}", flush=True)


if __name__ == "__main__":
    main()

"""PLAN DE SECOURS : ERA5 par le site Copernicus (CDS), si Earth Engine n'est pas disponible.

Repris des cellules 2 et 9 du premier notebook, corrigées :
- tasmax : maximum du jour (le notebook prenait la moyenne du jour) ;
- pr     : somme horaire, décalée d'une heure car ERA5 date la pluie à la FIN de l'heure.

La file d'attente du CDS peut être longue. Lance le script le soir.
Lancer :  python scripts/telecharger_era5_cds.py --variable tasmax
          python scripts/telecharger_era5_cds.py --variable pr
"""
from __future__ import annotations

import argparse
import calendar
import os
import time

import _commun  # noqa: F401
import pandas as pd
import xarray as xr

from src.config import RACINE, charger_config, chemin_era5
from src.donnees.grilles import normaliser_grille
from src.donnees.unites import vers_unite_projet

URL = "https://cds.climate.copernicus.eu/api"


def requete(variable: str, annee: int) -> tuple[str, dict]:
    g = charger_config()["grille"]
    base = {
        "year": str(annee),
        "month": [f"{m:02d}" for m in range(1, 13)],
        "day": [f"{j:02d}" for j in range(1, 32)],
        "area": [g["lat_max"], g["lon_min"], g["lat_min"], g["lon_max"]],      # nord, ouest, sud, est
    }
    if variable == "tasmax":
        return "derived-era5-single-levels-daily-statistics", {
            **base, "product_type": "reanalysis", "variable": ["2m_temperature"],
            "daily_statistic": "daily_maximum", "time_zone": "utc+00:00", "frequency": "1_hourly"}
    return "reanalysis-era5-single-levels", {
        **base, "product_type": ["reanalysis"], "variable": ["total_precipitation"],
        "time": [f"{h:02d}:00" for h in range(24)], "data_format": "netcdf", "download_format": "unarchived"}


def vers_journalier(da: xr.DataArray, variable: str, annee: int) -> xr.DataArray:
    """Fichier du CDS -> une valeur par jour, unités du projet.

    Limite connue : pour la pluie, la dernière heure du 31 décembre est dans le fichier de
    l'année suivante. Elle manque ici (1 heure sur 8 760).
    """
    da = normaliser_grille(da).reset_coords(drop=True)
    unite = da.attrs.get("units", "K" if variable == "tasmax" else "m")
    if variable == "pr":
        da = da.assign_coords(time=da.indexes["time"] - pd.Timedelta(hours=1))
        da = da.sel(time=str(annee)).resample(time="1D").sum(skipna=False)
    da = da.assign_coords(time=da.indexes["time"].floor("D"))
    attendu = 366 if calendar.isleap(annee) else 365
    if da.sizes["time"] != attendu:
        raise ValueError(f"{variable} {annee} : {da.sizes['time']} jours, {attendu} attendus.")
    return vers_unite_projet(da.assign_attrs(units=unite), variable)


def telecharger_annee(client, variable: str, annee: int, essais: int = 20) -> str:
    chemin = chemin_era5(variable, annee)
    if chemin.exists():
        return "déjà présent"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    brut = chemin.with_suffix(".cds.nc")
    if not brut.exists():
        jeu, demande = requete(variable, annee)
        for _ in range(essais):
            try:
                partiel = brut.with_suffix(".part")
                client.retrieve(jeu, demande).download(str(partiel))
                os.replace(partiel, brut)
                break
            except Exception as erreur:
                if "queued requests" not in str(erreur):
                    raise
                time.sleep(120)              # file pleine : on attend
        else:
            return "ÉCHEC : file d'attente toujours pleine, relance plus tard"
    with xr.open_dataset(brut) as ds:
        da = vers_journalier(ds["t2m" if variable == "tasmax" else "tp"].load(), variable, annee)
    temporaire = chemin.with_suffix(".tmp")
    da.to_netcdf(temporaire)
    os.replace(temporaire, chemin)
    brut.unlink()
    return "téléchargé"


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--variable", choices=["tasmax", "pr"], required=True)
    p.add_argument("--annee", type=int, help="une seule année, pour essayer")
    args = p.parse_args()

    import cdsapi
    from dotenv import load_dotenv

    load_dotenv(RACINE / ".env")
    cle = os.environ.get("CDS_KEY", "")
    if not cle:
        raise SystemExit("Remplis CDS_KEY dans le fichier .env (voir DATASETS.md, plan de secours).")
    client = cdsapi.Client(url=URL, key=cle, quiet=True)
    debut, fin = charger_config()["periodes"]["passe"]
    for annee in ([args.annee] if args.annee else range(fin, debut - 1, -1)):
        print(f"{args.variable} {annee} : {telecharger_annee(client, args.variable, annee)}", flush=True)


if __name__ == "__main__":
    main()

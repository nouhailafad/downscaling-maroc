"""Correction mensuelle avec scikit-downscale. Lancé DANS l'environnement Python 3.9, jamais ailleurs.

Usage : python bcsd.py entree.nc sortie.nc

entree.nc contient des travaux numérotés 0, 1, 2... Chacun a, en dimensions (mois, case) :
  x_fit_i  modèle, années d'apprentissage      y_fit_i  ERA5, mêmes mois
  x_pred_i modèle, mois à corriger             et les dates mois_fit_i, mois_pred_i (année * 12 + mois - 1)
sortie.nc contient anomalie_i : écart (tasmax) ou rapport (pr) à la moyenne mensuelle d'ERA5.
"""
import sys
import warnings

import netCDF4
import numpy as np
import pandas as pd
from skdownscale.pointwise_models import BcsdPrecipitation, BcsdTemperature


def dates(codes):
    return pd.DatetimeIndex([pd.Timestamp(int(c) // 12, int(c) % 12 + 1, 1) for c in codes])


def corriger(x_fit, y_fit, x_pred, mois_fit, mois_pred, classe):
    sortie = np.empty_like(x_pred)
    apprendre, predire = dates(mois_fit), dates(mois_pred)
    for case in range(x_fit.shape[1]):
        modele = classe(return_anoms=True)
        modele.fit(pd.DataFrame({"v": x_fit[:, case]}, index=apprendre), pd.DataFrame({"v": y_fit[:, case]}, index=apprendre))
        sortie[:, case] = np.asarray(modele.predict(pd.DataFrame({"v": x_pred[:, case]}, index=predire))).ravel()
    return sortie


def main(entree, chemin_sortie):
    warnings.simplefilter("ignore")
    with netCDF4.Dataset(entree) as e, netCDF4.Dataset(chemin_sortie, "w") as s:
        e.set_auto_mask(False)
        classe = {"tasmax": BcsdTemperature, "pr": BcsdPrecipitation}[e.variable]
        s.createDimension("case", e.dimensions["case"].size)
        for i in range(int(e.travaux)):
            lire = lambda nom: np.asarray(e[f"{nom}_{i}"][:], dtype="float64")  # noqa: B023, E731
            y = corriger(lire("x_fit"), lire("y_fit"), lire("x_pred"), lire("mois_fit"), lire("mois_pred"), classe)
            s.createDimension(f"n_{i}", len(y))
            s.createVariable(f"anomalie_{i}", "f4", (f"n_{i}", "case"))[:] = y
    print("BCSD OK")


if __name__ == "__main__":
    main(*sys.argv[1:3])

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from src.donnees.grilles import grille_cible, interpoler, moyenne_zone, normaliser_grille, vers_noleap
from src.donnees.unites import vers_unite_projet


def _petit(valeur, unite):
    return xr.DataArray(np.full((1, 1, 1), valeur), dims=("time", "lat", "lon"), attrs={"units": unite})


def test_300_kelvins_donnent_26_85_degres():
    assert float(vers_unite_projet(_petit(300.0, "K"), "tasmax").squeeze()) == pytest.approx(26.85, abs=1e-3)


def test_flux_de_pluie_en_mm_par_jour():
    assert float(vers_unite_projet(_petit(1e-5, "kg m-2 s-1"), "pr").squeeze()) == pytest.approx(0.864, abs=1e-4)


def test_unite_inconnue_refusee():
    with pytest.raises(ValueError, match="Unité inconnue"):
        vers_unite_projet(_petit(20.0, "F"), "tasmax")


def test_longitude_353_devient_moins_7_et_ordre_croissant():
    da = xr.DataArray(np.zeros((2, 3)), dims=("latitude", "longitude"),
                      coords={"latitude": [35.0, 30.0], "longitude": [1.0, 353.0, 350.0]})
    r = normaliser_grille(da)
    assert list(r.lon.values) == [-10.0, -7.0, 1.0]
    assert list(r.lat.values) == [30.0, 35.0]


@pytest.mark.parametrize("calendrier", ["standard", "noleap"])
def test_365_jours_par_an_apres_conversion(calendrier):
    t = xr.date_range("2003-01-01", "2004-12-31", freq="D", calendar=calendrier, use_cftime=True)
    r = vers_noleap(xr.DataArray(np.arange(len(t), dtype="float32"), dims="time", coords={"time": t}))
    assert r.sizes["time"] == 730
    assert not r.isnull().any()


def test_grille_cible_61_par_65():
    g = grille_cible()
    assert (g.sizes["lat"], g.sizes["lon"]) == (61, 65)


def test_champ_constant_reste_constant_et_bord_refuse():
    gros = xr.DataArray(np.full((8, 10), 7.0), dims=("lat", "lon"),
                        coords={"lat": np.linspace(18, 39, 8), "lon": np.linspace(-20, 2, 10)})
    r = interpoler(gros, grille_cible())
    assert float(r.min()) == float(r.max()) == 7.0
    with pytest.raises(ValueError, match="marge"):
        interpoler(gros.isel(lon=slice(3, None)), grille_cible())


def test_moyenne_ponderee_et_zone_vide():
    da = xr.DataArray([[0.0], [10.0]], dims=("lat", "lon"), coords={"lat": [0.0, 60.0], "lon": [0.0]})
    assert float(moyenne_zone(da, [-1, 61, -1, 1])) == pytest.approx(10 * 0.5 / 1.5)
    with pytest.raises(ValueError, match="aucun point"):
        moyenne_zone(da, [70, 80, 0, 1])


def test_era5_earth_engine_nord_en_haut_et_unites():
    from telecharger_era5_gee import grille_requete, tableau_vers_annee
    g = grille_requete()
    assert (g["affineTransform"]["translateX"], g["affineTransform"]["translateY"]) == (-17.125, 36.125)
    noms = [f"j{i}" for i in range(365)]
    brut = np.zeros((61, 65), dtype=[(n, "f4") for n in noms])
    for n in noms:
        brut[n] = 290.0
        brut[n][0, :] = 280.0          # première ligne = nord
    da = tableau_vers_annee(brut, "tasmax", 2010)
    assert float(da.sel(lat=36.0).mean()) == pytest.approx(6.85, abs=1e-3)
    assert float(da.sel(lat=21.0).mean()) == pytest.approx(16.85, abs=1e-3)


def test_era5_cds_pluie_datee_en_fin_d_heure():
    from telecharger_era5_cds import vers_journalier
    t = pd.date_range("2010-01-01", "2010-12-31 23:00", freq="h")
    v = np.zeros((len(t), 1, 1), dtype="float32")
    v[24] = 0.005                      # 2 janvier 00:00 = pluie tombée le 1er janvier entre 23 h et minuit
    da = xr.DataArray(v, dims=("valid_time", "latitude", "longitude"), attrs={"units": "m"},
                      coords={"valid_time": t, "latitude": [31.0], "longitude": [-8.0]})
    j = vers_journalier(da, "pr", 2010)
    assert j.sizes["time"] == 365
    assert float(j.isel(time=0).squeeze()) == pytest.approx(5.0, abs=1e-4)
    assert float(j.isel(time=1).squeeze()) == 0.0

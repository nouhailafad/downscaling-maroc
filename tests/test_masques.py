"""Terre, mer, zones et climatologie."""
from itertools import combinations

import numpy as np
import pytest
import xarray as xr

from src.config import charger_config
from src.donnees.climatologie import moyenne_annuelle, sur_grille_fine
from src.donnees.masques import masque_terre, masque_zone, moyenne_masque, points_utiles, terres


@pytest.mark.parametrize("lieu, lat, lon, terre", [
    ("Marrakech", 31.63, -7.99, True), ("Ouarzazate", 30.92, -6.90, True), ("Laâyoune", 27.15, -13.20, True),
    ("au large de Casablanca", 34.0, -9.0, False), ("Méditerranée", 35.75, -3.5, False), ("sud d'Agadir, en mer", 29.75, -11.0, False),
])
def test_terre_ou_mer(lieu, lat, lon, terre):
    assert bool(masque_terre().sel(lat=lat, lon=lon, method="nearest")) is terre, lieu


def test_trait_de_cote_sans_frontiere():
    """Un seul bloc de terre de Tanger au Sahara : le fichier ne contient aucune frontière."""
    import shapely
    blocs = [p for p in terres().geoms if p.contains(shapely.Point(-7.99, 31.63))]
    assert len(blocs) == 1
    for lat, lon in ((35.5, -5.5), (27.0, -12.5), (22.5, -10.0), (33.0, 1.0)):
        assert blocs[0].contains(shapely.Point(lon, lat))


def test_zones_non_vides_et_sans_recouvrement():
    masques = {n: masque_zone(n) for n in charger_config()["zones"]}
    assert all(int(m.sum()) >= 25 for m in masques.values())
    for a, b in combinations(masques, 2):
        assert not bool((masques[a] & masques[b]).any()), f"{a} et {b}"
    assert int(points_utiles().sum()) == sum(int(m.sum()) for m in masques.values())


def test_zones_loin_des_pays_voisins():
    """Repères : Mauritanie à l'est de 12° O au sud de 26° N, Algérie à l'est de 1,75° O près d'Oujda, îles Canaries."""
    utile = points_utiles()
    assert not bool(utile.sel(lat=slice(21, 26), lon=slice(-11.9, -1)).any())
    assert not bool(utile.sel(lat=slice(32.6, 36), lon=slice(-1.75, -1)).any())
    assert not bool(utile.sel(lat=slice(27.6, 29.5), lon=slice(-17, -13.3)).any())


def test_zone_inconnue():
    with pytest.raises(ValueError, match="souss_massa"):
        masque_zone("paris")


def test_moyenne_masque_ponderee():
    da = xr.DataArray([[10.0, 99.0], [20.0, 99.0]], dims=("lat", "lon"), coords={"lat": [0.0, 60.0], "lon": [0.0, 1.0]})
    masque = xr.DataArray([[True, False], [True, False]], dims=("lat", "lon"), coords=da.coords)
    assert float(moyenne_masque(da, masque)) == pytest.approx((10 * 1 + 20 * 0.5) / 1.5)      # cos 60° = 0,5
    with pytest.raises(ValueError, match="aucun point"):
        moyenne_masque(da, masque & False)


def test_moyenne_annuelle():
    mois = xr.DataArray(np.ones(12), dims="month", coords={"month": range(1, 13)})
    assert float(moyenne_annuelle(mois.rename("pr"))) == 365                                 # 1 mm par jour
    assert float(moyenne_annuelle((mois * 20).rename("tasmax"))) == pytest.approx(20)


def test_interpoler_la_moyenne_revient_au_meme():
    rng = np.random.default_rng(0)
    da = xr.DataArray(rng.random((50, 4, 4)), dims=("time", "lat", "lon"), coords={"lat": [30.0, 31, 32, 33], "lon": [-9.0, -8, -7, -6]})
    fine = xr.Dataset(coords={"lat": [30.4, 31.7], "lon": [-8.3, -6.6]})
    np.testing.assert_allclose(sur_grille_fine(da.mean("time"), fine), sur_grille_fine(da, fine).mean("time"), rtol=1e-5)

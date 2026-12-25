"""Exécution : passé et futurs corrigés, cache fiable, points."""
import os

import numpy as np
import pytest
import xarray as xr
from test_preparation import projet  # noqa: F401 : petit projet fabriqué
from test_qualite import modele

from src.donnees import manifeste as mf
from src.donnees.masques import points_utiles, vers_carte, vers_points
from src.donnees.preparation import chemin_prepare
from src.science import execution as ex
from src.science.metriques import changement


@pytest.fixture
def pret(projet, monkeypatch):  # noqa: F811
    """Le petit projet, préparé, avec 6 points de terre."""
    masque = modele().isel(time=0, drop=True) * 0 == 1
    masque[8:10, 7:10] = True
    monkeypatch.setattr(ex, "points_utiles", lambda: masque)
    monkeypatch.setattr(ex, "dossier_donnees", lambda: projet.parent)
    mf.construire_manifeste()
    return projet.parent


def test_passe_et_futurs_corriges(pret):
    r = ex.executer("A", "tasmax", "QDM")
    assert r.passe.dims == ("time", "point") and r.passe.sizes == {"time": 730, "point": 6}
    assert list(r.futurs) == [("ssp585", "2081-2082")] and not r.cache
    brut = ex.executer("A", "tasmax", "interpolation", cache=False)
    futur = ("ssp585", "2081-2082")
    assert changement(r.futurs[futur], r.passe, "tasmax") == pytest.approx(changement(brut.futurs[futur], brut.passe, "tasmax"), abs=0.05)


def test_cache_identique_puis_refait_si_quelque_chose_change(pret):
    a = ex.executer("A", "pr", "QDM")
    b = ex.executer("A", "pr", "QDM")
    assert b.cache and b.stats == a.stats and b.passe.attrs["units"] == a.passe.attrs["units"]
    np.testing.assert_array_equal(a.passe.values, b.passe.values)
    np.testing.assert_array_equal(a.passe.lat.values, b.passe.lat.values)
    assert a.passe.indexes["time"].equals(b.passe.indexes["time"])
    assert not ex.executer("A", "pr", "EQM").cache
    assert not ex.executer("A", "pr", "QDM", {"n_quantiles": 30}).cache
    os.utime(chemin_prepare("A", "pr", "ssp585", 2081, 2082), (1, 1))                  # donnée modifiée
    assert not ex.executer("A", "pr", "QDM").cache


def test_cache_abime_recalcule(pret):
    ex.executer("A", "pr", "QDM")
    fichier, = (pret / "corrige").glob("*.nc")
    fichier.write_bytes(b"coupe")
    assert not ex.executer("A", "pr", "QDM").cache
    assert ex.executer("A", "pr", "QDM").cache


def test_methode_ou_etendue_inconnue(pret):
    with pytest.raises(ValueError, match="Méthode inconnue"):
        ex.executer("A", "pr", "BCSDD")
    with pytest.raises(ValueError, match="Étendue inconnue"):
        ex.executer("A", "pr", "QDM", etendue="mer")


def test_points_puis_carte():
    masque = points_utiles()
    champ = xr.DataArray(np.arange(masque.size, dtype="float32").reshape(1, *masque.shape), dims=("time", "lat", "lon"),
                         coords={"time": [0], "lat": masque.lat, "lon": masque.lon})
    points = vers_points(champ, masque)
    assert points.sizes["point"] == int(masque.sum())
    carte = vers_carte(points, masque)
    np.testing.assert_array_equal(carte.values[0][masque.values], champ.values[0][masque.values])
    assert np.isnan(carte.values[0][~masque.values]).all()


def test_points_interpoles_et_refus_hors_couverture():
    masque = points_utiles()
    grossier = modele().isel(time=slice(0, 3))
    plan = grossier.copy(data=np.broadcast_to((grossier.lat + 2 * grossier.lon).values, grossier.shape).astype("float32"))
    p = vers_points(plan, masque)
    np.testing.assert_allclose(p.values[0], (p.lat + 2 * p.lon).values, atol=1e-4)             # un plan est interpolé exactement
    with pytest.raises(ValueError, match="ne couvre pas"):
        vers_points(plan.sel(lat=slice(30, 40)), masque)

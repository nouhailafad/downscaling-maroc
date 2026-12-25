"""Indicateurs : cas comptés à la main, puis comparaison avec la bibliothèque xclim."""
import numpy as np
import pytest
import xarray as xr

from src.science import indices as ix


def _points(da):
    return da.stack(point=("lat", "lon")).reset_index("point").transpose("time", "point")


@pytest.fixture
def deux_ans(fabrique):
    def creer(valeurs, unite, nom):
        v = np.repeat(np.asarray(valeurs, float)[:, None, None], 9, 1).reshape(730, 3, 3)
        return _points(fabrique.cube(v, fabrique.dates(2001, 2002), unite, nom))
    return creer


def test_series_de_chaleur(deux_ans):
    v = np.full(730, 20.0)
    v[100:105] = 40.0                                    # 5 jours de suite : comptent 5
    v[200:202] = 40.0                                    # 2 jours : comptent 0
    v[363:367] = 40.0                                    # du 30 décembre au 2 janvier : la série n'est pas coupée
    i = ix.indices_annuels(deux_ans(v, "degC", "tasmax"), "tasmax", np.full(9, 30.0, "float32"))
    assert list(i.VCJ.values[:, 0]) == [7, 2]
    assert list(i.TX35.values[:, 0]) == [9, 2] and i.TXx.values[0, 0] == 40
    assert i.TXmoy.values[1, 0] == pytest.approx((363 * 20 + 2 * 40) / 365)
    with pytest.raises(ValueError, match="seuil"):
        ix.indices_annuels(deux_ans(v, "degC", "tasmax"), "tasmax")


def test_pluie_comptee_a_la_main(deux_ans):
    v = np.zeros(730)
    v[[10, 11, 100]] = [5.0, 0.9, 20.0]                  # 0,9 mm n'est pas un jour de pluie
    i = ix.indices_annuels(deux_ans(v, "mm/d", "pr"), "pr")
    assert i.PRtot.values[0, 0] == pytest.approx(25.9) and i.R1.values[0, 0] == 2 and i.RX1.values[0, 0] == 20
    assert i.CDD.values[0, 0] == 264                     # du 12 avril au 31 décembre
    assert i.CDD.values[1, 0] == 365                     # une année sans pluie
    assert list(i.annee) == [2001, 2002]


def test_seuil_de_canicule_sur_l_ete_seulement(fabrique):
    da = _points(fabrique.temperature(1981, 1990))
    ete = da.sel(time=da.time.dt.month.isin(range(5, 10)))
    np.testing.assert_allclose(ix.seuil_canicule(da), np.quantile(ete.values, 0.9, axis=0), atol=1e-4)


def test_accord_avec_xclim(fabrique):
    import xclim.compute as xi
    t, p = _points(fabrique.temperature(2001, 2004, decalage=8)), _points(fabrique.pluie(2001, 2004))
    a = ix.indices_annuels(t, "tasmax", np.full(9, 34.0, "float32"))
    b = ix.indices_annuels(p, "pr")
    p = p.assign_attrs(units="mm/d")
    attendu = {"TXx": xi.tx_max(t, freq="YS"), "TX35": xi.tx_days_above(t, thresh="35 degC", freq="YS"),
               "VCJ": xi.hot_spell_total_length(t, thresh="34 degC", window=3, freq="YS", op=">", resample_before_rl=True),
               "CDD": xi.maximum_consecutive_dry_days(p, thresh="1 mm/day", freq="YS"),
               "R1": xi.wetdays(p, thresh="1 mm/day", freq="YS"), "RX1": xi.max_1day_precipitation_amount(p, freq="YS")}
    for code, x in attendu.items():
        np.testing.assert_allclose((a if code in a else b)[code].values, x.transpose("time", "point").values, atol=1e-3, err_msg=code)


# --- changements

@pytest.fixture
def petite_carte():
    masque = xr.DataArray([[True, True]], dims=("lat", "lon"), coords={"lat": [31.0], "lon": [-8.0, -7.0]})

    def ds(**codes):
        return xr.Dataset({k: (("annee", "point"), np.array([v, v], "float32")) for k, v in codes.items()}, coords={"annee": [1, 2]})
    return masque, ds


def test_pourcentage_est_le_rapport_des_moyennes(petite_carte):
    masque, ds = petite_carte
    passe, futur = ds(PRtot=[2.0, 498.0], TXmoy=[20.0, 30.0]), ds(PRtot=[6.0, 249.0], TXmoy=[23.0, 34.0])
    c = ix.changement(passe, futur, "PRtot", "z", masque, masque)
    assert c.unite == "%" and c.valeur == pytest.approx(100 * (255 / 500 - 1))       # et non (+200 % - 50 %) / 2 = +75 %
    c = ix.changement(passe, futur, "TXmoy", "z", masque, masque)
    assert (c.unite, c.valeur) == ("°C", pytest.approx(3.5)) and not c.zone_seche


def test_zone_seche_en_mm(petite_carte):
    masque, ds = petite_carte
    c = ix.changement(ds(PRtot=[20.0, 40.0]), ds(PRtot=[10.0, 30.0]), "PRtot", "z", masque, masque)
    assert c.zone_seche and c.unite == "mm" and c.valeur == pytest.approx(-10)
    with pytest.raises(ValueError, match="inconnu"):
        ix.changement(ds(PRtot=[1.0, 1.0]), ds(PRtot=[1.0, 1.0]), "ABC", "z", masque, masque)


def test_carte_vide_dans_le_desert(petite_carte):
    masque, ds = petite_carte
    c = ix.carte_changement(ds(PRtot=[20.0, 200.0]), ds(PRtot=[40.0, 100.0]), "PRtot", masque)
    assert np.isnan(c.values[0, 0]) and c.values[0, 1] == -50


def test_cache_des_indices(tmp_path, fabrique, monkeypatch):
    t = _points(fabrique.temperature(2001, 2002))
    series = {"passe": ix.indices_annuels(t, "tasmax", np.full(9, 25.0, "float32")),
              "f": ix.indices_annuels(t.isel(time=slice(0, 365)), "tasmax", np.full(9, 25.0, "float32"))}
    ix._garder(tmp_path / "x.nc", series)
    relu = ix._relire(tmp_path / "x.nc", ["passe", "f"])
    for nom, ds in series.items():
        for code in ds.data_vars:
            np.testing.assert_array_equal(relu[nom][code].values, ds[code].values)
    assert ix._relire(tmp_path / "x.nc", ["autre"]) is None or not ix._relire(tmp_path / "x.nc", ["autre"])["autre"].data_vars
    (tmp_path / "x.nc").write_bytes(b"coupe")
    assert ix._relire(tmp_path / "x.nc", ["passe"]) is None

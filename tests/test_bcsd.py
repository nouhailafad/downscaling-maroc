"""BCSD : calculs mensuels, piège du changement perdu, environnement absent.

Les tests qui appellent vraiment scikit-downscale sont sautés si l'environnement Python 3.9 n'est pas installé.
"""
import numpy as np
import pandas as pd
import pytest
import xarray as xr

from src.science import bcsd as b
from src.science import validation as v

avec_env = pytest.mark.skipif(not b.disponible(), reason="environnement BCSD absent : python scripts/installer_bcsd.py")


def _mois(a, z):
    return np.arange(a * 12, (z + 1) * 12)


def _pluie_mensuelle(a, z, echelle, graine):
    return np.random.default_rng(graine).gamma(2.0, echelle, ((z - a + 1) * 12, 2)).astype("float32")


def test_moyennes_mensuelles(fabrique):
    t = fabrique.temperature(1981, 1983)
    moyennes, codes = b.en_mois(t)
    assert moyennes.shape == (36, 3, 3) and codes[0] == 1981 * 12 and codes[-1] == 1983 * 12 + 11
    fevrier = t.sel(time=(t.time.dt.year == 1982) & (t.time.dt.month == 2)).mean("time")
    np.testing.assert_allclose(moyennes[13], fevrier.values, rtol=1e-5)


@pytest.fixture
def points(fabrique):
    def creer(da):
        return da.stack(point=("lat", "lon")).reset_index("point").transpose("time", "point")
    return creer


def test_desagregation_respecte_la_moyenne_du_mois(fabrique, points):
    q = points(fabrique.temperature(1981, 1982))
    cible = b.en_mois(q)[0] + 2.5
    y, _ = b.desagreger(q, cible, "tasmax", None)
    np.testing.assert_allclose(b.en_mois(y)[0], cible, atol=1e-3)
    np.testing.assert_allclose(y - q, 2.5, atol=1e-3)                               # les jours gardent leur forme

    q = points(fabrique.pluie(1981, 1982))
    y, stats = b.desagreger(q, b.en_mois(q)[0] * 0.5, "pr", np.full(9, 500.0))
    assert float(y.mean() / q.mean()) == pytest.approx(0.5, abs=0.01)
    assert float(y.min()) == 0 and stats["valeurs"] == q.size
    y, stats = b.desagreger(q, np.full_like(b.en_mois(q)[0], 50.0), "pr", np.full(9, 30.0))
    assert float(y.max()) <= 30 and stats["valeurs_plafonnees"] > 0


def test_era5_moyenne_dans_les_cases_du_modele():
    fin = np.arange(30, 34.01, 0.25)
    t = xr.date_range("2001-01-01T12", "2001-12-31T12", freq="D", calendar="noleap", use_cftime=True)
    ref = xr.DataArray(np.broadcast_to(fin[None, :, None], (365, 17, 17)).astype("float32"), dims=("time", "lat", "lon"),
                       coords={"time": t, "lat": fin, "lon": fin - 40})
    modele = xr.DataArray(np.zeros((365, 5, 5), "float32"), dims=("time", "lat", "lon"),
                          coords={"time": t, "lat": np.arange(30.0, 35), "lon": np.arange(-10.0, -5)})
    masque = ref.isel(time=0, drop=True) * 0 == 1
    masque[6:11, 6:11] = True                                                       # points entre 31,5 et 32,5
    g = b.preparer_grossier(modele, ref, masque)
    assert g.era5.shape == (12, int(g.masque.sum())) and g.masque.sum() < 25
    lat = modele.lat.values[np.nonzero(g.masque)[0]]
    np.testing.assert_allclose(g.era5[0], lat, atol=0.13)                           # la moyenne d'une case vaut sa latitude
    interpole = g.vers_points(np.tile(lat, (1, 1)).astype("float32"), masque)
    np.testing.assert_allclose(interpole[0], ref.lat.values[np.nonzero(masque.values)[0]], atol=1e-3)


@avec_env
def test_pluie_divisee_par_deux_le_piege_et_la_solution():
    """Le futur prédit seul perd tout son changement. Prédit avec le passé, il le garde."""
    era5, passe, futur = _pluie_mensuelle(1981, 2014, 1.0, 0), _pluie_mensuelle(1981, 2014, 2.0, 1), _pluie_mensuelle(2081, 2100, 1.0, 2)
    commun = {"x_fit": passe, "y_fit": era5, "mois_fit": _mois(1981, 2014)}
    seul_passe, seul_futur, ensemble = b.lancer([
        {**commun, "x_pred": passe, "mois_pred": _mois(1981, 2014)},
        {**commun, "x_pred": futur, "mois_pred": _mois(2081, 2100)},
        {**commun, "x_pred": np.concatenate([passe, futur]), "mois_pred": np.concatenate([_mois(1981, 2014), _mois(2081, 2100)])}], "pr")
    assert seul_futur.mean() / seul_passe.mean() == pytest.approx(1.0, abs=0.1)     # le piège existe
    assert 0.4 <= ensemble[408:].mean() / ensemble[:408].mean() <= 0.65             # la solution


@avec_env
def test_temperature_mensuelle_garde_le_rechauffement():
    saison = np.tile(8 * np.sin(2 * np.pi * (np.arange(12) - 3) / 12), 34)[:, None]
    rng = np.random.default_rng(0)
    era5 = (22 + saison + rng.normal(0, 1, (408, 2))).astype("float32")
    passe = (25 + saison + rng.normal(0, 1, (408, 2))).astype("float32")
    futur = (30 + saison[:240] + rng.normal(0, 1, (240, 2))).astype("float32")
    commun = {"x_fit": passe, "y_fit": era5, "mois_fit": _mois(1981, 2014)}
    p, f = b.lancer([{**commun, "x_pred": passe, "mois_pred": _mois(1981, 2014)}, {**commun, "x_pred": futur, "mois_pred": _mois(2081, 2100)}], "tasmax")
    assert abs(p.mean()) < 0.1 and f.mean() - p.mean() == pytest.approx(5.0, abs=0.15)


def test_environnement_absent_le_reste_continue(monkeypatch, tmp_path):
    monkeypatch.setattr(b, "python_bcsd", lambda: tmp_path / "absent")
    with pytest.raises(b.BcsdIndisponible, match="installer_bcsd"):
        b.lancer([], "pr")
    monkeypatch.setattr(b, "python_bcsd", lambda: tmp_path)                         # existe, mais ce n'est pas un programme
    with pytest.raises(b.BcsdIndisponible, match="n'a pas pu tourner"):
        b.lancer([{"x_fit": np.ones((12, 1)), "y_fit": np.ones((12, 1)), "x_pred": np.ones((12, 1)), "mois_fit": _mois(2001, 2001),
                   "mois_pred": _mois(2001, 2001)}], "pr")

    def faux(modele, variable, methode, reglages=None, cache=True):
        if methode == "BCSD":
            raise b.BcsdIndisponible("Environnement BCSD absent.")
        d = {"x": {"biais": 1.0, "distribution": 1.0, "TXx": 1.0, "TX35": 1.0, "maximum": 50.0, "vides": 0.0}}
        return {"decoupages": d, "ecart_signal": 0.0, "maximum": 50.0}

    monkeypatch.setattr(v, "valider", faux)
    t = v.tableau_scores("tasmax", ["A"])
    assert list(t.methode) == ["interpolation", "EQM", "QDM"] and "BCSD absente" in t.attrs["alertes"][0]
    assert isinstance(t, pd.DataFrame)


@pytest.mark.parametrize("variable", ["tasmax", "pr"])
def test_aucune_fuite_des_annees_de_test(fabrique, monkeypatch, variable):
    """Comme pour EQM et QDM, sur les quatre découpages : changer ERA5 dans les années de test ne change rien au résultat."""
    creer = fabrique.temperature if variable == "tasmax" else fabrique.pluie
    ref, fin = creer(1981, 2014), creer(1981, 2014, graine=1)
    grossier = fin.interp(lat=[30.0, 31.0, 32.0], lon=[-9.0, -8.0, -7.0], kwargs={"fill_value": "extrapolate"}).clip(min=0).assign_attrs(fin.attrs)
    masque = xr.ones_like(ref.isel(time=0, drop=True), dtype=bool)
    monkeypatch.setattr(b, "lancer", lambda travaux, _: [w["x_pred"] - w["x_fit"].mean(0) + w["y_fit"].mean(0) for w in travaux])

    def corriger(era5, d):
        monkeypatch.setattr(b, "ouvrir_prepare", lambda source, *a: era5 if source == b.ERA5 else grossier)
        tache = {"apprentissage": d.apprentissage, "experience": "historical", "debut": 1981, "fin": 2014, "garder": d.test}
        return b.corriger_bcsd("X", variable, [tache], masque)[0][0].values

    for d in v.decoupages():
        test = ref.time.dt.year.isin(d.test)
        propre = corriger(ref, d)
        faux_test, faux_appris = (ref.where(~k, 40.0).transpose("time", "lat", "lon").astype("float32").assign_attrs(ref.attrs) for k in (test, ~test))
        np.testing.assert_array_equal(propre, corriger(faux_test, d))
        assert not np.array_equal(propre, corriger(faux_appris, d))                 # le test voit bien une différence quand il y en a une

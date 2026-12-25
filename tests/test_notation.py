"""Notation : valeurs calculées à la main, et pièges connus."""
import numpy as np
import pandas as pd
import pytest
import xarray as xr
from test_preparation import projet  # noqa: F401 : petit projet fabriqué
from test_qualite import modele

from src.config import charger_config
from src.donnees import manifeste as mf
from src.donnees import notation as n

LAT, LON = [30.0, 60.0], [0.0, 1.0]
TOUT = xr.DataArray([[True, True], [True, True]], dims=("lat", "lon"), coords={"lat": LAT, "lon": LON})


def _mois(valeur):
    return xr.DataArray(np.broadcast_to(np.asarray(valeur, float).reshape(-1, 1, 1), (12, 2, 2)), dims=("month", "lat", "lon"),
                        coords={"month": range(1, 13), "lat": LAT, "lon": LON})


def test_erreur_cycle_sans_annulation():
    ref = _mois(np.zeros(12))
    assert n.erreur_cycle(_mois([3] * 6 + [-3] * 6), ref, [TOUT]) == pytest.approx(3)       # +3 et -3 ne s'annulent pas
    nord, sud = TOUT & (TOUT.lat > 45), TOUT & (TOUT.lat < 45)
    modele_ = _mois(np.zeros(12)) + xr.DataArray([1.0, 5.0], dims="lat", coords={"lat": LAT})
    assert n.erreur_cycle(modele_, ref, [nord, sud]) == pytest.approx(3)                    # chaque zone compte autant


def test_correlation_ne_voit_pas_le_biais():
    ref = xr.DataArray([[1.0, 2.0], [3.0, 5.0]], dims=("lat", "lon"))
    assert n.correlation_carte(ref + 10, ref, TOUT) == pytest.approx(1)
    assert n.correlation_carte(-ref, ref, TOUT) == pytest.approx(-1)
    assert n.correlation_carte(ref * 0, ref, TOUT) == 0.0


def test_tendance_connue():
    annees = np.arange(1981, 2015)
    da = xr.DataArray(np.broadcast_to((0.03 * annees).reshape(-1, 1, 1), (34, 2, 2)), dims=("year", "lat", "lon"),
                      coords={"year": annees, "lat": LAT, "lon": LON})
    assert n.tendance(da, TOUT) == pytest.approx(0.3)                                       # 0,03 °C par an = 0,3 par décennie


def _mesures(**colonnes):
    base = {"modele": ["parfait", "moyen", "faible"], "erreur_cycle_tasmax": [0.0, 1.0, 2.0], "erreur_cycle_pr": [0.0, 0.2, 0.4],
            "correlation_tasmax": [1.0, 0.9, 0.8], "correlation_pr": [1.0, 0.9, 0.8], "erreur_tendance_tasmax": [0.0, 0.1, 0.2]}
    return pd.DataFrame({**base, **colonnes})


def test_modele_egal_a_era5_premier():
    t = n.noter(_mesures())
    assert list(t.score_global.round(6)) == [1.0, 0.5, 0.0]
    assert list(t.rang_tasmax) == [1, 2, 3] == list(t.rang_pr)
    assert sum(charger_config()["notation"].values()) == pytest.approx(1)


def test_critere_identique_pour_tous():
    t = n.noter(_mesures(erreur_cycle_pr=[0.3] * 3, correlation_pr=[0.8] * 3))
    assert np.isfinite(t.score_global).all() and list(t.rang_pr) == [1, 1, 1]
    assert np.isfinite(n.noter(_mesures().head(1)).score_global).all()                     # un seul modèle


def test_un_modele_refuse_ne_fausse_pas_l_echelle():
    """Le cas MIROC6 : une erreur énorme rapprocherait artificiellement les autres."""
    m = _mesures(erreur_cycle_tasmax=[1.0, 2.0, 50.0])
    assert n.noter(m).note_cycle_tasmax[1] > 0.97
    t = n.noter(m, {"faible"})
    assert list(t.note_cycle_tasmax) == [1.0, 0.0, 0.0]


def test_du_fichier_au_tableau(projet, monkeypatch):  # noqa: F811
    """A est identique à ERA5, B est trop froid et trop sec, C n'a pas de données."""
    monkeypatch.setitem(charger_config(), "modeles_candidats", {x: {"institut": x, "sensibilite": 3.0} for x in "ABC"})
    (modele() - 5).assign_attrs(units="degC").to_netcdf(projet / "cmip6" / "B_tasmax_historical_2001_2002.nc")
    (modele("pr") * 0.5).assign_attrs(units="mm/d").to_netcdf(projet / "cmip6" / "B_pr_historical_2001_2002.nc")
    # ERA5 fabriqué : la même chose que A, année par année
    for v in ("tasmax", "pr"):
        for y in (2001, 2002):
            modele(v).sel(time=str(y)).to_netcdf(projet / "era5" / f"era5_{v}_{y}.nc")
    fine = modele().isel(time=0, drop=True)
    monkeypatch.setattr(n, "masque_zone", lambda z: (fine * 0 == 0) if z == "souss_massa" else (fine * 0 == 1))
    monkeypatch.setattr(n, "points_utiles", lambda: fine * 0 == 0)
    mf.construire_manifeste()
    monkeypatch.setattr(n, "dossier_donnees", lambda: projet.parent)
    t = n.noter_modeles()
    assert list(t.modele) == ["A", "B", "C"] and list(t.statut) == ["ok", "ok", "absent"]
    a, b, c = t.to_dict("records")
    assert a["score_global"] == 1 and a["erreur_cycle_tasmax"] == 0 and a["biais_pr_pct"] == 0
    assert b["biais_tasmax"] == pytest.approx(-5, abs=1e-3) and b["biais_pr_pct"] == pytest.approx(-50, abs=1e-3)
    assert b["correlation_tasmax"] == pytest.approx(1)
    assert pd.isna(c["score_global"]) and pd.isna(c["rang_pr"])
    assert list(n.lire_notation().modele) == ["A", "B", "C"]

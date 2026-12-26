"""Validation : aucune fuite, mesures connues, barrières, tableau."""
from itertools import combinations

import numpy as np
import pytest
import xarray as xr

from src.config import charger_config
from src.science import metriques as m
from src.science import validation as v

RECENT, *BLOCS = v.decoupages()


def test_decoupages_sans_chevauchement():
    for d in v.decoupages():
        assert not set(d.apprentissage) & set(d.test)
    assert len(BLOCS) == 3
    for a, b in combinations(BLOCS, 2):
        assert not set(a.test) & set(b.test)
    assert sorted(y for b in BLOCS for y in b.test) == list(range(1981, 2015))              # chaque année est testée une fois
    with pytest.raises(ValueError, match="années communes"):
        v.Decoupage("faux", (1981, 1982), (1982, 1983))


@pytest.mark.parametrize("decoupage", [RECENT, *BLOCS], ids=lambda d: d.nom)
@pytest.mark.parametrize("variable, methode", [("tasmax", "QDM"), ("tasmax", "EQM"), ("pr", "QDM"), ("pr", "EQM")])
def test_aucune_fuite_des_annees_de_test(fabrique, variable, methode, decoupage):
    """Le test le plus important. On remplace toutes les années de test : ce qui est appris ne bouge pas."""
    creer = fabrique.temperature if variable == "tasmax" else fabrique.pluie
    ref, passe = creer(1981, 2014), creer(1981, 2014, graine=1)
    avant = v.apprendre_decoupage(ref, passe, methode, variable, decoupage)
    test = ref.time.dt.year.isin(decoupage.test)
    faux_ref, faux_passe = ((x.where(~test, 999.0)).transpose("time", "lat", "lon").assign_attrs(x.attrs) for x in (ref, passe))
    apres = v.apprendre_decoupage(faux_ref, faux_passe, methode, variable, decoupage)
    np.testing.assert_array_equal(avant.q_ref, apres.q_ref)
    np.testing.assert_array_equal(avant.q_mod, apres.q_mod)
    if variable == "pr":
        np.testing.assert_array_equal(avant.plafond, apres.plafond)
    appris = v.apprendre_decoupage(ref.where(test, 0.0).assign_attrs(ref.attrs), passe, methode, variable, decoupage)
    assert not np.array_equal(avant.q_ref, appris.q_ref)                                    # le test voit bien une différence quand il y en a une


def test_plus_longue_serie():
    jours = np.array([[1, 1, 0, 1, 1, 1, 0], [0] * 7, [1] * 7], bool).T
    assert list(m.plus_longue_serie(jours)) == [3, 0, 7]


def test_extremes_connus(fabrique):
    t = fabrique.dates(2001, 2002)
    chaud = np.full((730, 3, 3), 20.0)
    chaud[100:110] = 36.0                                                                    # 10 jours la première année
    chaud[500] = 40.0
    e = m.extremes(fabrique.cube(chaud, t, "degC", "tasmax"), "tasmax")
    assert e["TXx"][0] == 38.0 and e["TX35"][0] == 5.5
    pluie = np.zeros((730, 3, 3))
    pluie[99] = 30.0
    pluie[365:730:10] = 5.0
    e = m.extremes(fabrique.cube(pluie, t, "mm/d", "pr"), "pr")
    assert e["RX1"][0] == 17.5 and e["CDD"][0] == (265 + 9) / 2
    with pytest.raises(ValueError, match="années complètes"):
        m.par_annee(fabrique.cube(pluie, t, "mm/d", "pr").isel(time=slice(0, 400)))


def test_jours_humides_sans_compensation(fabrique):
    t = fabrique.dates(2001, 2001)
    ref = np.zeros((365, 3, 3))
    autre = ref.copy()
    ref[:73, 0] = 5.0                                                                        # 20 % de jours humides sur une ligne
    autre[:73, 1] = 5.0                                                                      # la même chose, au mauvais endroit
    e = m.ecart_jours_humides(fabrique.cube(autre, t, "mm/d", "pr"), fabrique.cube(ref, t, "mm/d", "pr"))
    assert e == pytest.approx(40 / 3, abs=0.1)


def test_la_correction_bat_l_interpolation(fabrique):
    ref, passe = fabrique.temperature(1981, 2014), fabrique.temperature(1981, 2014, decalage=3.0, graine=1)
    brut, corrige = ({"decoupages": {d.nom: v.mesurer_decoupage(ref, passe, x, "tasmax", d) for d in v.decoupages()}} for x in ("interpolation", "QDM"))
    c = v._competences(corrige, brut, "tasmax")
    assert c["global"] > 0.8 and v._competences(brut, brut, "tasmax")["global"] == 0


def _ligne(**x):
    return {"global": 0.5, "ecart_signal": 0.1, "ecart_jours_humides": 1.0, "maximum": 45.0, "vides": 0, **x}


@pytest.mark.parametrize("variable, changement, mot", [
    ("tasmax", {}, None), ("tasmax", {"global": 0.1}, "compétence"), ("tasmax", {"ecart_signal": 0.64}, "signal déformé de 0,64 °C"),
    ("tasmax", {"maximum": 71}, "impossible"), ("tasmax", {"vides": 2}, "vides"),
    ("pr", {}, None), ("pr", {"ecart_jours_humides": 7}, "jours humides"), ("pr", {"ecart_signal": 12}, "signal"), ("pr", {"maximum": 900}, "900 mm"),
])
def test_barrieres(variable, changement, mot):
    echecs = v.barrieres(_ligne(**changement), variable)
    assert (echecs == []) if mot is None else (len(echecs) == 1 and mot in echecs[0])


def test_tableau_moyenne_les_modeles(monkeypatch):
    def faux(modele, variable, methode, reglages=None, cache=True):
        e = {"interpolation": 2.0, "EQM": 1.0, "QDM": 0.5 if modele == "A" else 1.0}[methode]
        d = {n: {"biais": e, "distribution": e, "TXx": e, "TX35": e, "maximum": 50.0, "vides": 0.0} for n in "ab"}
        return {"decoupages": d, "ecart_signal": {"interpolation": 0.0, "EQM": 0.8, "QDM": 0.0}[methode], "maximum": 50.0}

    monkeypatch.setattr(v, "valider", faux)
    t = v.tableau_scores("tasmax", ["A", "B"], ["interpolation", "EQM", "QDM"]).set_index("methode")
    assert t.loc["QDM", "global"] == pytest.approx((0.75 + 0.5) / 2) and t.loc["EQM", "global"] == pytest.approx(0.5)
    assert t.loc["QDM", "barrieres"] == "OK" and "signal" in t.loc["EQM", "barrieres"] and t.loc["interpolation", "barrieres"] == "référence"
    assert len(v.tableau_scores("tasmax", ["A", "B"], ["interpolation", "EQM", "QDM"]).attrs["detail"]) == 6


def test_erreur_nulle_partout():
    zero = {"decoupages": {"a": dict.fromkeys(("biais", "distribution", "TXx", "TX35"), 0.0)}}
    assert v._competences(zero, zero, "tasmax")["global"] == 0


def test_poids_et_distribution(fabrique):
    assert sum(charger_config()["validation"]["poids"].values()) == pytest.approx(1)
    ref = fabrique.temperature(1981, 1983)
    assert m.erreur_distribution((ref + 2).assign_attrs(ref.attrs), ref) == pytest.approx(2, abs=1e-4)
    points = xr.Dataset({"a": ref, "b": ref + 1}).stack(point=("lat", "lon"))
    assert m.erreur_distribution(points.b, points.a) == pytest.approx(1, abs=1e-4)

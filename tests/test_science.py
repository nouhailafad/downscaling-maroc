import numpy as np
import pytest

from src.science.methodes import corriger
from src.science.metriques import biais_saisonnier, changement, competence, ecart_signal, erreur_distribution
from src.science.qdm_manuel import qdm_manuel, qm_manuel


@pytest.mark.parametrize("methode", ["EQM", "QDM"])
def test_modele_egal_a_la_reference_ne_change_presque_pas(fabrique, methode):
    ref = fabrique.temperature(1981, 2000)
    passe, _ = corriger(methode, ref, ref.copy(), ref.copy(), "tasmax")
    assert float(abs(passe - ref).mean()) < 0.1


@pytest.mark.parametrize("methode", ["EQM", "QDM"])
def test_biais_de_2_degres_supprime(fabrique, methode):
    ref = fabrique.temperature(1981, 2000)
    modele = fabrique.temperature(1981, 2000, decalage=2.0, graine=1)
    passe, _ = corriger(methode, ref, modele, modele, "tasmax")
    assert biais_saisonnier(modele, ref) > 1.8
    assert biais_saisonnier(passe, ref) < 0.1


def test_qdm_garde_un_rechauffement_de_3_degres(fabrique):
    ref = fabrique.temperature(1981, 2000)
    passe = fabrique.temperature(1981, 2000, decalage=1.0, sd=4.0, graine=1)
    futur = fabrique.temperature(2081, 2100, decalage=4.0, sd=4.0, graine=2)
    p, f = corriger("QDM", ref, passe, futur, "tasmax")
    assert changement(f, p, "tasmax") == pytest.approx(changement(futur, passe, "tasmax"), abs=0.1)
    pe, fe = corriger("EQM", ref, passe, futur, "tasmax")
    assert ecart_signal(passe, futur, pe, fe, "tasmax") > 0.5      # EQM déforme : c'est le piège connu


@pytest.mark.parametrize("methode", ["EQM", "QDM"])
def test_pluie_ni_vide_ni_negative(fabrique, methode):
    ref = fabrique.pluie(1981, 2000)
    passe = fabrique.pluie(1981, 2000, prob=0.4, echelle=3.0, graine=1)
    futur = fabrique.pluie(2081, 2100, facteur=0.5, prob=0.4, echelle=3.0, graine=2)
    for x in corriger(methode, ref, passe, futur, "pr"):
        assert not x.isnull().any()
        assert float(x.min()) >= 0


def test_qdm_pluie_divisee_par_deux(fabrique):
    ref = fabrique.pluie(1981, 2000)
    passe = fabrique.pluie(1981, 2000, prob=0.4, echelle=3.0, graine=1)
    futur = (passe * 0.5).assign_attrs(passe.attrs)
    p, f = corriger("QDM", ref, passe, futur, "pr")
    assert 0.4 <= float(f.mean() / p.mean()) <= 0.6


def test_bibliotheque_et_version_manuelle_d_accord(fabrique):
    ref = fabrique.temperature(1981, 2000)
    passe = fabrique.temperature(1981, 2000, decalage=2.0, sd=3.0, graine=1)
    futur = fabrique.temperature(2081, 2100, decalage=5.0, sd=3.0, graine=2)
    _, qdm = corriger("QDM", ref, passe, futur, "tasmax")
    _, eqm = corriger("EQM", ref, passe, futur, "tasmax")
    assert float(abs(qdm.mean() - qdm_manuel(futur, passe, ref).mean())) < 0.1
    assert float(abs(qdm - qdm_manuel(futur, passe, ref)).mean()) < 0.3
    assert float(abs(eqm.mean() - qm_manuel(futur, passe, ref).mean())) < 0.3


def test_biais_qui_se_compensent_sont_detectes(fabrique):
    ref = fabrique.temperature(1981, 1985)
    ete = ref.time.dt.month.isin([6, 7, 8])
    hiver = ref.time.dt.month.isin([12, 1, 2])
    faux = (ref + 3.0 * ete - 3.0 * hiver).transpose("time", "lat", "lon")
    assert abs(float((faux - ref).mean())) < 0.1                    # la moyenne simple ne voit rien
    assert biais_saisonnier(faux, ref) == pytest.approx(1.5, abs=0.01)


def test_competence():
    assert competence(0.3, 2.4) == pytest.approx(0.875)
    with pytest.raises(ValueError):
        competence(0.1, 0.0)


def test_distribution_nulle_pour_series_identiques(fabrique):
    ref = fabrique.temperature(1981, 1985)
    assert erreur_distribution(ref, ref) == 0


def test_erreurs_claires(fabrique):
    t = fabrique.temperature(1981, 1982)
    with pytest.raises(ValueError, match="inconnue"):
        corriger("magie", t, t, t, "tasmax")
    with pytest.raises(ValueError, match="unités"):
        corriger("QDM", t, t.assign_attrs(units="K"), t, "tasmax")
    with pytest.raises(NotImplementedError):
        corriger("BCSD", t, t, t, "tasmax")
    assert np.isfinite(t).all()

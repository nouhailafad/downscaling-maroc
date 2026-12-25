"""Moteur : trois contrôles indépendants (bibliothèque xsdba, version manuelle, cas au résultat connu)."""
import numpy as np
import pytest

from src.science import methodes, moteur
from src.science.metriques import biais_saisonnier, changement, ecart_signal
from src.science.moteur import apprendre
from src.science.qdm_manuel import qdm_manuel, qm_manuel


def _corriger(methode, ref, passe, futur, variable, reglages=None):
    c = apprendre(methode, ref, passe, variable, reglages)
    return c.appliquer(passe, 1), c.appliquer(futur, 2)


@pytest.fixture
def chaud(fabrique):
    """ERA5, modèle passé (+2 °C, trop variable), modèle futur (+3 °C de plus)."""
    return (fabrique.temperature(1981, 2000), fabrique.temperature(1981, 2000, decalage=2.0, sd=3.0, graine=1),
            fabrique.temperature(2081, 2100, decalage=5.0, sd=3.0, graine=2))


@pytest.fixture
def pluies(fabrique):
    return (fabrique.pluie(1981, 2000), fabrique.pluie(1981, 2000, prob=0.4, echelle=3.0, graine=1),
            fabrique.pluie(2081, 2100, facteur=0.5, prob=0.4, echelle=3.0, graine=2))


# --- 1. résultat connu

@pytest.mark.parametrize("methode", ["EQM", "QDM"])
@pytest.mark.parametrize("reglages", [{}, {"interpolation_facteurs": "nearest"}, {"n_quantiles": 30}, {"regroupement": "time.dayofyear"}])
def test_biais_de_2_degres_supprime(chaud, methode, reglages):
    ref, passe, _ = chaud
    corrige = apprendre(methode, ref, passe, "tasmax", reglages).appliquer(passe)
    assert biais_saisonnier(passe, ref) > 1.8 and biais_saisonnier(corrige, ref) < 0.1
    assert corrige.dims == passe.dims and corrige.attrs == passe.attrs and corrige.dtype == "float32"


def test_qdm_garde_le_rechauffement_eqm_le_deforme(chaud):
    ref, passe, futur = chaud
    assert ecart_signal(passe, futur, *_corriger("QDM", ref, passe, futur, "tasmax"), "tasmax") < 0.1
    assert ecart_signal(passe, futur, *_corriger("EQM", ref, passe, futur, "tasmax"), "tasmax") > 0.3


def test_pluie_divisee_par_deux(pluies):
    ref, passe, _ = pluies
    p, f = _corriger("QDM", ref, passe, (passe * 0.5).assign_attrs(passe.attrs), "pr")
    assert 0.4 <= float(f.mean() / p.mean()) <= 0.6


def test_interpolation_ne_change_rien(chaud):
    ref, passe, futur = chaud
    assert apprendre("interpolation", ref, passe, "tasmax").appliquer(futur).identical(futur)


# --- 2. la bibliothèque xsdba

@pytest.mark.parametrize("methode", ["EQM", "QDM"])
def test_accord_avec_xsdba_temperature(chaud, methode):
    """« nearest » : même calcul, donc même résultat. « linear » : xsdba mélange en plus les corrections
    de deux mois voisins. L'écart est donc au changement de mois, pas au milieu."""
    ref, passe, futur = chaud
    ecarts = {}
    for facteurs in ("nearest", "linear"):
        r = {"interpolation_facteurs": facteurs, "quantiles_hauts": []}       # xsdba n'a que des niveaux réguliers
        ecarts[facteurs] = _corriger(methode, ref, passe, futur, "tasmax", r)[1] - methodes.corriger(methode, ref, passe, futur, "tasmax", r)[1]
    assert float(abs(ecarts["nearest"]).mean()) < 0.01
    lineaire = ecarts["linear"]
    assert abs(float(lineaire.mean())) < 0.02
    assert float(abs(lineaire.sel(time=lineaire.time.dt.day == 15)).mean()) < 0.03


@pytest.mark.parametrize("methode", ["EQM", "QDM"])
def test_accord_avec_xsdba_pluie(pluies, methode):
    ref, passe, futur = pluies
    nous = _corriger(methode, ref, passe, futur, "pr", {"pluie_rapport_max": 1e9, "pluie_multiple_max": 1e9, "quantiles_hauts": []})   # comme xsdba
    eux = methodes.corriger(methode, ref, passe, futur, "pr")
    for a, b in zip(nous, eux, strict=True):
        assert float(a.mean()) == pytest.approx(float(b.mean()), rel=0.03)
        assert float((a >= 1).mean()) == pytest.approx(float((b >= 1).mean()), abs=0.01)


# --- 3. la version manuelle du premier notebook

def test_accord_avec_la_version_manuelle(chaud):
    ref, passe, futur = chaud
    assert float(abs(_corriger("QDM", ref, passe, futur, "tasmax")[1] - qdm_manuel(futur, passe, ref)).mean()) < 0.1
    assert float(abs(_corriger("EQM", ref, passe, futur, "tasmax")[1] - qm_manuel(futur, passe, ref)).mean()) < 0.1


# --- la pluie impossible

def test_modele_presque_sec_ne_cree_plus_de_deluge(fabrique):
    """Le cas du Sahara : le modèle passé est sec, puis un orage arrive dans le futur."""
    ref = fabrique.pluie(1981, 2000, prob=0.10, echelle=8.0)
    passe = fabrique.pluie(1981, 2000, prob=0.002, echelle=0.5, graine=1)
    futur = fabrique.pluie(2081, 2100, prob=0.03, echelle=10.0, graine=2)
    sans = apprendre("QDM", ref, passe, "pr", {"pluie_rapport_max": 1e9, "pluie_multiple_max": 1e9}).appliquer(futur)
    assert float(sans.max()) > 500                                            # le problème existe bien
    c = apprendre("QDM", ref, passe, "pr")
    avec = c.appliquer(futur)
    assert float(avec.max()) <= 2 * float(ref.max()) and float(avec.min()) == 0
    assert c.stats["rapports_plafonnes"] > 0 and c.stats["valeurs"] == futur.size


def test_petites_pluies_mises_a_zero(pluies):
    y = _corriger("QDM", *pluies, "pr")[1].values
    assert not ((y > 0) & (y < 0.1)).any() and (y >= 0).all()


# --- briques

def test_quantiles_identiques_a_numpy():
    v = np.random.default_rng(0).normal(size=(3, 101)).astype("float32")
    niveaux = moteur._niveaux(moteur.reglages_moteur())
    assert (np.diff(niveaux) > 0).all() and niveaux[0] == 0.01 and niveaux[-1] == 0.9995
    np.testing.assert_allclose(moteur._quantiles(v, niveaux), np.quantile(v, niveaux, axis=1).T, atol=1e-6)


def test_la_pluie_du_desert_n_est_pas_perdue(fabrique):
    """Un jour de pluie sur 100 : tout se joue au-dessus du quantile 99 %."""
    ref, passe = fabrique.pluie(1981, 2014, prob=0.01, echelle=8.0), fabrique.pluie(1981, 2014, prob=0.01, echelle=4.0, graine=1)
    total, sans = (float(apprendre("QDM", ref, passe, "pr", r).appliquer(passe, 1).mean() / ref.mean()) for r in ({}, {"quantiles_hauts": []}))
    assert total == pytest.approx(1, abs=0.12)
    assert sans < total - 0.1                                                 # le défaut existait bien


def test_fenetre_glissante_couvre_chaque_jour_une_fois(fabrique):
    t = fabrique.temperature(1981, 1982)
    groupes = moteur._groupes(t.time, moteur.reglages_moteur({"regroupement": "time.dayofyear"}))
    assert sorted(np.concatenate([g[0] for g in groupes])) == list(range(730))
    assert {len(g[1]) for g in groupes} == {62}                               # 31 jours, 2 années, même en janvier


def test_points_ou_carte_meme_resultat(chaud):
    ref, passe, futur = chaud
    carte = _corriger("QDM", ref, passe, futur, "tasmax")[1]
    points = _corriger("QDM", *(x.stack(point=("lat", "lon")) for x in (ref, passe, futur)), "tasmax")[1]
    np.testing.assert_array_equal(points.values, carte.values.reshape(points.shape))


def test_refus_clairs(chaud, fabrique):
    ref, passe, futur = chaud
    with pytest.raises(ValueError, match="Méthode inconnue"):
        apprendre("magie", ref, passe, "tasmax")
    with pytest.raises(ValueError, match="Réglages inconnus"):
        apprendre("QDM", ref, passe, "tasmax", {"vitesse": 3})
    with pytest.raises(ValueError, match="Unités différentes"):
        apprendre("QDM", ref, passe.assign_attrs(units="K"), "tasmax")
    with pytest.raises(ValueError, match="mêmes points ou les mêmes jours"):
        apprendre("QDM", ref, passe.isel(lat=slice(0, 1)), "tasmax")
    with pytest.raises(ValueError, match="vide"):
        apprendre("QDM", ref, passe.where(passe.time.dt.year > 1981).assign_attrs(passe.attrs), "tasmax")
    with pytest.raises(ValueError, match="points reçus"):
        apprendre("QDM", ref, passe, "tasmax").appliquer(futur.isel(lat=slice(0, 1)))

"""Étape 9.1. Quatre périodes futures qui se suivent, de 2021 à 2100 : les reconnaître, les calculer, les écrire."""
import itertools
import re

import pytest
from test_faits import CHOIX, fausses_valeurs, plan, selection

from src.agents import redacteur
from src.agents.demandes import plan_par_regles
from src.periodes import a_ecrire, en_liste, expression_sans_periode, futurs, periode_de, periodes_citees
from src.rapport.assemblage import COLONNES_MAX, _quand, _tableaux
from src.rapport.controle import motifs_connus
from src.rapport.faits import fabriquer_faits, faits_par_theme
from src.rapport.trous import phrases_des_sources
from src.science.execution import _GRAINES, PASSE, _periodes

QUATRE = ["2021-2040", "2041-2060", "2061-2080", "2081-2100"]


def test_les_periodes_se_suivent_sans_trou():
    assert list(futurs()) == QUATRE
    for (_, fin), (debut, _) in itertools.pairwise(futurs().values()):
        assert debut == fin + 1
    assert all(periode_de(a) == QUATRE[(a - 2021) // 20] for a in range(2021, 2101))
    assert periode_de(2020) is None and periode_de(2101) is None


@pytest.mark.parametrize("texte, attendu", [
    ("La chaleur à Agadir en 2030", ["2021-2040"]),
    ("La pluie vers 2070 à Tanger", ["2061-2080"]),
    ("entre 2030 et 2080", QUATRE[:3]), ("de 2030 à 2100", QUATRE),
    ("de 2045 à 2065", ["2041-2060", "2061-2080"]),
    ("2061-2080", ["2061-2080"]),
    ("au milieu du siècle et à la fin du siècle", ["2041-2060", "2081-2100"]),
    ("dans les prochaines années", ["2021-2040"]),
    ("en 2015", []), ("le 20301", []), ("La chaleur à Agadir", []),
])
def test_periodes_citees(texte, attendu):
    assert periodes_citees(texte) == attendu


def test_sans_periode_proche_les_mots_sont_signales(monkeypatch):
    assert expression_sans_periode("Fera-t-il bientôt chaud ?") is None
    monkeypatch.setattr("src.periodes.futurs", lambda: {"2041-2060": (2041, 2060)})
    assert expression_sans_periode("Fera-t-il bientôt chaud ?") == "bientôt"


def test_le_texte_cite_la_fin_et_le_debut():
    assert a_ecrire(QUATRE) == ["2081-2100", "2021-2040"] and a_ecrire(QUATRE[:2]) == ["2041-2060", "2021-2040"] and a_ecrire(QUATRE[2:3]) == ["2061-2080"]
    assert en_liste(QUATRE[:1]) == "2021-2040" and en_liste(QUATRE[:3]) == "2021-2040, 2041-2060 et 2061-2080"


def test_sans_horizon_les_quatre_periodes_sont_etudiees():
    assert plan_par_regles("Comment vont évoluer les vagues de chaleur à Agadir ?").periodes == QUATRE
    assert plan_par_regles("La chaleur à Agadir en 2030").periodes == ["2021-2040"]


def _faits(periodes):
    p = plan(zones=["souss_massa"], periodes=periodes)
    return fabriquer_faits(p, selection(["A", "B", "C"]), CHOIX, fausses_valeurs(p, ["A", "B", "C"]))


@pytest.mark.parametrize("n, par_variable", [(1, 1), (2, 1), (3, 2), (4, 2)])
def test_un_tableau_a_quatre_colonnes_au_plus(n, par_variable):
    faits = _faits(QUATRE[:n])
    tableaux = _tableaux(faits)
    assert [t.variable for t in tableaux] == ["tasmax"] * par_variable + ["pr"] * par_variable
    assert all(len(t.colonnes) <= COLONNES_MAX for t in tableaux)
    chaleur = [c for t in tableaux if t.variable == "tasmax" for c in t.colonnes]
    assert len(chaleur) == len(set(chaleur)) == 2 * n and [p for p, _ in chaleur] == sorted(p for p, _ in chaleur)
    assert sum(len(lignes) * len(t.colonnes) for t in tableaux for _, lignes in t.zones) == len(faits)          # aucun fait perdu


def test_la_note_dit_ou_sont_les_autres_periodes():
    faits = _faits(QUATRE)
    assert {f.periode for f in faits_par_theme(faits, "temperature", 8)} <= {"2021-2040", "2081-2100"}
    etat = {"plan": plan(zones=["souss_massa"], periodes=QUATRE).model_dump()}
    assert redacteur._note_des_periodes("temperature", etat) == "Cette section donne aussi, en tableau, les résultats de 2041-2060 et 2061-2080."
    assert redacteur._note_des_periodes("resume", etat) == ""
    etat["plan"]["periodes"] = QUATRE[:2]
    assert redacteur._note_des_periodes("temperature", etat) == ""


def test_puis_ne_remonte_jamais_le_temps():
    f = redacteur._sans_retour_en_arriere
    assert f("Elle monte en 2081-2100, puis moins en 2061-2080.") == "Elle monte en 2081-2100, et moins en 2061-2080."
    assert f("Elle monte en 2021-2040, puis plus en 2061-2080.") == "Elle monte en 2021-2040, puis plus en 2061-2080."


def test_chaque_periode_est_reconnue_dans_le_texte_du_rapport():
    motifs = dict(motifs_connus()["periode"])
    assert list(motifs) == QUATRE
    for nom, (a, _) in futurs().items():
        assert [p for p, m in motifs.items() if m.search(f"vers {a + 9}, il fait plus chaud")] == [nom]


def test_chaque_futur_a_sa_graine():
    """Les quatre futurs de la version 1.0 gardent leur numéro : leurs résultats restent les mêmes au chiffre près."""
    cles = [(e, a) for nom, (e, a, _) in _periodes().items() if nom != PASSE]
    assert len(cles) == 8 and all(k in _GRAINES for k in cles) and len(set(_GRAINES.values())) == len(_GRAINES) == 9
    assert [_GRAINES[k] for k in (("ssp245", 2041), ("ssp245", 2081), ("ssp585", 2041), ("ssp585", 2081))] == [2, 3, 4, 5]


def test_le_sous_titre_reste_court():
    assert _quand(QUATRE) == "de 2021 à 2100" and _quand(QUATRE[1:]) == "de 2041 à 2100"
    assert _quand([QUATRE[1], QUATRE[3]]) == "2041-2060 et 2081-2100" and _quand(QUATRE[:1]) == "2021-2040"


def test_a_l_ecran_huit_colonnes_deviennent_une_evolution():
    from src.interface.resultats import tableau_des_regions
    html = tableau_des_regions(_faits(QUATRE), "TXmoy", "souss_massa", "ssp585")
    assert len(re.findall(r"<th[ >]", html)) == 5 and "SSP5-8.5" in html and "SSP2-4.5" not in html and all(p in html for p in QUATRE)
    html = tableau_des_regions(_faits(QUATRE[:2]), "TXmoy", "souss_massa", "ssp585")
    assert len(re.findall(r"<th[ >]", html)) == 5 and "SSP2-4.5" in html


def test_les_nombres_de_la_barre_ne_se_touchent_pas():
    import numpy as np

    from src.rapport.cartes_du_rapport import _reperes
    n = np.arange(-60, 61, 15)
    assert list(_reperes(n, False)) == list(n) and list(_reperes(n, True)) == [-60, -30, 0, 30, 60]
    assert 0 in _reperes(np.arange(-45, 46, 15), True) and len(_reperes(np.arange(5), True)) == 5


def test_deux_sources_presque_egales_sont_citees_ensemble():
    """Le Maroc entier, température, 2061-2080 : 44 % pour le modèle, 43 % pour le scénario. « Surtout du modèle » serait faux."""
    def ligne(periode, modele, scenario, nette):
        return {"variable": "tasmax", "periode": periode, "dominante": "modele", "nette": nette, "parts": {"modele": modele, "scenario": scenario, "methode": 0.07, "combinaisons": 0.06}}
    lignes = [ligne(QUATRE[0], 0.74, 0.13, True), ligne(QUATRE[1], 0.65, 0.22, True), ligne(QUATRE[2], 0.44, 0.43, False)]
    assert phrases_des_sources(lignes) == [
        "Pour la température, en 2021-2040 et 2041-2060, les différences entre les résultats viennent surtout du choix du modèle mondial.",
        "Pour la température, en 2061-2080, les différences entre les résultats viennent presque autant du scénario d'émissions que du choix du modèle mondial."]

"""Streamlit ferme toutes les figures de pyplot après chaque affichage de page, même celles qu'un agent est en train de dessiner.

Vu le 27 décembre : une carte dessinée pendant un rafraîchissement avait ses axes réduits et décalés, jusque dans le PDF.
"""
import functools

import matplotlib.pyplot as plt
import pytest
from matplotlib.axis import Axis
from matplotlib.backends.backend_agg import FigureCanvasAgg
from test_rapport_complet import PRES, vrai_etat

from src.rapport import cartes_du_rapport as cartes


@pytest.fixture(autouse=True)
def _vraies_cartes_livrees(monkeypatch):
    """Les cartes de la démonstration : ces tests marchent aussi dans une copie neuve, sans les données."""
    monkeypatch.setenv("MODE_DONNEES", "demo")


@pytest.fixture(scope="module")
def etat():
    return vrai_etat(("souss_massa",), ("tasmax",), (PRES,))[0]


def dessiner(etat, dossier):
    dossier.mkdir()
    return {f["fichier"]: (dossier / f["fichier"]).read_bytes() for f in cartes.dessiner(etat, dossier)}


def carte_de_la_page(etat) -> bytes:
    ds = cartes.champs_medians([m["modele"] for m in etat["selection"]["retenus"]], "tasmax", etat["choix_methodes"]["tasmax"])
    return cartes.carte_seule(ds, "TXmoy", PRES, "ssp245", ["souss_massa"])


def test_une_page_qui_se_rafraichit_ne_touche_pas_aux_figures(etat, tmp_path, monkeypatch):
    """La fermeture arrive au pire moment : au milieu du dessin, juste avant l'encre des villes et des axes."""
    normales, dessin, ecriture = dessiner(etat, tmp_path / "a"), Axis.draw, FigureCanvasAgg.print_png
    passages, fermees = [], []

    @functools.wraps(ecriture)
    def print_png(self, *a, **k):                        # matplotlib dessine deux fois : à blanc pour placer les axes, puis pour de vrai
        passages.append(self.figure)
        return ecriture(self, *a, **k)

    def draw(self, *a, **k):
        figure = self.get_figure(root=True)
        if passages.count(figure) == 2 and figure not in fermees:
            fermees.append(figure)
            plt.close("all")                             # ce que fait Streamlit, dans un autre fil
        return dessin(self, *a, **k)
    monkeypatch.setattr(FigureCanvasAgg, "print_png", print_png)
    monkeypatch.setattr(Axis, "draw", draw)
    derangees = dessiner(etat, tmp_path / "b")
    assert len(fermees) == len(normales) == 2
    assert [nom for nom in normales if normales[nom] != derangees[nom]] == []


def test_aucune_figure_du_projet_n_est_connue_de_pyplot(etat, tmp_path, monkeypatch):
    plt.close("all")
    monkeypatch.setattr(plt, "figure", lambda *a, **k: pytest.fail("figure créée avec pyplot"))
    dessiner(etat, tmp_path / "c")
    assert carte_de_la_page(etat)[:4] == b"\x89PNG" and plt.get_fignums() == []


def test_la_carte_de_la_page_ne_change_pas_celles_du_rapport(etat, tmp_path):
    """La page dessine la même carte sur fond noir, avec une autre police. Le rapport garde les siennes."""
    avant = dessiner(etat, tmp_path / "d")
    noire = carte_de_la_page(etat)
    assert dessiner(etat, tmp_path / "e") == avant and noire not in avant.values()

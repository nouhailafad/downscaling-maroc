"""Étape 9.2 : le mouvement de la page. Les animations montrent un changement, et ne changent jamais un nombre."""
import re

import pytest
import streamlit as st

from src.config import RACINE
from src.interface import mouvement, resultats, style, suivi

CSS = mouvement.CSS


class F:
    """Un fait réduit à ce que lit le graphique."""

    def __init__(self, scenario, bas, valeur, haut, periode="2021-2040", indicateur="TXx", zone="souss_massa"):
        self.scenario, self.borne_basse, self.valeur, self.borne_haute = scenario, bas, valeur, haut
        self.periode, self.indicateur, self.zone, self.unite = periode, indicateur, zone, "°C"
        self.id = f"{scenario}{periode}{indicateur}"


@pytest.fixture
def memoire(monkeypatch):
    m = {}
    monkeypatch.setattr(st, "session_state", m)
    return m


@pytest.mark.parametrize("nombre,avant", [("+11", ""), ("+17", "+11"), ("−3,4", "+12,8"), ("0", "+5")])
def test_le_vrai_nombre_reste_dans_le_texte(nombre, avant):
    assert re.sub(r"<[^>]+>", "", mouvement.rouler(nombre, avant)) == nombre


def test_chaque_chiffre_part_de_l_ancien_en_comptant_depuis_la_droite():
    assert re.findall(r"--a:(\d);--de:(\d)", mouvement.rouler("+105", "+17")) == [("1", "0"), ("0", "1"), ("5", "7")]


def test_une_page_rejouee_ne_change_pas_le_mouvement(memoire):
    assert mouvement.precedent("c", "a") is None
    assert mouvement.precedent("c", "b") == "a" and mouvement.tour("c") == 0
    assert mouvement.precedent("c", "b") == "a" and mouvement.tour("c") == 0
    assert mouvement.precedent("c", "a") == "b" and mouvement.tour("c") == 1


def test_les_barres_glissent_seulement_sur_le_meme_axe():
    a = [F("ssp245", 1, 2, 3), F("ssp585", 1, 3, 4)]
    b = [F("ssp245", 1, 2.5, 3.5, "2041-2060"), F("ssp585", 1, 3.5, 4, "2041-2060")]
    c = [F("ssp245", 2, 5, 9, "2081-2100"), F("ssp585", 3, 8, 14, "2081-2100")]
    meme, autre = resultats.intervalles(a + b + c, b[0], a[0]), resultats.intervalles(a + b + c, c[0], a[0])
    assert " glisse" in meme and " pousse" not in meme
    assert " pousse" in autre and " glisse" not in autre
    assert " pousse" in resultats.intervalles(a, a[0])


def _info(n):
    e = {"agent": "collecteur", "type": "etape", "a_s": 1.0, "duree_s": 1.0, "sortie": {}, "appels": []}
    return {"etat": {}, "etapes": [dict(e) for _ in range(n)], "actuelle": {"agent": "downscaler", "depuis_s": 5.0}, "situation": "en_cours"}


def test_seules_les_nouvelles_etapes_entrent(monkeypatch):
    monkeypatch.setattr(suivi.recit, "raconter", lambda *a: "texte")
    monkeypatch.setattr(suivi.recit, "appels", lambda e: "")
    monkeypatch.setattr(suivi.recit, "a_venir", lambda *a: [])
    assert suivi.deroulement(_info(3), 1).count(" neuf") == 2
    assert suivi.deroulement(_info(3), 3).count(" neuf") == 0
    assert suivi.deroulement(_info(3)).count(" neuf") == 0          # une étude finie s'affiche d'un coup


def test_la_lumiere_continue_apres_un_nouveau_dessin(monkeypatch):
    monkeypatch.setattr(suivi.recit, "a_venir", lambda *a: [])
    t = float(re.search(r"--t:-([\d.]+)s", suivi.deroulement(_info(0))).group(1))
    assert t == pytest.approx(5.0 % mouvement.TOUR_S, abs=.01)


def test_une_seule_boucle():
    assert re.findall(r"animation: (\w+)[^;]*infinite", CSS) == ["parcourir"]


def test_seulement_des_proprietes_legeres():
    """Déplacer un bloc avec sa largeur ou sa marge oblige le navigateur à tout remesurer."""
    images = re.findall(r"@keyframes \w+ \{(.*?\})\s*\}", CSS)
    assert images and {p for i in images for p in re.findall(r"([\w-]+):", i)} - {"--a"} <= {"opacity", "transform", "clip-path", "color"}


def test_chaque_animation_citee_existe():
    noms = set(re.findall(r"@keyframes (\w+)", CSS))
    citees = set(re.findall(r"animation: (?!none)(\w+)", CSS))
    for liste in re.findall(r"animation-name: ([^;]+);", CSS):
        citees |= set(liste.split(", "))
    assert citees == noms


def test_l_ordinateur_peut_demander_moins_de_mouvement():
    assert "prefers-reduced-motion: reduce" in CSS and "animation: none !important" in CSS


def test_ni_internet_ni_nouvelle_couleur():
    assert "http" not in CSS and "url(" not in CSS and not re.findall(r"#[0-9a-fA-F]{3,6}\b", CSS)


def test_les_animations_sont_ecrites_a_un_seul_endroit():
    for f in (RACINE / "src" / "interface").glob("*.py"):
        if f.name != "mouvement.py":
            assert "@keyframes" not in f.read_text(encoding="utf-8"), f.name
    assert style.mouvement is mouvement

"""Règles par défaut : le pipeline fixe, sans modèle de langage."""
import pandas as pd
import pytest

from src.agents import regles
from src.agents.contrats import ChoixMethode, SelectionModeles

NOTES = pd.DataFrame({"modele": ["EC-Earth3", "GFDL-ESM4", "IPSL-CM6A-LR", "MIROC6"], "score_global": [0.88, 0.84, 0.34, 0.30]})


@pytest.fixture(autouse=True)
def donnees(monkeypatch):
    monkeypatch.setattr(regles, "lire_notation", lambda: NOTES)
    monkeypatch.setattr(regles, "lire_manifeste", lambda: None)
    monkeypatch.setattr(regles, "statut_modele", lambda _, m: ("casse" if m == "MIROC6" else "ok", ""))


def noms(maj):
    return [m.modele for m in SelectionModeles.model_validate(maj["selection"]).retenus]


def test_modele_du_socle_avec_alerte():
    maj = regles.collecter({}, None)
    assert noms(maj) == ["IPSL-CM6A-LR"] and "Un seul modèle" in maj["alertes"][0]
    assert maj["selection"]["retenus"][0]["score_cite"] == 0.34


def test_modele_casse_remplace_par_le_mieux_note():
    maj = regles.collecter({"options": {"modeles": ["MIROC6", "EC-Earth3"]}}, None)
    assert noms(maj) == ["EC-Earth3", "GFDL-ESM4"] and "MIROC6 → GFDL-ESM4" in maj["alertes"][0]
    maj = regles.collecter({"modeles_casses": ["IPSL-CM6A-LR", "EC-Earth3"]}, None)
    assert noms(maj) == ["GFDL-ESM4"]


def test_aucun_modele_utilisable(monkeypatch):
    monkeypatch.setattr(regles, "statut_modele", lambda *_: ("absent", ""))
    with pytest.raises(RuntimeError, match="Aucun modèle utilisable"):
        regles.collecter({}, None)


def test_methode_une_par_variable_sans_refaire(monkeypatch):
    demandees = []

    def tableau(variable, modeles):
        demandees.append((variable, modeles))
        t = pd.DataFrame({"methode": ["interpolation", "QDM"], "global": [0.0, 0.8], "ecart_signal": [0.0, 0.1], "barrieres": ["référence", "OK"]})
        t.attrs["alertes"] = ["BCSD absente"]
        return t
    monkeypatch.setattr(regles, "tableau_scores", tableau)
    deja = regles.methode_de_repli("tasmax")
    e = {"plan": {"variables": ["tasmax", "pr"]}, "selection": {"retenus": [{"modele": "EC-Earth3"}]}, "choix_methodes": {"tasmax": deja}}
    maj = regles.corriger(e, None)
    assert demandees == [("pr", ["EC-Earth3"])] and maj["alertes"] == ["BCSD absente"]
    assert maj["choix_methodes"]["tasmax"] == deja and ChoixMethode.model_validate(maj["choix_methodes"]["pr"]).methode == "QDM"

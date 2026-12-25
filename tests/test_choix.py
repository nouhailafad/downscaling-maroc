"""Règle par défaut : la barrière passe avant le score."""
import pandas as pd

from src.science.choix import choisir_par_regle


def _tableau(*lignes):
    noms = ["methode", "global", "ecart_signal", "barrieres"]
    return pd.DataFrame([("interpolation", 0.0, 0.0, "référence"), *lignes], columns=noms)


def test_meilleur_score_mais_signal_faux_refuse():
    c = choisir_par_regle(_tableau(("EQM", 0.95, 0.9, "signal déformé"), ("QDM", 0.60, 0.0, "OK")), "tasmax")
    assert c.methode == "QDM" and c.reserve == ""
    assert c.methodes_ecartees[0].methode == "EQM" and "signal" in c.methodes_ecartees[0].raison


def test_egalite_tranchee_par_le_signal():
    c = choisir_par_regle(_tableau(("EQM", 0.84, 0.2, "OK"), ("QDM", 0.82, 0.0, "OK")), "tasmax")
    assert c.methode == "QDM" and "presque égaux" in c.raison
    c = choisir_par_regle(_tableau(("EQM", 0.90, 0.2, "OK"), ("QDM", 0.82, 0.0, "OK")), "tasmax")
    assert c.methode == "EQM" and "Meilleur score" in c.raison


def test_aucune_acceptee_repli_et_alerte():
    c = choisir_par_regle(_tableau(("EQM", 0.1, 0.9, "compétence"), ("QDM", 0.1, 0.0, "compétence")), "pr")
    assert c.methode == "interpolation" and "pas corrigés" in c.reserve
    assert {m.methode for m in c.methodes_ecartees} == {"EQM", "QDM"}

"""Règle par défaut du choix de méthode, écrite en code.

L'agent Downscaler l'utilise quand le modèle de langage ne répond pas ou répond mal.
Elle sert aussi de comparaison : l'agent fait-il mieux qu'une règle simple ? (étape 8.1)
"""
from __future__ import annotations

import pandas as pd

from src.agents.contrats import ChoixMethode
from src.science.validation import REFERENCE

EGALITE = 0.03                 # deux scores plus proches que cela sont considérés égaux


def methodes_acceptees(tableau: pd.DataFrame) -> list[str]:
    return list(tableau[(tableau.barrieres == "OK") & (tableau.methode != REFERENCE)].methode)


def choisir_par_regle(tableau: pd.DataFrame, variable: str) -> ChoixMethode:
    """Meilleur score parmi les méthodes acceptées. Presque égales : celle qui déforme le moins le changement futur."""
    candidates = tableau[tableau.methode != REFERENCE]
    bonnes = tableau[tableau.methode.isin(methodes_acceptees(tableau))]
    if len(bonnes):
        proches = bonnes[bonnes["global"] >= bonnes["global"].max() - EGALITE]
        choisie = proches.sort_values(["ecart_signal", "global"], ascending=[True, False]).iloc[0]
        raison = ("Meilleur score parmi les méthodes acceptées." if len(proches) == 1
                  else "Scores presque égaux : c'est la méthode qui déforme le moins le changement futur.")
        reserve = ""
    else:
        choisie = tableau[tableau.methode == REFERENCE].iloc[0]
        raison = "Aucune méthode ne passe les barrières : on garde l'interpolation, sans correction."
        reserve = f"Les résultats de {variable} ne sont pas corrigés : ils contiennent le biais du modèle mondial."
    ecartees = [{"methode": r.methode, "raison": r.barrieres if r.barrieres != "OK" else "score plus faible ou signal plus déformé"}
                for r in candidates.itertuples() if r.methode != choisie.methode]
    return ChoixMethode(action="choisir", variable=variable, methode=choisie.methode, reglage=None,
                        scores_cites={"global": round(float(choisie["global"]), 4), "ecart_signal": round(float(choisie.ecart_signal), 4)},
                        raison=raison, methodes_ecartees=ecartees, reserve=reserve)

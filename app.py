"""L'application. Lancer :  python -m streamlit run app.py

Streamlit rejoue ce fichier du début à la fin à chaque clic. Il ne garde donc rien ici :
l'identifiant de l'étude est dans l'adresse de la page, et tout le reste est sur le disque.
"""
import traceback

import streamlit as st

from src.agents import lanceur
from src.interface import accueil, historique, style, suivi
from src.journal import masquer, valeurs_secretes

st.set_page_config(page_title="Climat futur du Maroc", layout="wide", initial_sidebar_state="collapsed")
style.appliquer()
try:
    if identifiant := st.query_params.get("execution"):
        suivi.afficher(identifiant)
    elif st.query_params.get("page") == "historique":
        historique.afficher()
    else:
        accueil.afficher()
except Exception:                                        # l'utilisateur lit une phrase, le détail va dans un fichier
    lanceur.DOSSIER.mkdir(exist_ok=True)
    (lanceur.DOSSIER / "erreur_interface.txt").write_text(masquer(traceback.format_exc(), valeurs_secretes()), encoding="utf-8")
    style.bloc(style.avis("La page n'a pas pu s'afficher. Recharge-la. Le détail est dans executions/erreur_interface.txt."))

"""La première page : poser une question."""
from __future__ import annotations

import streamlit as st

from src.agents import lanceur
from src.agents.demandes import LONGUEUR_MAX
from src.interface import style

MODES = {"en_ligne": ("En ligne", {}), "hors_ligne": ("Hors ligne, réponses déjà gardées", {"hors_ligne": True}),
         "sans_llm": ("Aucun, règles seules", {"sans_llm": True})}
EXEMPLES = ("Comment vont évoluer les canicules à Agadir vers 2050 ?", "Quel sera le climat du Maroc en fin de siècle ?",
            "Comment vont évoluer la pluie et la sécheresse dans l'Oriental ?")


def _choisir(exemple: str) -> None:
    st.session_state.question = exemple
    st.session_state.pop("refus", None)


def _lancer() -> None:
    """Appelé une fois par clic, avant que la page soit rejouée."""
    try:
        identifiant = lanceur.demarrer(st.session_state.get("question", ""), MODES[st.session_state.get("mode", "en_ligne")][1])
    except lanceur.LancementRefuse as e:
        st.session_state.refus = str(e)
        return
    st.session_state.pop("refus", None)
    st.query_params["execution"] = identifiant           # l'adresse garde l'exécution : recharger la page la retrouve


def _historique() -> None:
    st.query_params["page"] = "historique"


def afficher() -> None:
    gauche, droite = st.columns([1.55, 1], gap="large")
    with gauche:
        style.bloc('<h1 class="question">Le climat futur de six régions du Maroc</h1>'
                   '<p class="chapeau">Pose une question sur la chaleur ou la pluie. Des agents choisissent les modèles climatiques, corrigent leurs erreurs, '
                   "mesurent les changements et écrivent un rapport. Rien n'est publié sans ton accord.</p>")
        with st.form("demande", border=False):
            st.text_input("Question", key="question", max_chars=LONGUEUR_MAX, placeholder="Une région, un sujet et un horizon")
            st.radio("Modèle de langage", list(MODES), key="mode", format_func=lambda m: MODES[m][0], horizontal=True)
            st.form_submit_button("Lancer l'étude", type="primary", on_click=_lancer)
        if refus := st.session_state.get("refus"):
            style.bloc(style.avis(refus))
        if (autre := lanceur.en_cours()) is not None and st.button("Suivre l'étude en cours"):
            st.query_params["execution"] = autre
            st.rerun()
        style.bloc('<p class="note">Exemples de questions</p>')
        for i, exemple in enumerate(EXEMPLES):
            st.button(exemple, key=f"exemple_{i}", type="tertiary", on_click=_choisir, args=(exemple,))
        st.button("Études précédentes", on_click=_historique)
    with droite:
        st.image(style.carte_des_regions().decode("utf-8"), width="stretch")
        style.bloc(f'<p class="note">{style.texte("Périodes étudiées : 2041-2060 et 2081-2100, comparées à 1981-2014. Trait de côte : Natural Earth.")}</p>')

"""La première page : poser une question."""
from __future__ import annotations

import streamlit as st

from src.agents import lanceur
from src.agents.demandes import LONGUEUR_MAX
from src.config import charger_config, mode_demo
from src.interface import style
from src.llm.compteur import en_clair
from src.llm.fournisseur import FournisseurIndisponible, retour_des_cles
from src.periodes import en_liste, futurs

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
        identifiant = lanceur.demarrer(st.session_state.get("question", ""), MODES[st.session_state.get("mode", "hors_ligne" if mode_demo() else "en_ligne")][1])
    except lanceur.LancementRefuse as e:
        st.session_state.refus = str(e)
        return
    st.session_state.pop("refus", None)
    st.query_params["execution"] = identifiant           # l'adresse garde l'exécution : recharger la page la retrouve


def _limite_du_jour() -> str:
    """Prévenir avant de lancer, plutôt qu'après."""
    try:
        retour = retour_des_cles(charger_config()["llm"]["modele"])
    except FournisseurIndisponible:                      # pas de clé : l'étude le dira
        return ""
    return f"La limite de requêtes du jour est atteinte. Le modèle de langage revient le {en_clair(retour)}. Avant, les réponses déjà gardées et les règles du programme marchent." if retour else ""


def _chiffres() -> str:
    """Ce que l'application étudie, compté dans config.yaml."""
    c = charger_config()
    valeurs = ((len(c["zones"]), "régions"), (c["nombre_modeles_retenus"], "modèles climatiques"), (len(c["scenarios"]), "scénarios d'émissions"))
    regions = ", ".join(z["nom"] for z in c["zones"].values())
    a, b = c["periodes"]["passe"]
    return ('<div class="chiffres">' + "".join(f"<div><b>{n}</b>{nom}</div>" for n, nom in valeurs) + "</div>"
            f'<p class="note">{style.texte(f"{regions}. Périodes étudiées : {en_liste(list(futurs()))}, comparées à {a}-{b}.")}</p>')


def afficher() -> None:
    style.barre()
    with st.container(key="accueil"):
        style.bloc('<h1 class="accroche">Le climat du Maroc,<br>jusqu\'en 2100.</h1>'
                   '<p class="chapeau">Pose une question sur la chaleur ou la pluie. Des agents choisissent les modèles, corrigent leurs erreurs '
                   "et écrivent un rapport. Rien n'est publié sans ton accord.</p>")
        with st.form("demande", border=False):
            with st.container(horizontal=True, key="champ", gap="small"):
                st.text_input("Question", key="question", max_chars=LONGUEUR_MAX, placeholder="Une région, un sujet et un horizon", label_visibility="collapsed", width="stretch")
                st.form_submit_button("Lancer l'étude", type="primary", on_click=_lancer)
            st.radio("Modèle de langage", list(MODES), index=list(MODES).index("hors_ligne" if mode_demo() else "en_ligne"), key="mode", format_func=lambda m: MODES[m][0], horizontal=True)
        if mode_demo():
            style.bloc(style.avis("Démonstration : les vrais résultats sont livrés avec le projet, sans clé ni téléchargement. Les textes des agents sont gardés pour les trois questions ci-dessous."))
        if limite := _limite_du_jour():
            style.bloc(style.avis(limite))
        if refus := st.session_state.get("refus"):
            with st.container(key="refus"):
                style.bloc(style.avis(refus))
        if (autre := lanceur.en_cours()) is not None and st.button("Suivre l'étude en cours"):
            st.query_params["execution"] = autre
            st.rerun()
        with st.container(key="exemples"):
            for i, exemple in enumerate(EXEMPLES):
                st.button(exemple, key=f"exemple_{i}", type="tertiary", on_click=_choisir, args=(exemple,))
        style.bloc(_chiffres())

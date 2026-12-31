"""Les études déjà faites : les rouvrir, reprendre celles qui attendent."""
from __future__ import annotations

from html import escape
from urllib.parse import quote

import streamlit as st

from src.agents import lanceur
from src.interface import style

SITUATIONS = {"en_cours": "en cours", "attente": "à valider", "publie": "publié", "refuse": "refusé", "hors_perimetre": "hors du cadre", "arrete": "arrêtée",
              "erreur": "arrêtée par une erreur", "interrompue": "interrompue"}
A_FINIR = ("en_cours", "attente", "erreur", "interrompue")


def lignes(etudes: list[dict]) -> str:
    """Un tableau dont chaque question est un lien vers l'étude."""
    corps = "".join(f'<tr{" class=" + chr(34) + "a-finir" + chr(34) if e["situation"] in A_FINIR else ""}><td>{escape(e["date"])}</td><td><a href="?execution={quote(e["id"])}" target="_self">{escape(e["demande"])}</a></td>'
                    f'<td>{escape(SITUATIONS.get(e["situation"], e["situation"]))}</td><td>{escape(e["par"] or "-")}</td></tr>' for e in etudes)
    return f'<table class="t etudes"><thead><tr><th>Date</th><th>Question</th><th>État</th><th>Réponse de</th></tr></thead><tbody>{corps}</tbody></table>'


def afficher() -> None:
    style.barre()
    with st.container(key="page"):
        _contenu()


def _contenu() -> None:
    style.bloc('<h1 class="question">Études précédentes</h1>')
    etudes = lanceur.historique()
    if not etudes:
        style.bloc('<p class="note">Aucune étude pour le moment. Pose une première question.</p>')
        return
    html = ""
    for titre, siennes in (("À finir", [e for e in etudes if e["situation"] in A_FINIR]), ("Terminées", [e for e in etudes if e["situation"] not in A_FINIR])):
        if siennes:
            html += style.titre(titre) + lignes(siennes)
    style.bloc(html + '<p class="note">Ouvre une étude pour lire son rapport, donner ta réponse ou la reprendre après un arrêt. Un rapport refusé reste ici, sans être publié.</p>')

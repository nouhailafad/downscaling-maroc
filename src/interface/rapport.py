"""Lire le rapport et donner sa réponse. Rien n'est publié sans un nom.

L'aperçu vient du même contenu que le PDF : mêmes phrases, mêmes tableaux, mêmes figures.
"""
from __future__ import annotations

import re
from html import escape
from pathlib import Path

import streamlit as st

from src.agents import lanceur
from src.agents.lancement import ReponseImpossible
from src.interface import recit, style
from src.rapport.assemblage import ENTETES_CORRECTIONS, ENTETES_SOURCES, Contenu, Tableau, contenu
from src.rapport.trous import TITRES

_SECTION = {"tasmax": TITRES["temperature"], "pr": TITRES["pluie"]}


# ---------------------------------------------------------------- la réponse

def _repondre(identifiant: str, decision: str) -> None:
    """Appelé une fois par clic. Deux clics rapides : le lanceur ne garde que le premier."""
    s = st.session_state
    try:
        lanceur.repondre(identifiant, decision, s.get(f"correction_{identifiant}", ""), s.get(f"nom_{identifiant}", ""))
    except (lanceur.LancementRefuse, ReponseImpossible) as e:
        s.refus_reponse = str(e)
        return
    s.pop("refus_reponse", None)


def _formulaire(info: dict) -> None:
    i, corriger = info["id"], "corriger" in info["reponses"]
    style.bloc(style.titre("Ta réponse") + '<p class="note">Lis le rapport, puis choisis. Seul un rapport approuvé est publié.</p>')
    with st.form(f"reponse_{i}", border=False, enter_to_submit=False):          # la touche Entrée ne doit pas approuver
        st.text_input("Ton nom", key=f"nom_{i}", max_chars=lanceur.NOM_MAX, placeholder="Noté dans le rapport")
        st.form_submit_button("Approuver et publier", type="primary", on_click=_repondre, args=(i, "approuver"))
        if corriger:
            st.text_area("Ce qu'il faut corriger", key=f"correction_{i}", max_chars=lanceur.COMMENTAIRE_MAX, height=90, placeholder="Exemple : résumé plus court, commencer par la pluie")
            st.form_submit_button("Demander une correction", on_click=_repondre, args=(i, "corriger"))
        st.form_submit_button("Refuser le rapport", on_click=_repondre, args=(i, "refuser"))
    if refus := st.session_state.get("refus_reponse"):
        style.bloc(style.avis(refus))
    style.bloc('<p class="note">' + ("Une seule correction est possible. Elle change le texte, jamais les nombres." if corriger
                                      else "La correction a déjà été utilisée. Il reste à approuver ou à refuser.") + "</p>")


def _telechargement(info: dict) -> None:
    chemins = info["etat"].get("chemins") or {}
    publie = info["situation"] == "publie"
    nom = chemins.get("rapport") if publie else chemins.get("brouillon")
    chemin: Path | None = lanceur.DOSSIER / info["id"] / nom if nom else None
    if chemin and chemin.exists():
        st.download_button("Télécharger le rapport" if publie else "Télécharger le brouillon", chemin.read_bytes(), file_name=f"{chemin.stem}_{info['id']}.pdf", mime="application/pdf")


def _a_savoir(c: Contenu, a_decider: bool) -> str:
    """Ce que la personne doit voir avant de décider."""
    html = style.titre("À savoir avant de décider" if a_decider else "Avertissements")
    html += style.avis(f"{recit.accorder(len(c.erreurs), 'défaut')} dans le texte, non corrigé par les agents.") if c.erreurs else '<p class="note">Aucune erreur trouvée par la relecture.</p>'
    html += "".join(f'<p class="note">{style.texte(e)}</p>' for e in c.erreurs)
    return html + "".join(style.avis(a) for a in recit.regrouper_alertes(c.alertes))


# ---------------------------------------------------------------- l'aperçu

def _valeurs(t: Tableau) -> str:
    """Le grand tableau du rapport : les lignes d'une région sous son nom."""
    n = len(t.colonnes)
    tete = "<th>Indicateur</th>" + "".join(f'<th class="n">{style.texte(p)}<br>{escape(s)}</th>' for p, s in t.colonnes)
    corps = "".join(f'<tr class="groupe"><td colspan="{n + 1}">{escape(z)}</td></tr>' + "".join("<tr><td>" + escape(x[0]) + "</td>" + "".join(f'<td class="n">{escape(v)}</td>' for v in x[1:]) + "</tr>" for x in lignes)
                    for z, lignes in t.zones)
    return f'<div class="large"><table class="t"><thead><tr>{tete}</tr></thead><tbody>{corps}</tbody></table></div>'


def _paragraphes(textes: list[str]) -> str:
    return "".join(f'<p class="corps">{style.texte(x)}</p>' for x in textes)


def _note(texte: str) -> str:
    return f'<p class="note">{style.texte(texte)}</p>'


def _apercu(c: Contenu, info: dict) -> None:
    figures = {}
    for x in (info["etat"].get("pdf") or {}).get("cartes", []):
        figures.setdefault(TITRES.get(x.get("place", "temperature")), []).append(x)
    style.bloc(f'<h2 class="titre grand">{escape(c.titre)}</h2>{_note(c.sous_titre)}')
    for titre, paragraphes in c.sections:
        html = style.titre(titre) + _paragraphes(paragraphes)
        for t in c.tableaux:
            if _SECTION[t.variable] == titre:
                html += _valeurs(t) + _note(f"Médiane et, entre crochets, {c.intervalle}. † : les modèles ne s'accordent pas sur le sens.")
        if titre == TITRES["incertitude"] and c.sources:
            html += f'<div class="large">{style.tableau(ENTETES_SOURCES, c.sources, (2, 3, 4, 5))}</div>{_note(c.note_sources)}'
        style.bloc(html)
        for x in figures.get(titre, []):
            if (chemin := lanceur.DOSSIER / info["id"] / x["fichier"]).exists():
                st.image(str(chemin), width="stretch")
                style.bloc(_note(x["legende"]))
    with st.expander("Données, méthode, limites et références"):
        style.bloc(_paragraphes(c.methode) + style.tableau(ENTETES_CORRECTIONS, c.corrections, (2,)) + style.titre("Limites", 3) + _paragraphes(c.limites)
                   + style.titre("Références", 3) + "".join(_note(re.sub("</?i>", "", x)) for x in c.references))
    with st.expander(f"Annexe : les {len(c.annexe)} résultats"):
        style.bloc(f'<div class="large">{style.tableau(["Id", "Région", "Indicateur", "Période", "Scénario", "Changement", "Accord"], c.annexe)}</div>')


def afficher(info: dict) -> None:
    if not info["etat"].get("brouillon"):
        style.bloc('<p class="note">Le rapport apparaît ici quand il est écrit.</p>')
        return
    try:
        c = contenu(info["etat"])
    except (KeyError, ValueError, TypeError):            # une étude faite avec une ancienne version du projet
        style.bloc('<p class="note">Cette étude est trop ancienne pour être affichée ici. Son PDF reste disponible.</p>')
        _telechargement(info)
        return
    gauche, droite = st.columns([1.75, 1], gap="large")
    with droite:
        if info["situation"] == "attente":
            _formulaire(info)
        _telechargement(info)
        style.bloc(_a_savoir(c, info["situation"] == "attente"))
    with gauche, st.container(key="feuille"):            # une feuille de papier : la police et les couleurs du PDF
        _apercu(c, info)

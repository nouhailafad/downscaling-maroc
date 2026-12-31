"""La page d'une étude : ce que font les agents, et ce qu'ils décident. Elle lit l'état, elle ne calcule rien."""
from __future__ import annotations

from collections import Counter
from html import escape

import streamlit as st

from src.agents import lanceur
from src.agents.lancement import ReponseImpossible
from src.config import charger_config
from src.interface import rapport, recit, resultats, style
from src.interface.mouvement import TOUR_S

SITUATIONS = {"en_cours": "Étude en cours", "attente": "Brouillon prêt, à valider", "publie": "Rapport publié", "refuse": "Rapport refusé", "hors_perimetre": "Question hors du cadre de l'étude",
              "arrete": "Étude arrêtée", "erreur": "Étude arrêtée par une erreur", "interrompue": "Étude interrompue"}
UNITES_SIGNAL = {"tasmax": "°C", "pr": "points"}


# ---------------------------------------------------------------- le déroulement

def _ligne(classe: str, heure: str, nom: str, texte: str, detail: str = "", mouvement: str = "") -> str:
    return (f'<tr class="{classe}"{f" style={chr(34)}{mouvement}{chr(34)}" if mouvement else ""}><td class="h">{escape(heure)}</td><td class="a">{escape(nom)}</td>'
            f"<td>{style.texte(texte)}{f'<small>{escape(detail)}</small>' if detail else ''}</td></tr>")


def deroulement(info: dict, vues: int | None = None) -> str:
    """`vues` : le nombre d'étapes déjà à l'écran. Les suivantes entrent, les autres ne bougent pas."""
    plan, passages, lignes = info["etat"].get("plan"), Counter(), []
    for k, e in enumerate(info["etapes"]):
        nom = recit.NOMS.get(e["agent"], e["agent"])
        if e["type"] == "etape":
            passages[e["agent"]] += 1
        elif e["type"] == "retour":
            nom = f"Retour : {nom}"
        detail = [f"en {recit.duree(e['duree_s'])}"] if e["type"] == "etape" and (e["duree_s"] or 0) >= 0.05 else []
        if e["agent"] in recit.SANS_LLM:
            detail.append("calcul, sans modèle de langage")
        elif demandes := recit.appels(e):
            detail.append(demandes)
        neuve = vues is not None and k >= vues
        lignes.append(_ligne(e["type"] + " neuf" * neuve, recit.duree(e["a_s"]), nom, recit.raconter(e, plan, passages[e["agent"]]), ", ".join(detail), f"--i:{k - vues}" if neuve else ""))
    if a := info["actuelle"]:
        lignes.append(_ligne("actuel", "", recit.NOMS[a["agent"]], f"{recit.AU_TRAVAIL[a['agent']][0].upper()}{recit.AU_TRAVAIL[a['agent']][1:]}", f"depuis {recit.duree(a['depuis_s'])}",
                             f"--t:-{a['depuis_s'] % TOUR_S:.2f}s"))                   # la lumière continue là où elle était avant le nouveau dessin
    if info["situation"] == "attente":
        lignes.append(_ligne("actuel", "", recit.NOMS["approbation"], "Attend ta réponse", "approuver, corriger ou refuser"))
    lignes += [_ligne("futur", "", recit.NOMS[a], "") for a in recit.a_venir(info["etapes"], info["actuelle"], info["situation"])]
    return f'{style.titre("Déroulement")}<table class="t suivi"><tbody>{"".join(lignes)}</tbody></table>'


def _entete(info: dict) -> str:
    morceaux = [f"<strong>{SITUATIONS[info['situation']]}</strong>", f"<span>Durée de calcul : {recit.duree(info['duree_s'])}</span>"]
    options = info["etat"].get("options") or {}
    if options.get("sans_llm"):
        morceaux.append("<span>Sans modèle de langage</span>")
    elif options.get("hors_ligne"):
        morceaux.append("<span>Hors ligne : réponses déjà gardées seulement</span>")
    else:
        morceaux.append(f"<span>Requêtes au modèle de langage : {info['appels_llm']} sur {info['limite_llm']}</span>")
    return f'<h1 class="question">{escape(info["demande"])}</h1><p class="situation">{"".join(morceaux)}</p>'


# ---------------------------------------------------------------- les décisions

def _plan(plan: dict) -> str:
    c = charger_config()
    lignes = {"Régions": recit.liste([c["zones"][z]["nom"] for z in plan["zones"]]), "Sujets": recit.liste([recit.VARIABLES[v] for v in plan["variables"]]),
              "Périodes": recit.liste(plan["periodes"]), "Scénarios": recit.liste([recit.SCENARIOS[s] for s in plan["scenarios"]])}
    if plan["hypotheses"]:
        lignes["Choix faits"] = " ".join(plan["hypotheses"])
    return style.titre("Plan") + '<table class="t plan"><tbody>' + "".join(f"<tr><td>{k}</td><td>{style.texte(v[:1].upper() + v[1:])}</td></tr>" for k, v in lignes.items()) + "</tbody></table>"


def _modeles(selection: dict) -> str:
    html = style.titre("Modèles climatiques") + style.tableau(["Retenu", "Note", "Raison"], [(m["modele"], recit.decimal(m["score_cite"]), recit.en_clair(m["raison"])) for m in selection["retenus"]], (1,))
    autres = [(m["modele"], "remplaçant", recit.en_clair(m["raison"])) for m in selection["remplacants"]] + [(m["modele"], "écarté", recit.en_clair(m["raison"])) for m in selection["ecartes"]]
    return html + (f'<div style="height:.9rem"></div>{style.tableau(["Non retenu", "Rôle", "Raison"], autres)}' if autres else "")


def _methodes(choix: dict, scores: dict) -> str:
    html = style.titre("Méthode de correction")
    for v, c in choix.items():
        seuils = charger_config()["validation"]["seuils"][v]
        html += style.titre(f"{recit.VARIABLES[v].capitalize()} : {c['methode']}", 3)
        if lignes := scores.get(v):
            noms = [x["methode"] for x in lignes]
            html += style.tableau(["Méthode", "Note", f"Écart de signal ({UNITES_SIGNAL[v]})", "Barrières"],
                                  [(x["methode"], recit.decimal(x["global"]), recit.decimal(x["ecart_signal"]), "acceptée" if x["barrieres"] == "OK" else x["barrieres"]) for x in lignes],
                                  (1, 2), noms.index(c["methode"]) if c["methode"] in noms else None)
        html += f'<p class="note">Raison donnée par le Downscaler : « {escape(recit.en_clair(c["raison"]))} »</p>'
        html += (f'<p class="note">Une méthode est acceptée si sa note atteint {recit.decimal(seuils["competence_min"])} et si elle déforme le changement futur '
                 f'de {recit.decimal(seuils["ecart_signal_max"])} {UNITES_SIGNAL[v]} au plus{", entre autres règles" if v == "pr" else ""}.</p>')
    return html


def decisions(info: dict) -> list[str]:
    """Un bloc par décision : quand une décision arrive, les autres ne sont pas redessinées."""
    e, blocs = info["etat"], []
    if (plan := e.get("plan")) and not plan["hors_perimetre"]:
        blocs.append(_plan(plan))
    if e.get("alertes"):
        blocs.append(style.titre("Alertes") + "".join(style.avis(a) for a in recit.regrouper_alertes(e["alertes"])))
    if e.get("selection"):
        blocs.append(_modeles(e["selection"]))
    if e.get("choix_methodes"):
        blocs.append(_methodes(e["choix_methodes"], e.get("scores") or {}))
    return blocs


# ---------------------------------------------------------------- la page

def _contenu(info: dict) -> None:
    style.bloc(_entete(info))
    if info["message"] and info["situation"] not in ("en_cours", "attente"):
        style.bloc(style.avis(info["message"]))
    if info["situation"] in ("interrompue", "erreur"):
        style.bloc('<p class="note">Le travail déjà fait est gardé. La reprise repart de la dernière étape finie.</p>')
        st.button("Reprendre l'étude", type="primary", on_click=_reprendre, args=(info["id"],))
    if refus := st.session_state.get("refus"):
        style.bloc(style.avis(refus))
    if info["en_cours"] or not info["etat"].get("faits"):
        _travail(info)                                   # rien à explorer pour le moment
        return
    noms = ["Rapport", "Résultats", "Travail des agents"]
    a, b, c = st.tabs(noms, default=noms[0] if info["etat"].get("brouillon") else noms[2])
    with a:
        rapport.afficher(info)
    with b:
        resultats.afficher(info)
    with c:
        _travail(info)


def _travail(info: dict) -> None:
    cle, vues = f"vues_{info['id']}", None
    if info["en_cours"]:                                 # seulement en direct : une étude finie s'affiche d'un coup
        vues = st.session_state.get(cle, len(info["etapes"]))
        st.session_state[cle] = len(info["etapes"])
    if blocs := decisions(info):
        gauche, droite = st.columns([1, 1.05], gap="large")
        with gauche:
            style.bloc(deroulement(info, vues))
        with droite, st.container(key="decisions_vives" if info["en_cours"] else "decisions", gap=None):
            for html in blocs:
                style.bloc(html)
    else:
        style.bloc(deroulement(info, vues))


def _reprendre(identifiant: str) -> None:
    st.session_state.pop("refus", None)
    try:
        lanceur.continuer(identifiant)
    except (lanceur.LancementRefuse, ReponseImpossible) as e:
        st.session_state.refus = str(e)


@st.fragment(run_every=1.0)
def _vivant(identifiant: str) -> None:
    """Se redessine seul chaque seconde, sans rejouer le reste de la page."""
    try:
        info = lanceur.etat(identifiant)
    except ReponseImpossible:
        return                                           # mémoire occupée un instant : on relit à la seconde suivante
    if not info["en_cours"]:
        st.rerun()                                       # toute la page : le rafraîchissement s'arrête
    _contenu(info)


def afficher(identifiant: str) -> None:
    style.barre()
    try:
        info = lanceur.etat(identifiant)
    except ReponseImpossible as e:
        style.bloc(f'<h1 class="question">Étude introuvable</h1>{style.avis(str(e))}')
        return
    with st.container(key="page"):
        if info["en_cours"]:
            _vivant(identifiant)
        else:
            _contenu(info)

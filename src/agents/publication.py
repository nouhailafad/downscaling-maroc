"""Mise en page et publication. Deux nœuds de code, aucun modèle de langage.

    mise_en_page   fait le brouillon que l'humain va lire
    publier        après son accord seulement, fait le PDF validé, au contenu identique
"""
from __future__ import annotations

import datetime
from typing import TYPE_CHECKING

from src.agents.etat import Etat
from src.rapport.assemblage import contenu, empreinte
from src.rapport.cartes_du_rapport import dessiner
from src.rapport.pdf import creer_pdf

if TYPE_CHECKING:
    from src.agents.superviseur import Services

RAPPORT = "rapport.pdf"


def _cartes(etat: Etat, dossier) -> list[dict]:
    return [{"chemin": dossier / x["fichier"], "legende": x["legende"], "place": x.get("place", "temperature")} for x in (etat.get("pdf") or {}).get("cartes", []) if (dossier / x["fichier"]).exists()]


def mise_en_page(etat: Etat, services: Services) -> dict:
    """Le brouillon. Il est écrit AVANT la pause : le nœud de pause, lui, n'écrit jamais rien."""
    dossier, alertes, cartes = services.journal.chemin.parent, [], []
    dossier.mkdir(parents=True, exist_ok=True)
    try:
        cartes = dessiner(etat, dossier)
    except MemoryError:
        raise
    except Exception as e:                               # un rapport sans carte vaut mieux que pas de rapport
        alertes = [f"Figures absentes : {type(e).__name__}."]
    corrige = (etat.get("essais") or {}).get("humain", 0)
    nom = "brouillon_corrige.pdf" if corrige else "brouillon.pdf"
    c = contenu({**etat, "alertes": [*etat.get("alertes", []), *alertes]})
    pdf = {"cartes": cartes, "brouillon": nom, "empreinte": empreinte(c)}
    creer_pdf(c, dossier / nom, etat["id_execution"], cartes=_cartes({**etat, "pdf": pdf}, dossier))
    return {"pdf": pdf, "chemins": {"brouillon": nom}, "alertes": alertes}


def publier(etat: Etat, services: Services) -> dict:
    """Le PDF validé. Deux verrous : l'accord de l'humain, et un contenu identique à celui qu'il a lu."""
    if etat.get("decision_humaine") != "approuver":
        raise PermissionError("Publication refusée : aucun humain n'a approuvé ce rapport.")
    dossier, c = services.journal.chemin.parent, contenu(etat)
    if empreinte(c) != etat["pdf"]["empreinte"]:
        raise RuntimeError("Publication refusée : le contenu a changé depuis la lecture par l'humain.")
    quand = datetime.datetime.now().astimezone()
    validation = f"Validé le {quand:%d/%m/%Y à %H:%M} par {etat.get('valide_par') or 'un relecteur humain'}"
    creer_pdf(c, dossier / RAPPORT, etat["id_execution"], validation, _cartes(etat, dossier))
    return {"statut": "publie", "message": f"{validation}.", "chemins": {"rapport": RAPPORT}}

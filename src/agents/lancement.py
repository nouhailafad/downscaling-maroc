"""Démarrer, suivre et reprendre une exécution. Utilisé par scripts/lancer.py, puis par l'interface.

    demarrer(...)   nouvelle demande, jusqu'à la pause ou la fin
    reprendre(...)  après un arrêt du programme, ou pour donner la réponse de l'humain
    lire(...)       état actuel, sans rien lancer
"""
from __future__ import annotations

import datetime
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from langgraph.errors import GraphRecursionError
from langgraph.types import Command

from src.agents import collecteur, downscaler, redacteur, verificateur
from src.agents.etat import STATUTS_FINAUX, Etat
from src.agents.graphe import MEMOIRE, construire_graphe, ouvrir_memoire, reponses_possibles
from src.agents.regles import AGENTS_PAR_DEFAUT, SECOURS
from src.agents.superviseur import Services
from src.config import charger_config
from src.journal import Journal, chemin_trace
from src.llm.client import Budget, ClientLLM
from src.llm.fournisseur import FournisseurIndisponible, fournisseur_reel
from src.rapport.faits import noeud_faits

# Les vrais agents remplacent peu à peu les règles par défaut
AGENTS = {**AGENTS_PAR_DEFAUT, "collecteur": collecteur.collecter, "downscaler": downscaler.corriger, "faits": noeud_faits,
          "redacteur": redacteur.rediger, "verificateur": verificateur.verifier}

Suivi = Callable[[str, dict], None]                   # reçoit (nom du nœud, mise à jour)


class ReponseImpossible(ValueError):
    """L'exécution n'existe pas, est finie, ou n'attend pas cette réponse."""


@dataclass
class Situation:
    etat: Etat
    attend_humain: bool
    reponses: list[str]

    @property
    def finie(self) -> bool:
        return self.etat.get("statut") in STATUTS_FINAUX


def nouvel_identifiant() -> str:
    return f"{datetime.datetime.now():%Y%m%d_%H%M%S}_{secrets.token_hex(2)}"


def derniere(chemin_memoire: Path = MEMOIRE) -> str:
    """Identifiant de l'exécution modifiée le plus récemment."""
    if chemin_memoire.exists():
        with ouvrir_memoire(chemin_memoire) as memoire:
            for point in memoire.list(None, limit=1):           # le plus récent d'abord
                return point.config["configurable"]["thread_id"]
    raise ReponseImpossible("Aucune exécution enregistrée.")


def preparer_services(id_execution: str, sans_llm: bool, appels: int = 0, dossier: Path | None = None) -> tuple[Services, list[str]]:
    """Journal, budget déjà consommé, connexion au LLM. Sans clé, on continue avec les règles par défaut."""
    journal, budget = Journal(id_execution, dossier), Budget(charger_config()["limites"]["appels_llm"], appels)
    client, alertes = None, []
    if not sans_llm:
        try:
            client = ClientLLM(fournisseur_reel(), budget, journal=journal)
        except FournisseurIndisponible as e:
            alertes = [f"Modèle de langage indisponible, règles par défaut partout : {e}"]
            journal.ecrire("superviseur", "alerte", "", alertes[0])
    return Services(journal, dict(AGENTS), client, budget, dict(SECOURS)), alertes


def _config(id_execution: str) -> dict:
    return {"configurable": {"thread_id": id_execution}, "recursion_limit": charger_config()["limites"]["recursion_graphe"]}


def _situation(graphe, id_execution: str) -> Situation:
    s = graphe.get_state(_config(id_execution))
    if not s.values:
        raise ReponseImpossible(f"Exécution inconnue : « {id_execution} ».")
    attend = bool(s.interrupts)
    return Situation(s.values, attend, reponses_possibles(s.values) if attend else [])


def _avancer(services: Services, memoire, id_execution: str, entree, suivre: Suivi) -> Situation:
    graphe = construire_graphe(services, memoire)
    try:
        # durability="sync" : l'état est sur le disque AVANT que le nœud suivant démarre
        for morceau in graphe.stream(entree, _config(id_execution), stream_mode="updates", durability="sync"):
            for nom, maj in morceau.items():
                if not nom.startswith("__"):
                    suivre(nom, maj or {})
    except GraphRecursionError as e:
        services.journal.ecrire("superviseur", "alerte", "limite du graphe", str(e))
        raise
    return _situation(graphe, id_execution)


def lire(id_execution: str, chemin_memoire: Path = MEMOIRE) -> Situation:
    if not chemin_memoire.exists():
        raise ReponseImpossible("Aucune exécution enregistrée.")
    with ouvrir_memoire(chemin_memoire) as memoire:
        return _situation(construire_graphe(Services(None, {}), memoire), id_execution)


def demarrer(demande: str, *, id_execution: str | None = None, sans_llm: bool = False, modeles: list[str] | None = None,
             suivre: Suivi = lambda *_: None, services: Services | None = None, chemin_memoire: Path = MEMOIRE) -> Situation:
    id_execution = id_execution or nouvel_identifiant()
    chemin_trace(id_execution)                                          # refuse un identifiant bizarre
    inconnus = [m for m in modeles or [] if m not in charger_config()["modeles_candidats"]]
    if inconnus:
        raise ReponseImpossible(f"Modèles inconnus : {inconnus}. Possibles : {list(charger_config()['modeles_candidats'])}.")
    with ouvrir_memoire(chemin_memoire) as memoire:
        if memoire.get(_config(id_execution)) is not None:
            raise ReponseImpossible(f"L'exécution « {id_execution} » existe déjà. Reprends-la, ou choisis un autre nom.")
        alertes: list[str] = []
        if services is None:
            services, alertes = preparer_services(id_execution, sans_llm)
        services.journal.ecrire("humain", "decision", "demande", demande)
        depart = {"id_execution": id_execution, "demande": demande, "statut": "en_cours", "appels_llm": 0, "alertes": alertes,
                  "options": {"sans_llm": sans_llm, "modeles": list(dict.fromkeys(modeles or []))}}
        return _avancer(services, memoire, id_execution, depart, suivre)


def reprendre(id_execution: str, decision: str | None = None, commentaire: str = "", *, suivre: Suivi = lambda *_: None,
              services: Services | None = None, chemin_memoire: Path = MEMOIRE) -> Situation:
    """Sans décision : continue une exécution arrêtée. Avec : répond à la pause."""
    s = lire(id_execution, chemin_memoire)
    if s.finie:
        raise ReponseImpossible(f"Cette exécution est finie ({s.etat['statut']}).")
    if s.attend_humain and decision is None:
        return s
    if decision is not None and not s.attend_humain:
        raise ReponseImpossible("L'exécution n'attend pas de réponse. Reprends-la d'abord sans décision.")
    if decision is not None and decision not in s.reponses:
        raise ReponseImpossible(f"Réponse impossible : « {decision} ». Possibles : {', '.join(s.reponses)}.")
    if services is None:
        services, _ = preparer_services(id_execution, s.etat["options"]["sans_llm"], s.etat.get("appels_llm", 0))
    services.journal.ecrire("humain", "decision", "reprise", decision or "après un arrêt")
    entree = None if decision is None else Command(resume={"decision": decision, "commentaire": commentaire})
    with ouvrir_memoire(chemin_memoire) as memoire:
        return _avancer(services, memoire, id_execution, entree, suivre)

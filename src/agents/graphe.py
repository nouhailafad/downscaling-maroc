"""Le graphe LangGraph : les nœuds, les flèches et la mémoire.

    départ ─► superviseur ─► un agent ─► superviseur ─► un agent ─► ... ─► approbation (pause) ─► publication ─► fin

Chaque agent rend la main au Superviseur. Après chaque nœud, l'état est écrit dans un fichier SQLite :
si le programme s'arrête, on reprend au dernier nœud terminé, même depuis un autre programme.
"""
from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command, interrupt

from src.agents.etat import Etat
from src.agents.superviseur import FIN, Services, superviser
from src.config import RACINE, charger_config
from src.journal import masquer, valeurs_secretes

MEMOIRE = RACINE / "executions" / "memoire.sqlite"
AGENTS = ("collecteur", "downscaler", "faits", "evaluateur", "redacteur", "verificateur", "mise_en_page")
REPONSES = ("approuver", "corriger", "refuser")


@contextmanager
def ouvrir_memoire(chemin: Path = MEMOIRE) -> Iterator[SqliteSaver]:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    connexion = sqlite3.connect(chemin, check_same_thread=False)
    try:
        yield SqliteSaver(connexion)
    finally:
        connexion.close()                              # sinon Windows garde le fichier verrouillé


def _noeud_agent(nom: str, services: Services) -> Callable[[Etat], dict]:
    """Entoure un agent : une erreur devient une information pour le Superviseur, pas un arrêt brutal."""
    def noeud(etat: Etat) -> dict:
        debut = time.monotonic()
        try:
            maj = services.agents[nom](etat, services)
        except Exception as e:                          # tout sauf Ctrl+C : le Superviseur décidera
            texte = masquer(f"{e}", valeurs_secretes())[:1000]
            services.journal.ecrire(nom, "alerte", "échec du nœud", f"{type(e).__name__} : {texte}", duree_s=time.monotonic() - debut)
            maj = {"erreur": {"etape": nom, "type": type(e).__name__, "message": texte}}
        else:
            services.journal.ecrire(nom, "outil", "nœud terminé", {k: v for k, v in maj.items() if k != "alertes"}, duree_s=time.monotonic() - debut)
            for a in maj.get("alertes", []):
                services.journal.ecrire(nom, "alerte", "", a)
        return {**maj, "appels_llm": services.budget.utilises}
    return noeud


def _noeud_superviseur(services: Services) -> Callable[[Etat], Command]:
    def noeud(etat: Etat) -> Command:
        d = superviser(etat, services)
        services.journal.ecrire("superviseur", "boucle" if "essais" in d.maj else "decision", d.raison, f"→ {d.destination}")
        for a in d.maj.get("alertes", []):
            if a not in (etat.get("alertes") or []):
                services.journal.ecrire("superviseur", "alerte", "", a)
        return Command(goto=END if d.destination == FIN else d.destination, update={**d.maj, "appels_llm": services.budget.utilises})
    return noeud


def reponses_possibles(etat: Etat) -> list[str]:
    """« corriger » disparaît quand le nombre de retours est atteint."""
    faits = (etat.get("essais") or {}).get("humain", 0)
    return [r for r in REPONSES if r != "corriger" or faits < charger_config()["limites"]["corrections_humaines"]]


def _approbation(etat: Etat) -> dict:
    """Pause. À la reprise, ce nœud est rejoué DEPUIS SON DÉBUT : il ne doit donc rien écrire, même pas dans le journal."""
    reponse = interrupt({"question": "Que fais-tu de ce rapport ?", "reponses": reponses_possibles(etat)})
    return {"decision_humaine": reponse["decision"], "commentaire_humain": reponse.get("commentaire", ""),
            "valide_par": reponse.get("par", ""), "statut": "en_cours"}


def construire_graphe(services: Services, memoire: BaseCheckpointSaver | None) -> CompiledStateGraph:
    g = StateGraph(Etat)
    g.add_node("superviseur", _noeud_superviseur(services), destinations=(*AGENTS, "approbation", "publication", END))
    g.add_edge(START, "superviseur")
    for nom in AGENTS:
        g.add_node(nom, _noeud_agent(nom, services))
        g.add_edge(nom, "superviseur")
    g.add_node("approbation", _approbation)
    g.add_edge("approbation", "superviseur")
    g.add_node("publication", _noeud_agent("publication", services))
    g.add_edge("publication", "superviseur")
    return g.compile(checkpointer=memoire)

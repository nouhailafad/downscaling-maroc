"""Fournisseurs sans réseau, pour les tests et pour le mode hors ligne.

FauxFournisseur        : joue une liste de réponses écrites à la main
EnregistrerFournisseur : garde les vraies réponses dans un dossier
RejouerFournisseur     : relit ces réponses, sans réseau et sans clé
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from pathlib import Path

from src.journal import masquer, valeurs_secretes
from src.llm.fournisseur import FournisseurIndisponible, Reponse, _rien


def nom_enregistrement(agent: str, utilisateur: str) -> str:
    """Un fichier par question. Le prompt système n'entre pas dans le nom : on peut l'améliorer sans tout refaire."""
    texte = " ".join(utilisateur.split())
    return f"{agent or 'sans_agent'}_{hashlib.sha256(texte.encode()).hexdigest()[:12]}.json"


class FauxFournisseur:
    """Chaque élément est un texte, une Reponse, ou une exception à lever."""

    def __init__(self, reponses: list[str | Reponse | Exception]):
        self.modeles = ["faux"]
        self.recus: list[str] = []           # messages reçus, pour les vérifier dans les tests
        self._reponses = list(reponses)

    def completer(self, systeme: str, utilisateur: str, temperature: float = 0.2, *, agent: str = "",
                  avant_requete: Callable[[], None] = _rien, **options) -> Reponse:
        avant_requete()
        self.recus.append(utilisateur)
        if not self._reponses:
            raise AssertionError("Le test a prévu moins de réponses que d'appels.")
        r = self._reponses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r if isinstance(r, Reponse) else Reponse(r, 10, "faux")


class EnregistrerFournisseur:
    """Entoure le vrai fournisseur et garde chaque réponse. Les clés sont masquées."""

    def __init__(self, fournisseur, dossier: Path):
        self.fournisseur, self.dossier = fournisseur, dossier
        self.modeles = fournisseur.modeles
        self.ecrits: list[Path] = []

    def completer(self, systeme: str, utilisateur: str, temperature: float = 0.2, *, agent: str = "", **options) -> Reponse:
        r = self.fournisseur.completer(systeme, utilisateur, temperature, agent=agent, **options)
        self.dossier.mkdir(parents=True, exist_ok=True)
        chemin = self.dossier / nom_enregistrement(agent, utilisateur)
        contenu = {"agent": agent, "modele": r.modele, "tokens": r.tokens, "utilisateur": utilisateur, "reponse": r.texte}
        chemin.write_text(masquer(json.dumps(contenu, ensure_ascii=False, indent=1), valeurs_secretes()), encoding="utf-8")
        self.ecrits.append(chemin)
        return r


class RejouerFournisseur:
    """Relit les réponses enregistrées. Ne consomme aucune requête du budget."""

    def __init__(self, dossier: Path):
        self.dossier = dossier
        self.modeles = ["rejeu"]

    def completer(self, systeme: str, utilisateur: str, temperature: float = 0.2, *, agent: str = "", **options) -> Reponse:
        chemin = self.dossier / nom_enregistrement(agent, utilisateur)
        if not chemin.exists():
            raise FournisseurIndisponible(f"Aucune réponse enregistrée pour cette question de l'agent « {agent} ».")
        d = json.loads(chemin.read_text(encoding="utf-8"))
        return Reponse(d["reponse"], d["tokens"], d["modele"])

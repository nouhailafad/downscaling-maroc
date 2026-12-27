"""Client LLM : un appel renvoie toujours un objet valide, ou une erreur que l'agent sait traiter.

Déroulé : cache → budget → appel → lecture du JSON → contrat → une seule correction → objet.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from src.config import RACINE, charger_config
from src.journal import Journal
from src.llm.fournisseur import FournisseurIndisponible, Reponse

T = TypeVar("T", bound=BaseModel)
DOSSIER_CACHE = RACINE / "executions" / "cache_llm"
REPONSES_LIVREES = RACINE / "donnees_demo" / "reponses"              # les réponses aux trois exemples, livrées avec le code


class BudgetEpuise(RuntimeError):
    """Le nombre maximal de requêtes de cette exécution est atteint."""

    raison = "budget de requêtes épuisé"


class SortieInvalide(ValueError):
    """La réponse ne respecte pas le contrat, même après une demande de correction."""

    raison = "réponse invalide deux fois"


# Les trois cas où un agent applique sa règle par défaut
ERREURS_LLM = (BudgetEpuise, SortieInvalide, FournisseurIndisponible)


class Budget:
    """Compte les vraies requêtes. Une réponse lue dans le cache ne coûte rien."""

    def __init__(self, maximum: int, utilises: int = 0):
        self.maximum = maximum
        self.utilises = utilises
        self._verrou = threading.Lock()

    def consommer(self) -> None:
        with self._verrou:
            if self.utilises >= self.maximum:
                raise BudgetEpuise(f"Budget de {self.maximum} requêtes épuisé pour cette exécution.")
            self.utilises += 1

    def rendre(self) -> None:
        """La requête n'est jamais partie : elle ne compte pas."""
        with self._verrou:
            self.utilises -= 1


class FournisseurTexte(Protocol):
    """Ce que le client attend d'un fournisseur, vrai ou faux."""

    modeles: list[str]

    def completer(self, systeme: str, utilisateur: str, temperature: float = ..., *, agent: str = ...,
                  avant_requete=..., requete_perdue=..., signaler=...) -> Reponse: ...


def extraire_json(texte: str) -> dict:
    """Trouve l'objet JSON dans la réponse, même entouré de texte ou de ```."""
    debut = re.search(r'\{\s*["}]', texte)
    if not debut:
        raise ValueError("La réponse est vide." if not texte.strip() else "La réponse ne contient aucun objet JSON.")
    try:
        objet, _ = json.JSONDecoder(strict=False).raw_decode(texte, debut.start())
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON incomplet ou mal écrit : {e.msg}, ligne {e.lineno}, colonne {e.colno}.") from e
    return objet


def expliquer(erreur: ValueError) -> str:
    """Liste courte des erreurs : assez précise pour que le modèle de langage se corrige."""
    if not isinstance(erreur, ValidationError):
        return f"- {erreur}"
    lignes = []
    for e in erreur.errors(include_url=False)[:10]:
        champ = ".".join(str(p) for p in e["loc"]) or "ensemble"
        lignes.append(f"- {champ} : {e['msg'].removeprefix('Value error, ')}")
    return "\n".join(lignes)


class ClientLLM:
    def __init__(self, fournisseur: FournisseurTexte, budget: Budget, dossier_cache: Path | None = DOSSIER_CACHE,
                 journal: Journal | None = None, dossier_livre: Path | None = None):
        self.fournisseur = fournisseur
        self.budget = budget
        self.dossier_cache = dossier_cache          # None : pas de cache
        self.dossier_livre = dossier_livre          # lu en second, jamais écrit
        self.journal = journal

    def appeler(self, agent: str, systeme: str, utilisateur: str, schema: type[T], temperature: float | None = None) -> T:
        """Renvoie un objet du contrat `schema`.

        Exceptions possibles : BudgetEpuise, SortieInvalide, FournisseurIndisponible (voir ERREURS_LLM).
        """
        temperature = charger_config()["llm"]["temperature"] if temperature is None else temperature
        chemin = self._chemin_cache(systeme, utilisateur, schema, temperature)
        objet = self._lire_cache(chemin, schema)
        if objet is None and chemin is not None and self.dossier_livre is not None:
            objet = self._lire_cache(self.dossier_livre / chemin.name, schema)
        if objet is not None:
            self._noter(agent, "llm", utilisateur, objet, duree_s=0.0, tokens=0, cache=True)
            return objet

        message = utilisateur
        for essai in (1, 2):
            debut = time.monotonic()
            try:
                r = self.fournisseur.completer(systeme, message, temperature, agent=agent, avant_requete=self.budget.consommer,
                                               requete_perdue=self.budget.rendre,
                                               signaler=lambda m: self._noter(agent, "alerte", "fournisseur", m))
            except (BudgetEpuise, FournisseurIndisponible) as e:
                self._noter(agent, "alerte", utilisateur, f"{type(e).__name__} : {e}")
                raise
            duree = time.monotonic() - debut
            try:
                brut = extraire_json(r.texte)
                objet = schema.model_validate(brut)
            except ValueError as e:                               # ValidationError est aussi une ValueError
                erreurs = expliquer(e)
                self._noter(agent, "llm", message, r.texte, duree_s=duree, tokens=r.tokens, cache=False)
                if essai == 2:
                    self._noter(agent, "alerte", "contrat", f"Réponse encore invalide après correction :\n{erreurs}")
                    raise SortieInvalide(f"Réponse invalide pour {schema.__name__} :\n{erreurs}") from e
                self._noter(agent, "boucle", "contrat", f"Réponse invalide, correction demandée :\n{erreurs}")
                message = (f"{utilisateur}\n\nTa réponse précédente a été refusée :\n<donnees>\n{r.texte[:6000]}\n</donnees>\n"
                           f"Erreurs à corriger :\n{erreurs}\nRenvoie l'objet JSON complet et corrigé.")
                continue
            self._noter(agent, "llm", message, objet, duree_s=duree, tokens=r.tokens, cache=False)
            self._ecrire_cache(chemin, agent, r.modele, brut)
            return objet
        raise AssertionError("impossible")

    # ------------------------------------------------------------ cache

    def _chemin_cache(self, systeme: str, utilisateur: str, schema: type[BaseModel], temperature: float) -> Path | None:
        """Tout ce qui change la réponse entre dans la clé : modèle, température, prompts, contrat."""
        if self.dossier_cache is None:
            return None
        parties = [self.fournisseur.modeles, temperature, systeme, utilisateur, schema.__name__, schema.model_json_schema()]
        cle = hashlib.sha256(json.dumps(parties, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:32]
        return self.dossier_cache / f"{cle}.json"

    @staticmethod
    def _lire_cache(chemin: Path | None, schema: type[T]) -> T | None:
        """Une entrée abîmée, ou refusée par le contrat actuel, est ignorée : on refait l'appel."""
        if chemin is None or not chemin.exists():
            return None
        try:
            return schema.model_validate(json.loads(chemin.read_text(encoding="utf-8"))["reponse"])
        except (ValueError, KeyError, TypeError):
            return None

    @staticmethod
    def _ecrire_cache(chemin: Path | None, agent: str, modele: str, brut: dict) -> None:
        if chemin is None:
            return
        chemin.parent.mkdir(parents=True, exist_ok=True)
        contenu = {"agent": agent, "modele": modele, "date": datetime.date.today().isoformat(), "reponse": brut}
        provisoire = chemin.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        provisoire.write_text(json.dumps(contenu, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(provisoire, chemin)

    def _noter(self, agent: str, type_: str, entree, sortie, **mesures) -> None:
        if self.journal is not None:
            self.journal.ecrire(agent, type_, entree, sortie, **mesures)

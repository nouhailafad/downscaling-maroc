"""Journal d'une exécution : tout ce que font les agents, une ligne JSON par événement.

Fichier : executions/{id_execution}/trace.jsonl
On le relit avec `python scripts/lire_trace.py`.
"""
from __future__ import annotations

import datetime
import json
import re
import threading
import warnings
from pathlib import Path
from typing import Any

from src.config import RACINE

TYPES = ("llm", "outil", "decision", "boucle", "alerte")
LONGUEUR_MAX = 20_000          # par texte : une trace reste lisible et légère

_IDENTIFIANT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")
_CLE = re.compile(r"AIza[\w-]{20,}|AQ\.[\w-]{20,}|sk-[\w-]{20,}|gsk_\w{20,}|gh[pousr]_\w{20,}")
_VERROU = threading.Lock()     # un seul verrou : deux journaux peuvent viser le même fichier


def valeurs_secretes(fichier_env: Path | None = None) -> list[str]:
    """Valeurs du fichier .env, pour pouvoir les masquer. Elles ne sont jamais affichées."""
    fichier_env = fichier_env or RACINE / ".env"
    if not fichier_env.exists():
        return []
    from dotenv import dotenv_values

    return [v for v in dotenv_values(fichier_env).values() if v and len(v) >= 8]


def masquer(texte: str, secrets: list[str]) -> str:
    """Remplace toute clé connue, ou qui ressemble à une clé."""
    for s in sorted(secrets, key=len, reverse=True):
        texte = texte.replace(s, "[MASQUÉ]")
    return _CLE.sub("[MASQUÉ]", texte)


def chemin_trace(id_execution: str, dossier: Path | None = None) -> Path:
    """Chemin de la trace. Un identifiant bizarre (« ../x ») est refusé."""
    if not _IDENTIFIANT.fullmatch(id_execution):
        raise ValueError(f"Identifiant d'exécution invalide : « {id_execution} ». Lettres, chiffres, - et _ seulement.")
    return (dossier or RACINE / "executions") / id_execution / "trace.jsonl"


class Journal:
    """Écrit la trace d'une exécution. Chaque ligne est sur le disque avant le retour de `ecrire`."""

    def __init__(self, id_execution: str, dossier: Path | None = None):
        self.id_execution = id_execution
        self.chemin = chemin_trace(id_execution, dossier)
        self._secrets = valeurs_secretes()
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self._reparer_fin()

    def ecrire(self, agent: str, type_: str, entree: Any = "", sortie: Any = "", duree_s: float | None = None,
               tokens: int | None = None, cache: bool | None = None) -> None:
        """Ajoute un événement. `entree` et `sortie` : texte, dictionnaire, liste ou contrat pydantic."""
        if type_ not in TYPES:
            raise ValueError(f"Type d'événement inconnu : « {type_} ». Types permis : {', '.join(TYPES)}.")
        evenement = {
            "heure": datetime.datetime.now().astimezone().isoformat(timespec="milliseconds"),
            "agent": agent,
            "type": type_,
            "entree": self._preparer(entree),
            "sortie": self._preparer(sortie),
            "duree_s": None if duree_s is None else round(float(duree_s), 3),
            "tokens": tokens,
            "cache": cache,
        }
        ligne = json.dumps(evenement, ensure_ascii=False, default=str) + "\n"
        with _VERROU, open(self.chemin, "a", encoding="utf-8", newline="\n") as f:
            f.write(ligne)

    def _preparer(self, valeur: Any) -> Any:
        """Masque les clés et raccourcit les textes, aussi à l'intérieur des listes et dictionnaires."""
        if hasattr(valeur, "model_dump"):
            valeur = valeur.model_dump()
        if isinstance(valeur, dict):
            return {self._preparer(str(k)): self._preparer(v) for k, v in valeur.items()}
        if isinstance(valeur, (list, tuple, set)):
            return [self._preparer(v) for v in valeur]
        if valeur is None or isinstance(valeur, (bool, int, float)):
            return valeur
        texte = masquer(str(valeur), self._secrets)         # masquer AVANT de couper : pas de moitié de clé
        coupe = len(texte) - LONGUEUR_MAX
        return texte if coupe <= 0 else f"{texte[:LONGUEUR_MAX]}... ({coupe} caractères coupés)"

    def _reparer_fin(self) -> None:
        """Après un arrêt brutal, isole la ligne coupée : la suivante ne sera pas collée à elle."""
        with _VERROU:
            if self.chemin.exists() and self.chemin.stat().st_size:
                with open(self.chemin, "rb+") as f:
                    f.seek(-1, 2)
                    if f.read(1) != b"\n":
                        f.seek(0, 2)
                        f.write(b"\n")


def lire_trace(id_execution: str, dossier: Path | None = None) -> list[dict]:
    """Relit une trace. Une ligne illisible (programme arrêté en pleine écriture) est ignorée, avec un avertissement."""
    chemin = chemin_trace(id_execution, dossier)
    if not chemin.exists():
        raise FileNotFoundError(f"Aucune trace pour l'exécution « {id_execution} » : {chemin}")
    evenements = []
    for n, ligne in enumerate(chemin.read_bytes().split(b"\n"), 1):
        if not ligne.strip():
            continue
        try:
            evenements.append(json.loads(ligne.decode("utf-8")))
        except ValueError:                                  # JSON incomplet ou accent coupé en deux
            warnings.warn(f"{chemin.name}, ligne {n} : illisible, ignorée.", stacklevel=2)
    return evenements

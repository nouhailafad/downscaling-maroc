"""Chargement des prompts : un fichier Markdown par prompt."""
from __future__ import annotations

import re
from pathlib import Path

DOSSIER = Path(__file__).parent
# {nom} est une variable ; {{F012}} est une étiquette de fait ; les accolades du JSON restent intactes
_VARIABLE = re.compile(r"(?<!\{)\{([a-z][a-z0-9_]*)\}(?!\})")


def variables(nom: str) -> set[str]:
    """Variables attendues par un prompt."""
    return set(_VARIABLE.findall((DOSSIER / f"{nom}.md").read_text(encoding="utf-8")))


def remplir(nom: str, **valeurs: object) -> str:
    """Remplit un prompt. Une variable oubliée ou inconnue lève une erreur."""
    attendues = variables(nom)
    if attendues != set(valeurs):
        raise ValueError(f"Prompt « {nom} » : manquantes {sorted(attendues - set(valeurs))}, "
                         f"inconnues {sorted(set(valeurs) - attendues)}.")
    texte = (DOSSIER / f"{nom}.md").read_text(encoding="utf-8").strip()
    return _VARIABLE.sub(lambda m: str(valeurs[m.group(1)]), texte)


def systeme(nom: str, **valeurs: object) -> str:
    """Prompt système d'un agent, précédé des règles communes."""
    return remplir("commun") + "\n\n" + remplir(f"{nom}_systeme", **valeurs)

"""Contrôles partagés par les agents : un nombre écrit par le modèle de langage doit exister dans ses données."""
from __future__ import annotations

import re
from collections.abc import Iterable

TOLERANCE = 0.0051                                      # un score cité avec deux décimales est exact
_NOMBRE = r"\d+(?:[.,]\d+)?"


def nombres_du_texte(texte: str) -> list[float]:
    return [float(n.replace(",", ".")) for n in re.findall(_NOMBRE, str(texte))]


def nombres_absents(texte: str, vrais: Iterable[float], noms: Iterable[str] = ()) -> list[str]:
    """Nombres du texte qui ne sont pas dans `vrais`. Les chiffres d'un nom de modèle ou d'indicateur sont ignorés."""
    for nom in sorted(noms, key=len, reverse=True):
        texte = re.sub(rf"(?<![\w-]){re.escape(nom)}(?![\w-])", " ", texte)
    vrais = list(vrais)
    return [n for n in re.findall(rf"(?<![\w.,-]){_NOMBRE}(?!\w)", texte)
            if not any(abs(float(n.replace(",", ".")) - v) <= TOLERANCE for v in vrais)]

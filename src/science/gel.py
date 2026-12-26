"""Le gel du protocole : les règles sont fixées avant les résultats finaux, et ne changent plus.

Ajuster un seuil après avoir vu le futur, ce serait choisir ses résultats. L'empreinte rend un changement visible.
"""
from __future__ import annotations

import hashlib
import json

from src.config import charger_config

# Tout ce qui peut changer un choix ou un nombre
PARTIES = ("zones", "periodes", "scenarios", "variables", "indicateurs_par_variable", "downscaling", "notation", "validation", "nombre_modeles_retenus", "nombre_remplacants")


class ProtocoleModifie(RuntimeError):
    pass


def empreinte_protocole() -> str:
    c = charger_config()
    return hashlib.sha256(json.dumps({p: c[p] for p in PARTIES}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def verifier_gel() -> str:
    """L'empreinte, si elle est celle du gel. Sinon, une erreur qui dit quoi faire."""
    gel, actuelle = charger_config()["protocole_gele"], empreinte_protocole()
    if actuelle != gel["empreinte"]:
        raise ProtocoleModifie(f"Le protocole a changé depuis le {gel['date']} : empreinte {actuelle} au lieu de {gel['empreinte']}. "
                               f"Remets config.yaml comme avant. Un vrai changement demande une date, une raison dans DECISIONS.md, et tout recalculer.")
    return actuelle

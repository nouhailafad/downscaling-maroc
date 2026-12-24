"""Appel brut au fournisseur de LLM, avec attentes et modèle de secours.

Idée reprise du premier notebook (`_appel_llm`) : passer au modèle suivant quand un modèle
est surchargé, l'oublier quand il n'existe plus, attendre avant de recommencer.
Le cache, le budget et la validation pydantic sont ajoutés par-dessus à l'étape 1.3.
"""
from __future__ import annotations

import os
import time
from collections.abc import Callable

from src.config import RACINE, charger_config

ATTENTES_S = (5, 15, 45)


class FournisseurIndisponible(RuntimeError):
    """Aucun modèle n'a répondu après toutes les attentes."""


def _code_erreur(erreur: Exception) -> int | None:
    code = getattr(erreur, "status_code", None) or getattr(erreur, "code", None)
    return code if isinstance(code, int) else None


def _est_passagere(erreur: Exception) -> bool:
    code = _code_erreur(erreur)
    if code is not None:
        return code == 429 or code >= 500
    return isinstance(erreur, (TimeoutError, ConnectionError)) or type(erreur).__name__ in (
        "APITimeoutError", "APIConnectionError")


class Fournisseur:
    """Un seul fichier du projet parle au réseau : celui-ci."""

    def __init__(self, modeles: list[str], envoyer: Callable[[str, list[dict], float], str],
                 attendre: Callable[[float], None] = time.sleep):
        if not modeles:
            raise ValueError("Donne au moins un nom de modèle.")
        self.modeles = list(dict.fromkeys(modeles))
        self._envoyer = envoyer
        self._attendre = attendre

    def completer(self, systeme: str, utilisateur: str, temperature: float = 0.2) -> str:
        """Renvoie le texte brut de la réponse (du JSON, à valider par l'appelant)."""
        messages = [{"role": "system", "content": systeme}, {"role": "user", "content": utilisateur}]
        derniere = None
        for pause in (*ATTENTES_S, None):
            for modele in list(self.modeles):
                try:
                    return self._envoyer(modele, messages, temperature)
                except Exception as erreur:
                    derniere = erreur
                    if _code_erreur(erreur) == 404:
                        self.modeles.remove(modele)
                    elif not _est_passagere(erreur):
                        raise                       # clé fausse, requête invalide : inutile d'insister
            if not self.modeles:
                raise FournisseurIndisponible("Aucun des modèles de config.yaml n'existe chez le fournisseur.")
            if pause is not None:
                self._attendre(pause)
        raise FournisseurIndisponible(f"Le fournisseur ne répond pas : {type(derniere).__name__}.")


def fournisseur_reel() -> Fournisseur:
    """Construit le fournisseur décrit dans config.yaml, avec la clé du fichier .env."""
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv(RACINE / ".env")
    c = charger_config()["llm"]
    cle = os.environ.get(c["variable_cle"], "")
    if not cle:
        raise RuntimeError(f"La clé {c['variable_cle']} est vide dans le fichier .env.")
    client = OpenAI(base_url=c["base_url"], api_key=cle, timeout=c["delai_s"], max_retries=0)

    def envoyer(modele: str, messages: list[dict], temperature: float) -> str:
        r = client.chat.completions.create(model=modele, messages=messages, temperature=temperature,
                                           response_format={"type": "json_object"})
        return r.choices[0].message.content or ""

    return Fournisseur([c["modele"], *c["modeles_secours"]], envoyer)

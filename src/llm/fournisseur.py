"""Appel brut au fournisseur de LLM : rythme, attentes, modèle de secours, erreurs claires.

Un seul fichier du projet parle au réseau : celui-ci. Le cache, le budget et la validation
sont dans client.py.
"""
from __future__ import annotations

import os
import re
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from src.config import RACINE, charger_config

ATTENTES_S = (5, 15, 45)                  # fournisseur surchargé
ATTENTES_RESEAU_S = (2, 4, 8, 15, 30)     # connexion coupée : la demande n'est jamais partie
DELAI_CONNEXION_S = 10
ATTENTE_MAX_S = 65


class FournisseurIndisponible(RuntimeError):
    """Aucun modèle n'a répondu. L'agent applique alors sa règle par défaut."""

    raison = "service injoignable"                       # ce que lit l'utilisateur, dans les alertes


class QuotaDuJourEpuise(FournisseurIndisponible):
    """Limite quotidienne atteinte : attendre quelques secondes ne sert à rien."""

    raison = "limite de requêtes du jour atteinte"


class CleRefusee(FournisseurIndisponible):
    """Clé absente, fausse ou sans autorisation."""

    raison = "clé refusée"


class HorsLigne(FournisseurIndisponible):
    """Mode hors ligne, et la réponse n'a jamais été gardée."""

    raison = "hors ligne, réponse jamais gardée"


@dataclass(frozen=True)
class Reponse:
    """Texte brut du modèle, avec son coût."""

    texte: str
    tokens: int | None = None
    modele: str = ""


def _rien(*_: object) -> None:
    pass


def _code_erreur(erreur: Exception) -> int | None:
    code = getattr(erreur, "status_code", None) or getattr(erreur, "code", None)
    return code if isinstance(code, int) else None


def _texte_erreur(erreur: Exception) -> str:
    """Message complet. Gemini met les détails dans une liste, que la bibliothèque openai n'affiche pas."""
    return f"{erreur} {getattr(erreur, 'body', '') or ''}"


def _est_passagere(erreur: Exception) -> bool:
    code = _code_erreur(erreur)
    if code is not None:
        return code == 429 or code >= 500
    return isinstance(erreur, (TimeoutError, ConnectionError)) or type(erreur).__name__ in (
        "APITimeoutError", "APIConnectionError")


def _est_coupure_reseau(erreur: Exception) -> bool:
    """La demande n'a pas atteint le fournisseur : elle ne compte ni dans le budget ni dans le rythme."""
    if _code_erreur(erreur) is not None:
        return False
    if isinstance(erreur, ConnectionError) or type(erreur).__name__ == "APIConnectionError":
        return True
    return type(erreur.__cause__).__name__ == "ConnectTimeout"


def _cause_reseau(erreur: Exception) -> str:
    """La vraie cause est cachée au fond de la chaîne d'erreurs : « getaddrinfo failed », « timed out »..."""
    while (suivante := erreur.__cause__ or erreur.__context__) is not None:
        erreur = suivante
    return f"{type(erreur).__name__} : {erreur}"[:200]


def _cle_refusee(erreur: Exception) -> bool:
    """Gemini répond parfois 400, et non 401, quand la clé est fausse."""
    return _code_erreur(erreur) in (401, 403) or (_code_erreur(erreur) == 400 and "api key" in _texte_erreur(erreur).lower())


def _quota_du_jour(erreur: Exception) -> bool:
    return _code_erreur(erreur) == 429 and bool(re.search(r"per[\s_-]?day", _texte_erreur(erreur), re.I))


def _delai_conseille(erreur: Exception) -> float:
    """Le fournisseur indique parfois combien de temps attendre : « retryDelay: 27s »."""
    trouve = re.search(r"(?:retryDelay\W+|retry in\s+)(\d+(?:\.\d+)?)\s*s", _texte_erreur(erreur), re.I)
    return min(float(trouve[1]) + 1, ATTENTE_MAX_S) if trouve else 0.0


class Fournisseur:
    """Envoie une demande, en respectant la limite par minute."""

    def __init__(self, modeles: list[str], envoyer: Callable[[str, list[dict], float], Reponse | str],
                 attendre: Callable[[float], None] = time.sleep, par_minute: int | None = None,
                 horloge: Callable[[], float] = time.monotonic):
        if not modeles:
            raise ValueError("Donne au moins un nom de modèle.")
        self.modeles = list(dict.fromkeys(modeles))
        self._disponibles = list(self.modeles)
        self._envoyer = envoyer
        self._attendre = attendre
        self._par_minute = par_minute
        self._horloge = horloge
        self._departs: deque[float] = deque()
        self._retrait: Exception | None = None      # pourquoi le dernier modèle a été retiré
        self._muet = False                          # disjoncteur : toutes les attentes ont déjà été faites pour rien

    def completer(self, systeme: str, utilisateur: str, temperature: float = 0.2, *, agent: str = "",
                  avant_requete: Callable[[], None] = _rien,
                  requete_perdue: Callable[[], None] = _rien, signaler: Callable[[str], None] = _rien) -> Reponse:
        """Renvoie la réponse brute (du JSON, à valider par l'appelant).

        avant_requete  : appelé avant CHAQUE requête, pour le budget
        requete_perdue : appelé si la connexion a échoué avant l'envoi : le budget est rendu
        signaler       : reçoit un message quand il faut attendre ou changer de modèle

        Après une série d'attentes sans résultat, les demandes suivantes font un seul essai, sans attendre.
        Une réponse suffit pour revenir au fonctionnement normal.
        """
        messages = [{"role": "system", "content": systeme}, {"role": "user", "content": utilisateur}]
        derniere: Exception | None = None
        attentes, attentes_reseau = (iter(()), iter(())) if self._muet else (iter(ATTENTES_S), iter(ATTENTES_RESEAU_S))
        while True:
            conseil, coupure = 0.0, False
            for modele in list(self._disponibles):
                self._respecter_le_rythme(signaler)
                avant_requete()
                try:
                    r = self._envoyer(modele, messages, temperature)
                    self._muet = False
                    return r if isinstance(r, Reponse) else Reponse(r, None, modele)
                except Exception as erreur:
                    if _code_erreur(erreur) is None and not _est_passagere(erreur):
                        raise                       # erreur de notre programme : ne pas la cacher
                    derniere = erreur
                    if _est_coupure_reseau(erreur):
                        requete_perdue()
                        if self._par_minute:
                            self._departs.pop()
                        coupure = True
                        break                       # changer de modèle ne réparera pas Internet
                    if _cle_refusee(erreur):
                        raise CleRefusee("Le fournisseur refuse la clé. Vérifie le fichier .env et les droits de la clé.") from erreur
                    if _code_erreur(erreur) == 404 or _quota_du_jour(erreur):
                        motif = "n'existe pas chez le fournisseur" if _code_erreur(erreur) == 404 else "a atteint sa limite du jour"
                        signaler(f"Le modèle {modele} {motif}.")
                        self._disponibles.remove(modele)
                        self._retrait = erreur
                    elif not _est_passagere(erreur):
                        raise FournisseurIndisponible(f"Demande refusée par le fournisseur : {_texte_erreur(erreur)[:300]}") from erreur
                    conseil = max(conseil, _delai_conseille(erreur))
            if not self._disponibles:
                if self._retrait is not None and _quota_du_jour(self._retrait):
                    raise QuotaDuJourEpuise("La limite de requêtes du jour est atteinte. Elle est remise à zéro chaque jour.") from self._retrait
                raise FournisseurIndisponible("Aucun des modèles de config.yaml n'existe chez le fournisseur. "
                                              "Liste : python scripts/tester_llm.py --modeles") from self._retrait
            pause = next(attentes_reseau if coupure else attentes, None)
            self._muet = pause is None
            if coupure:
                cause = _cause_reseau(derniere)
                if pause is None:
                    raise FournisseurIndisponible(f"Pas de connexion vers le fournisseur. Vérifie Internet. Cause : {cause}") from derniere
                signaler(f"Connexion coupée, nouvel essai dans {pause} s. Cause : {cause}")
            else:
                if pause is None:
                    raise FournisseurIndisponible(f"Le fournisseur ne répond pas : {_code_erreur(derniere) or type(derniere).__name__}.") from derniere
                pause = max(pause, conseil)
                signaler(f"Fournisseur occupé ({_code_erreur(derniere) or type(derniere).__name__}), attente de {pause:.0f} s.")
            self._attendre(pause)

    def _respecter_le_rythme(self, signaler: Callable[[str], None]) -> None:
        """Jamais plus de `par_minute` départs sur 60 secondes : mieux vaut attendre que recevoir une erreur 429."""
        if not self._par_minute:
            return
        maintenant = self._horloge()
        while self._departs and maintenant - self._departs[0] >= 60:
            self._departs.popleft()
        if len(self._departs) >= self._par_minute:
            duree = 61 - (maintenant - self._departs[0])
            signaler(f"Limite de {self._par_minute} requêtes par minute : attente de {duree:.0f} s.")
            self._attendre(duree)
            self._departs.popleft()
        self._departs.append(self._horloge())


def _client_openai():
    from dotenv import load_dotenv
    from openai import OpenAI, Timeout

    load_dotenv(RACINE / ".env")
    c = charger_config()["llm"]
    cle = os.environ.get(c["variable_cle"], "").strip()
    if not cle:
        raise CleRefusee(f"La clé {c['variable_cle']} est vide dans le fichier .env.")
    return OpenAI(base_url=c["base_url"], api_key=cle, max_retries=0,
                  timeout=Timeout(c["delai_s"], connect=DELAI_CONNEXION_S))


def lister_modeles() -> list[str]:
    """Modèles autorisés par la clé."""
    return sorted(m.id.removeprefix("models/") for m in _client_openai().models.list())


class FournisseurHorsLigne:
    """Aucun réseau et aucune clé : seules les réponses déjà gardées peuvent servir.

    Le client cherche d'abord dans le cache. S'il arrive ici, la question est donc nouvelle.
    Les noms des modèles sont ceux du vrai fournisseur, car ils entrent dans la clé du cache.
    """

    def __init__(self):
        c = charger_config()["llm"]
        self.modeles = [c["modele"], *c["modeles_secours"]]

    def completer(self, systeme: str, utilisateur: str, temperature: float = 0.2, **options) -> Reponse:
        raise HorsLigne("Mode hors ligne : aucune réponse gardée pour cette question")


def fournisseur_reel() -> Fournisseur:
    """Construit le fournisseur décrit dans config.yaml, avec la clé du fichier .env."""
    c = charger_config()["llm"]
    client = _client_openai()

    def envoyer(modele: str, messages: list[dict], temperature: float) -> Reponse:
        r = client.chat.completions.create(model=modele, messages=messages, temperature=temperature,
                                           response_format={"type": "json_object"})
        texte = (r.choices[0].message.content or "") if r.choices else ""
        return Reponse(texte, r.usage.total_tokens if r.usage else None, modele)

    return Fournisseur([c["modele"], *c["modeles_secours"]], envoyer, par_minute=c["requetes_par_minute"])

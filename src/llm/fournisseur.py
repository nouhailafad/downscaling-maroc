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
from src.llm.compteur import Compteur, en_clair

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


def _valeur_de_la_limite(erreur: Exception) -> int | None:
    """Google écrit parfois la limite dans son refus : « quotaValue: 500 »."""
    trouve = re.search(r"quotaValue\W+(\d+)", _texte_erreur(erreur))
    return int(trouve[1]) if trouve else None


def _heure_du_refus(erreur: Exception) -> str | None:
    return getattr(getattr(erreur, "response", None), "headers", {}).get("date")


def _delai_conseille(erreur: Exception) -> float:
    """Le fournisseur indique parfois combien de temps attendre : « retryDelay: 27s »."""
    trouve = re.search(r"(?:retryDelay\W+|retry in\s+)(\d+(?:\.\d+)?)\s*s", _texte_erreur(erreur), re.I)
    return min(float(trouve[1]) + 1, ATTENTE_MAX_S) if trouve else 0.0


class Fournisseur:
    """Envoie une demande, en respectant la limite par minute."""

    def __init__(self, modeles: list[str], envoyer: Callable[[str, list[dict], float], Reponse | str],
                 attendre: Callable[[float], None] = time.sleep, par_minute: int | None = None,
                 horloge: Callable[[], float] = time.monotonic, compteur: Compteur | None = None):
        if not modeles:
            raise ValueError("Donne au moins un nom de modèle.")
        self.modeles = list(dict.fromkeys(modeles))
        self._disponibles = list(self.modeles)
        self._envoyer = envoyer
        self._attendre = attendre
        self._par_minute = par_minute
        self._horloge = horloge
        self._compteur = compteur                   # partagé avec les autres programmes ; sans lui, on compte en mémoire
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
            for modele in self._sous_leur_limite():
                self._respecter_le_rythme(modele, signaler)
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
                        self._oublier_depart(modele)
                        coupure = True
                        break                       # changer de modèle ne réparera pas Internet
                    if _cle_refusee(erreur):
                        raise CleRefusee("Le fournisseur refuse la clé. Vérifie le fichier .env et les droits de la clé.") from erreur
                    if _code_erreur(erreur) == 404 or _quota_du_jour(erreur):
                        motif = "n'existe pas chez le fournisseur" if _code_erreur(erreur) == 404 else "a atteint sa limite du jour"
                        if self._compteur and _quota_du_jour(erreur):
                            self._compteur.regler_heure(modele, _heure_du_refus(erreur))
                            self._compteur.noter_epuise(modele, _valeur_de_la_limite(erreur))
                        signaler(f"Le modèle {modele} {motif}.")
                        self._disponibles.remove(modele)
                        self._retrait = erreur
                    elif not _est_passagere(erreur):
                        raise FournisseurIndisponible(f"Demande refusée par le fournisseur : {_texte_erreur(erreur)[:300]}") from erreur
                    conseil = max(conseil, _delai_conseille(erreur))
            if not self._disponibles:
                if self._retrait is not None and _quota_du_jour(self._retrait):
                    raise self._limite_atteinte(self.modeles[0]) from self._retrait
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

    def _limite_atteinte(self, modele: str) -> QuotaDuJourEpuise:
        retour = self._compteur.retour(modele) if self._compteur else None
        quand = f"Elle est remise à zéro le {en_clair(retour)}." if retour else "Elle est remise à zéro chaque jour."
        erreur = QuotaDuJourEpuise(f"La limite de requêtes du jour est atteinte. {quand}")
        if retour:
            erreur.raison = f"limite de requêtes du jour atteinte, retour le {en_clair(retour)}"
        return erreur

    def _sous_leur_limite(self) -> list[str]:
        """Les modèles qui peuvent répondre. Une limite du jour atteinte par un autre programme compte aussi : inutile de redemander avant l'heure de retour."""
        libres = [m for m in self._disponibles if not (self._compteur and self._compteur.retour(m))]
        if self._disponibles and not libres:
            raise self._limite_atteinte(self._disponibles[0])
        return libres

    def _oublier_depart(self, modele: str) -> None:
        if self._compteur:
            self._compteur.rendre(modele)
        elif self._par_minute:
            self._departs.pop()

    def _respecter_le_rythme(self, modele: str, signaler: Callable[[str], None]) -> None:
        """Jamais plus de `par_minute` départs sur 60 secondes : mieux vaut attendre que recevoir une erreur 429."""
        if self._compteur:
            while duree := self._compteur.reserver(modele):
                signaler(f"Limite de {self._compteur.par_minute} requêtes par minute : attente de {duree:.0f} s.")
                self._attendre(duree)
            return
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


def lire_cle() -> str:
    """La clé du fichier .env."""
    from dotenv import load_dotenv

    load_dotenv(RACINE / ".env")
    nom = charger_config()["llm"]["variable_cle"]
    if not (cle := os.environ.get(nom, "").strip()):
        raise CleRefusee(f"La clé {nom} est vide dans le fichier .env. Pour l'ajouter : python scripts/cle.py ajouter")
    return cle


def _client_openai(cle: str | None = None):
    from openai import OpenAI, Timeout

    c, cle = charger_config()["llm"], cle or lire_cle()
    return OpenAI(base_url=c["base_url"], api_key=cle, max_retries=0,
                  timeout=Timeout(c["delai_s"], connect=DELAI_CONNEXION_S))


def lister_modeles(cle: str | None = None) -> list[str]:
    """Modèles autorisés par la clé. Cette demande ne compte pas dans la limite du jour."""
    return sorted(m.id.removeprefix("models/") for m in _client_openai(cle).models.list())


def essayer_cle(cle: str) -> str:
    """Vide si la clé marche, sinon la raison en français."""
    try:
        modeles = lister_modeles(cle)
    except Exception as erreur:                          # noqa: BLE001 : toutes les erreurs du réseau et du fournisseur
        if _cle_refusee(erreur):
            return "Google refuse cette clé."
        if _est_coupure_reseau(erreur):
            return "Pas de connexion à Internet : la clé n'a pas pu être essayée."
        return f"Google n'a pas pu l'essayer : {_code_erreur(erreur) or type(erreur).__name__}."
    voulu = charger_config()["llm"]["modele"]
    return "" if voulu in modeles else f"La clé marche, mais elle ne donne pas accès à {voulu}."


def compteur_du_projet(cle: str | None = None) -> Compteur:
    return Compteur(cle or lire_cle(), charger_config()["llm"]["requetes_par_minute"])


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
    c, cle = charger_config()["llm"], lire_cle()
    client, compteur = _client_openai(cle), compteur_du_projet(cle)

    def envoyer(modele: str, messages: list[dict], temperature: float) -> Reponse:
        brut = client.chat.completions.with_raw_response.create(model=modele, messages=messages, temperature=temperature,
                                                                response_format={"type": "json_object"})
        compteur.regler_heure(modele, brut.headers.get("date"))
        r = brut.parse()
        texte = (r.choices[0].message.content or "") if r.choices else ""
        return Reponse(texte, r.usage.total_tokens if r.usage else None, modele)

    return Fournisseur([c["modele"], *c["modeles_secours"]], envoyer, par_minute=c["requetes_par_minute"], compteur=compteur)


def demander_a_google(modele: str) -> str:
    """Une vraie demande, la plus courte possible. Renvoie « disponible », « jour », ou la raison en français.

    C'est la seule façon de savoir : avec une clé, Google ne donne jamais le nombre de demandes restantes.
    """
    f = fournisseur_reel()
    f._compteur.reserver(modele)
    try:
        f._envoyer(modele, [{"role": "user", "content": "Réponds seulement avec ce JSON : {}"}], 0.0)
    except Exception as erreur:                          # noqa: BLE001 : chaque erreur est traduite
        f._compteur.regler_heure(modele, _heure_du_refus(erreur))
        if _quota_du_jour(erreur):
            f._compteur.noter_epuise(modele, _valeur_de_la_limite(erreur))
            return "jour"
        if _est_coupure_reseau(erreur):
            f._compteur.rendre(modele)
            return "pas de connexion à Internet"
        if _cle_refusee(erreur):
            return "clé refusée"
        if _code_erreur(erreur) == 429:
            return "limite de la minute atteinte, réessaie dans une minute"
        return f"pas de réponse utile ({_code_erreur(erreur) or type(erreur).__name__}), réessaie plus tard"
    f._compteur.noter_disponible(modele)
    return "disponible"

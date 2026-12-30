"""Appel brut au fournisseur de LLM : rythme, plusieurs clés, attentes, modèle de secours, erreurs claires.

Un seul fichier du projet parle au réseau : celui-ci. Le cache, le budget et la validation
sont dans client.py.

Plusieurs clés : GEMINI_API_KEY, GEMINI_API_KEY_2, GEMINI_API_KEY_3... dans .env, essayées dans cet ordre.
La première clé libre sert. Quand sa minute est pleine, la suivante prend la suite : 1 → 2 → 3 → 1.
On attend seulement si toutes les clés utilisables sont pleines.

    Réponse de Google              La clé est laissée tranquille
    429, limite du jour            jusqu'au prochain minuit en Californie
    429, limite de la minute       le temps donné par Google, sinon 60 secondes
    400, 401 ou 403, clé refusée   une heure, puis elle est essayée de nouveau

La clé suivante répond dans la même demande, et ce changement ne coûte rien au budget de l'étude.
Une surcharge (503) ou une coupure du réseau n'est pas la faute de la clé : on n'en change pas.
Google compte par projet : deux clés du même projet partagent les mêmes limites.
"""
from __future__ import annotations

import os
import re
import time
from collections import deque
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from src.config import RACINE, charger_config
from src.llm.compteur import Compteur, en_clair

ATTENTES_S = (5, 15, 45)                  # fournisseur surchargé
ATTENTES_RESEAU_S = (2, 4, 8, 15, 30)     # connexion coupée : la demande n'est jamais partie
DELAI_CONNEXION_S = 10
ATTENTE_MAX_S = 65
PAUSE_MINUTE_S = 60                       # minute pleine, et Google ne dit pas combien de temps attendre
PAUSE_REFUS_S = 3600                      # clé refusée
FICHIER_ENV = RACINE / ".env"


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
    """Gemini répond parfois 400, et non 401, quand la clé est fausse. Une clé avec un accent ne peut même pas être envoyée."""
    return isinstance(erreur, UnicodeEncodeError) or _code_erreur(erreur) in (401, 403) or (_code_erreur(erreur) == 400 and "api key" in _texte_erreur(erreur).lower())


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


@dataclass(frozen=True)
class Acces:
    """Une clé : comment envoyer avec elle, et ce qu'on sait de ses limites. La clé elle-même n'est pas ici."""

    envoyer: Callable[[str, list[dict], float], Reponse | str]
    compteur: Compteur | None = None                # partagé avec les autres programmes ; sans lui, on compte en mémoire
    numero: int = 1


class Fournisseur:
    """Envoie une demande avec la première clé libre, en respectant la limite par minute de chaque clé."""

    def __init__(self, modeles: list[str], envoyer: Callable[[str, list[dict], float], Reponse | str],
                 attendre: Callable[[float], None] = time.sleep, par_minute: int | None = None,
                 horloge: Callable[[], float] = time.monotonic, compteur: Compteur | None = None,
                 suivants: Sequence[Acces] = ()):
        if not modeles:
            raise ValueError("Donne au moins un nom de modèle.")
        self.modeles = list(dict.fromkeys(modeles))
        self._disponibles = list(self.modeles)
        self._acces = (Acces(envoyer, compteur), *suivants)
        if suivants and any(a.compteur is None for a in self._acces):
            raise ValueError("Avec plusieurs clés, chacune a besoin de son compteur.")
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
        requete_perdue : appelé si la connexion a échoué avant l'envoi, ou si une autre clé reprend la demande : le budget est rendu
        signaler       : reçoit un message quand il faut attendre, changer de clé ou changer de modèle

        Après une série d'attentes sans résultat, les demandes suivantes font un seul essai, sans attendre.
        Une réponse suffit pour revenir au fonctionnement normal.
        """
        messages = [{"role": "system", "content": systeme}, {"role": "user", "content": utilisateur}]
        derniere: Exception | None = None
        attentes, attentes_reseau = (iter(()), iter(())) if self._muet else (iter(ATTENTES_S), iter(ATTENTES_RESEAU_S))
        while True:
            conseil, coupure, a_reprendre = 0.0, False, []
            for modele in self._sous_leur_limite():
                pleines: list[Acces] = []            # clés dont la minute est pleine, d'après Google, pendant ce tour
                while (acces := self._reserver_une_cle(modele, pleines, signaler)) is not None:
                    avant_requete()
                    try:
                        r = acces.envoyer(modele, messages, temperature)
                        self._muet = False
                        return r if isinstance(r, Reponse) else Reponse(r, None, modele)
                    except Exception as erreur:
                        if _code_erreur(erreur) is None and not _est_passagere(erreur) and not _cle_refusee(erreur):
                            raise                   # erreur de notre programme : ne pas la cacher
                        derniere = erreur
                    if _est_coupure_reseau(derniere):
                        requete_perdue()
                        self._oublier_depart(acces, modele)
                        coupure = True
                        break                       # changer de clé ou de modèle ne réparera pas Internet
                    if _code_erreur(derniere) == 404:
                        signaler(f"Le modèle {modele} n'existe pas chez le fournisseur.")
                        self._retirer(modele, derniere)
                        break
                    if not (_cle_refusee(derniere) or _code_erreur(derniere) == 429):
                        if not _est_passagere(derniere):
                            raise FournisseurIndisponible(f"Demande refusée par le fournisseur : {_texte_erreur(derniere)[:300]}") from derniere
                        conseil = max(conseil, _delai_conseille(derniere))
                        break                       # fournisseur surchargé : ce n'est pas la faute de la clé
                    self._arreter_la_cle(acces, modele, derniere, pleines, signaler)
                    if self._libres(modele, pleines):
                        requete_perdue()            # une autre clé reprend la même demande
                    elif pleines:
                        duree, premiere = self._premiere_pause(modele, pleines, derniere)
                        conseil = max(conseil, duree)
                        a_reprendre.append((premiere, modele))
                if coupure:
                    break
            if not self._disponibles and not (self._retrait is not None and _quota_du_jour(self._retrait)):
                raise FournisseurIndisponible("Aucun des modèles de config.yaml n'existe chez le fournisseur. "
                                              "Liste : python scripts/tester_llm.py --modeles") from self._retrait
            self._sous_leur_limite(derniere)         # plus aucune clé utilisable : inutile d'attendre quelques secondes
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
            for acces, modele in a_reprendre:        # l'attente est faite : elle ne doit pas l'être deux fois
                if acces.compteur:
                    acces.compteur.reprendre(modele)

    # ------------------------------------------------------------ choix de la clé

    def _libres(self, modele: str, exclues: Iterable[Acces] = ()) -> list[Acces]:
        """Les clés ni épuisées pour la journée, ni refusées. Celles dont la minute est pleine en font partie."""
        return [a for a in self._acces if a not in exclues
                and not (a.compteur and (a.compteur.retour(modele) or a.compteur.refusee(modele)))]

    def _reserver_une_cle(self, modele: str, exclues: list[Acces], signaler: Callable[[str], None]) -> Acces | None:
        """La clé à utiliser maintenant, sa place déjà comptée. None s'il n'en reste aucune.

        La plus courte attente gagne ; à égalité, souvent zéro, c'est l'ordre de .env qui décide.
        Jamais plus de `par_minute` départs sur 60 secondes : mieux vaut attendre que recevoir une erreur 429.
        """
        while modele in self._disponibles and (libres := self._libres(modele, exclues)):
            choix = min(libres, key=lambda a: a.compteur.attente(modele) if a.compteur else 0.0)
            if choix.compteur is None:
                self._respecter_le_rythme_en_memoire(signaler)
                return choix
            if (duree := choix.compteur.attente(modele)) > 0:
                nombre = f"Les {len(self._acces)} clés sont occupées" if len(self._acces) > 1 else "Clé occupée"
                signaler(f"{nombre}. Limite de {choix.compteur.par_minute} requêtes par minute et par clé : attente de {duree:.0f} s.")
                self._attendre(duree)
                choix.compteur.reprendre(modele)
            if not choix.compteur.reserver(modele):  # sinon, un autre programme a pris la place : on choisit de nouveau
                return choix
        return None

    def _arreter_la_cle(self, acces: Acces, modele: str, erreur: Exception, pleines: list[Acces], signaler: Callable[[str], None]) -> None:
        """Google a refusé cette clé : retenir pourquoi, et jusqu'à quand."""
        c = acces.compteur
        if c:
            c.regler_heure(modele, _heure_du_refus(erreur))
        if _cle_refusee(erreur):
            motif = "est refusée par Google"
            if c is None:
                raise self._refus() from erreur
            c.arreter(modele, "refusee", PAUSE_REFUS_S)
        elif _quota_du_jour(erreur):
            motif = f"a atteint sa limite du jour pour le modèle {modele}"
            if c:
                c.noter_epuise(modele, _valeur_de_la_limite(erreur))
            else:
                self._retirer(modele, erreur)
        else:
            motif = "a atteint sa limite par minute"
            pleines.append(acces)
            if c:
                c.arreter(modele, "minute", _delai_conseille(erreur) or PAUSE_MINUTE_S)
        if len(self._acces) > 1:
            signaler(f"La clé {acces.numero} sur {len(self._acces)} {motif}.")
        elif acces not in pleines:
            signaler(f"La clé {motif}.")

    def _premiere_pause(self, modele: str, pleines: list[Acces], erreur: Exception) -> tuple[float, Acces]:
        """Toutes les clés sont pleines : la durée minimale à attendre, et la clé qui revient la première."""
        premiere = min(pleines, key=lambda a: a.compteur.attente(modele) if a.compteur else 0.0)
        return (_delai_conseille(erreur) if len(self._acces) == 1 else premiere.compteur.attente(modele)), premiere

    def _retirer(self, modele: str, erreur: Exception) -> None:
        self._disponibles.remove(modele)
        self._retrait = erreur

    # ------------------------------------------------------------ plus rien à essayer

    def _refus(self) -> CleRefusee:
        qui = "toutes les clés" if len(self._acces) > 1 else "la clé"
        return CleRefusee(f"Le fournisseur refuse {qui}. Vérifie le fichier .env et les droits de la clé, puis : python scripts/cle.py etat")

    def _limite_atteinte(self, modele: str) -> QuotaDuJourEpuise:
        retours = [r for a in self._acces if a.compteur and (r := a.compteur.retour(modele))]
        retour = min(retours, default=None)
        quand = f"Elle est remise à zéro le {en_clair(retour)}." if retour else "Elle est remise à zéro chaque jour."
        erreur = QuotaDuJourEpuise(f"La limite de requêtes du jour est atteinte{' pour toutes les clés utilisables' if len(self._acces) > 1 else ''}. {quand}")
        if retour:
            erreur.raison = f"limite de requêtes du jour atteinte, retour le {en_clair(retour)}"
        return erreur

    def _sous_leur_limite(self, cause: Exception | None = None) -> list[str]:
        """Les modèles qui peuvent répondre avec au moins une clé. Ce qu'un autre programme a appris compte aussi : inutile de redemander avant l'heure de retour."""
        modeles = [m for m in self._disponibles if self._libres(m)]
        if modeles:
            return modeles
        premier = (self._disponibles or self.modeles)[0]
        epuise = not self._disponibles or any(a.compteur and a.compteur.retour(m) for a in self._acces for m in self._disponibles)
        raise (self._limite_atteinte(premier) if epuise else self._refus()) from cause

    # ------------------------------------------------------------ rythme

    def _oublier_depart(self, acces: Acces, modele: str) -> None:
        if acces.compteur:
            acces.compteur.rendre(modele)
        elif self._par_minute:
            self._departs.pop()

    def _respecter_le_rythme_en_memoire(self, signaler: Callable[[str], None]) -> None:
        """Sans compteur partagé : même règle, pour ce programme seulement."""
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


def cles_par_nom() -> dict[str, str]:
    """{nom: clé}, dans l'ordre d'essai : GEMINI_API_KEY, puis les numéros. Sans vide ni répétition.

    Le fichier .env est relu à chaque fois : une clé ajoutée sert dès l'étude suivante, sans relancer l'application.
    Une variable d'environnement passe avant la ligne du même nom.
    """
    from dotenv import dotenv_values

    nom = charger_config()["llm"]["variable_cle"]
    tout = {**(dotenv_values(FICHIER_ENV) if FICHIER_ENV.exists() else {}), **os.environ}
    trouvees = sorted((int(m[1] or 0), n, (v or "").strip()) for n, v in tout.items() if (m := re.fullmatch(rf"{re.escape(nom)}(?:_(\d{{1,3}}))?", n)))
    cles: dict[str, str] = {}
    for _, n, cle in trouvees:
        if cle and cle not in cles.values():
            cles[n] = cle
    return cles


def lire_cles() -> list[str]:
    """Toutes les clés, dans l'ordre d'essai."""
    if not (cles := list(cles_par_nom().values())):
        nom = charger_config()["llm"]["variable_cle"]
        raise CleRefusee(f"La clé {nom} est vide dans le fichier .env. Pour l'ajouter : python scripts/cle.py ajouter")
    return cles


def _client_openai(cle: str | None = None):
    from openai import OpenAI, Timeout

    c, cle = charger_config()["llm"], cle or lire_cles()[0]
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
    """Le compteur d'une clé ; sans argument, de la première."""
    return Compteur(cle or lire_cles()[0], charger_config()["llm"]["requetes_par_minute"])


def retour_des_cles(modele: str) -> float | None:
    """L'instant où une première clé revient, si la limite du jour empêche tout. None si une clé peut répondre."""
    compteurs = [compteur_du_projet(c) for c in lire_cles()]
    retours = [c.retour(modele) for c in compteurs if not c.refusee(modele)]
    return min(retours) if retours and all(retours) else None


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


def _acces_reel(cle: str, numero: int = 1) -> Acces:
    """Une clé, avec sa propre connexion et son propre compteur."""
    client, compteur = _client_openai(cle), compteur_du_projet(cle)

    def envoyer(modele: str, messages: list[dict], temperature: float) -> Reponse:
        cle.encode("ascii")                              # sinon elle ne peut pas partir : UnicodeEncodeError, donc clé refusée
        brut = client.chat.completions.with_raw_response.create(model=modele, messages=messages, temperature=temperature,
                                                                response_format={"type": "json_object"})
        compteur.regler_heure(modele, brut.headers.get("date"))
        r = brut.parse()
        texte = (r.choices[0].message.content or "") if r.choices else ""
        return Reponse(texte, r.usage.total_tokens if r.usage else None, modele)

    return Acces(envoyer, compteur, numero)


def fournisseur_reel() -> Fournisseur:
    """Construit le fournisseur décrit dans config.yaml, avec toutes les clés du fichier .env."""
    c = charger_config()["llm"]
    premier, *suivants = [_acces_reel(cle, n) for n, cle in enumerate(lire_cles(), 1)]
    return Fournisseur([c["modele"], *c["modeles_secours"]], premier.envoyer, par_minute=c["requetes_par_minute"],
                       compteur=premier.compteur, suivants=suivants)


def demander_a_google(modele: str, cle: str | None = None) -> str:
    """Une vraie demande, la plus courte possible. Renvoie « disponible », « jour », ou la raison en français.

    C'est la seule façon de savoir : avec une clé, Google ne donne jamais le nombre de demandes restantes.
    """
    a = _acces_reel(cle or lire_cles()[0])
    c = a.compteur
    c.reserver(modele)
    try:
        a.envoyer(modele, [{"role": "user", "content": "Réponds seulement avec ce JSON : {}"}], 0.0)
    except Exception as erreur:                          # noqa: BLE001 : chaque erreur est traduite
        c.regler_heure(modele, _heure_du_refus(erreur))
        if _quota_du_jour(erreur):
            c.noter_epuise(modele, _valeur_de_la_limite(erreur))
            return "jour"
        if _est_coupure_reseau(erreur):
            c.rendre(modele)
            return "pas de connexion à Internet"
        if _cle_refusee(erreur):
            c.arreter(modele, "refusee", PAUSE_REFUS_S)
            return "clé refusée"
        if _code_erreur(erreur) == 429:
            c.arreter(modele, "minute", _delai_conseille(erreur) or PAUSE_MINUTE_S)
            return "limite de la minute atteinte, réessaie dans une minute"
        return f"pas de réponse utile ({_code_erreur(erreur) or type(erreur).__name__}), réessaie plus tard"
    c.noter_disponible(modele)
    return "disponible"

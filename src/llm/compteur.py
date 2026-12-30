"""Mémoire des limites de Gemini, partagée par tous les programmes : l'application, les scripts, les tests avec le vrai service.

Quatre choses sont gardées dans un petit fichier, pour chaque clé et chaque modèle :
    les départs des 60 dernières secondes    → attendre un peu, plutôt que recevoir une erreur 429
    le nombre de demandes du jour            → savoir où on en est
    l'heure de retour, si la limite du jour est atteinte → ne plus rien demander avant
    la fin d'une pause, si Google a refusé la clé ou dit que sa minute est pleine → utiliser une autre clé

Ce compteur connaît seulement les demandes parties d'ici. C'est toujours la réponse de Google qui décide :
une limite atteinte par un autre programme, ailleurs, est vue dès la première réponse 429.

La clé n'est jamais écrite : seulement une empreinte de quelques caractères.
Une panne de ce fichier ne doit jamais arrêter une étude.
"""
from __future__ import annotations

import contextlib
import datetime
import email.utils
import hashlib
import json
import os
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from src.config import RACINE

FICHIER = RACINE / "executions" / "limites_gemini.json"
FENETRE_S = 60.0
MARGE_S = 1.0
VERROU_PERIME_S = 5.0
MOTIFS = ("minute", "refusee")           # pourquoi une clé est mise en pause
ECART_IGNORE_S = 90.0                    # en dessous, l'horloge de l'ordinateur est jugée juste
_FIL = threading.Lock()


def _fuseau() -> datetime.tzinfo:
    """Google remet les compteurs à zéro à minuit, heure de Californie."""
    try:
        return ZoneInfo("America/Los_Angeles")
    except ZoneInfoNotFoundError:                        # Windows sans le paquet tzdata : heure d'hiver, au pire une heure de trop
        return datetime.timezone(datetime.timedelta(hours=-8))


def prochaine_remise(maintenant: float) -> float:
    """Instant du prochain minuit en Californie."""
    demain = datetime.datetime.fromtimestamp(maintenant, _fuseau()).date() + datetime.timedelta(days=1)
    return datetime.datetime.combine(demain, datetime.time(), _fuseau()).timestamp()


def en_clair(instant: float) -> str:
    """« 28/12 à 08:00 », à l'heure de cet ordinateur."""
    return f"{datetime.datetime.fromtimestamp(instant):%d/%m à %H:%M}"


class Compteur:
    def __init__(self, cle: str, par_minute: int, fichier: Path | None = None, horloge: Callable[[], float] = time.time):
        self.fichier, self.par_minute, self._horloge = fichier or FICHIER, par_minute, horloge
        self._cle = hashlib.sha256(cle.encode()).hexdigest()[:10]
        self._secours: dict = {}                         # si le fichier est impossible à écrire, on compte en mémoire

    # ------------------------------------------------------------ fichier

    @contextlib.contextmanager
    def _verrou(self) -> Iterator[None]:
        """Un seul programme à la fois. Un verrou oublié par un programme tué est ignoré après quelques secondes."""
        verrou, limite = self.fichier.with_suffix(".verrou"), time.monotonic() + VERROU_PERIME_S + 1
        pris = False
        while not pris and time.monotonic() < limite:
            try:
                self.fichier.parent.mkdir(parents=True, exist_ok=True)
                os.close(os.open(verrou, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                pris = True
            except FileExistsError:
                with contextlib.suppress(OSError):
                    if time.time() - verrou.stat().st_mtime > VERROU_PERIME_S:
                        verrou.unlink()
                time.sleep(0.02)
            except OSError:                              # Windows : le verrou est en train d'être supprimé, ou le dossier est protégé
                time.sleep(0.02)
        try:
            yield
        finally:
            if pris:
                with contextlib.suppress(OSError):
                    verrou.unlink()

    def _lire(self) -> dict:
        try:
            d = json.loads(self.fichier.read_text(encoding="utf-8"))
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return dict(self._secours)

    def _ecrire(self, tout: dict) -> None:
        self._secours = tout
        provisoire = self.fichier.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")
        for _ in range(5):
            try:
                provisoire.write_text(json.dumps(tout, indent=1), encoding="utf-8")
                os.replace(provisoire, self.fichier)
                return
            except OSError:                              # Windows : un autre programme lit le fichier à cet instant
                time.sleep(0.02)
        with contextlib.suppress(OSError):
            provisoire.unlink()

    def _ligne(self, tout: dict, modele: str) -> dict:
        """L'état d'un modèle, remis à zéro si le jour a changé en Californie. « remise » est à l'heure de Google."""
        maintenant, d = self._horloge(), tout.get(f"{self._cle}/{modele}")
        d = d if isinstance(d, dict) else {}
        garde = {"departs": d.get("departs", []), "decalage": d.get("decalage", 0.0), "limite": d.get("limite")}
        if isinstance(d.get("pause"), (int, float)) and d["pause"] > maintenant and d.get("motif") in MOTIFS:
            garde |= {"pause": d["pause"], "motif": d["motif"]}
        d = {c: v for c, v in d.items() if c not in ("pause", "motif")}          # une pause finie disparaît
        google = maintenant + garde["decalage"]
        if not isinstance(d.get("remise"), (int, float)) or d["remise"] <= google:
            d = {"remise": prochaine_remise(google), "demandes": 0, "epuise": False}
        return {"demandes": 0, "epuise": False, **d, **garde, "departs": [t for t in garde["departs"] if 0 <= maintenant - t < FENETRE_S]}

    def _modifier(self, modele: str, changer: Callable[[dict], float]) -> float:
        with _FIL, self._verrou():
            tout = {c: v for c, v in self._lire().items() if isinstance(v, dict) and isinstance(v.get("remise"), (int, float)) and v["remise"] > self._horloge() - 86_400}
            d = self._ligne(tout, modele)
            resultat = changer(d)
            self._ecrire({**tout, f"{self._cle}/{modele}": d})
        return resultat

    # ------------------------------------------------------------ usage

    def reserver(self, modele: str) -> float:
        """0 : la demande peut partir, elle est comptée. Sinon, le nombre de secondes à attendre avant de redemander."""
        def changer(d: dict) -> float:
            maintenant = self._horloge()
            if len(d["departs"]) >= self.par_minute:
                return FENETRE_S - (maintenant - min(d["departs"])) + MARGE_S
            d["departs"].append(maintenant)
            d["demandes"] += 1
            return 0.0
        return self._modifier(modele, changer)

    def rendre(self, modele: str) -> None:
        """La demande n'est jamais partie : elle ne compte pas."""
        def changer(d: dict) -> float:
            if d["departs"]:
                d["departs"].remove(max(d["departs"]))
            d["demandes"] = max(0, d["demandes"] - 1)
            return 0.0
        self._modifier(modele, changer)

    def attente(self, modele: str) -> float:
        """Secondes avant de pouvoir demander avec cette clé : fin de sa pause, ou place dans sa minute. 0 : tout de suite."""
        maintenant, d = self._horloge(), self._ligne(self._lire(), modele)
        plein = len(d["departs"]) >= self.par_minute
        return max(d.get("pause", maintenant) - maintenant, FENETRE_S - (maintenant - min(d["departs"])) + MARGE_S if plein else 0.0)

    def arreter(self, modele: str, motif: str, secondes: float) -> None:
        """Laisse cette clé tranquille un moment. motif : « minute » ou « refusee »."""
        self._modifier(modele, lambda d: d.update(pause=self._horloge() + secondes, motif=motif) or 0.0)

    def reprendre(self, modele: str) -> None:
        """La pause a été faite : la clé peut resservir."""
        def changer(d: dict) -> float:
            d.pop("pause", None)
            d.pop("motif", None)
            return 0.0
        self._modifier(modele, changer)

    def refusee(self, modele: str) -> bool:
        """Google a refusé cette clé il y a peu : inutile de la présenter de nouveau maintenant."""
        return self._ligne(self._lire(), modele).get("motif") == "refusee"

    def noter_epuise(self, modele: str, limite: int | None = None) -> None:
        """Google a répondu « limite du jour atteinte », et donne souvent la valeur de cette limite."""
        self._modifier(modele, lambda d: d.update(epuise=True, limite=limite or d["limite"]) or 0.0)

    def noter_disponible(self, modele: str) -> None:
        """Google a accepté une demande : la limite n'est pas atteinte, quoi que dise notre mémoire."""
        def changer(d: dict) -> float:
            d["epuise"] = False
            d.pop("pause", None)
            d.pop("motif", None)
            return 0.0
        self._modifier(modele, changer)

    def regler_heure(self, modele: str, date_http: str | None) -> None:
        """L'heure de Google, donnée avec chaque réponse. Une horloge fausse d'une heure donnerait une fausse heure de retour."""
        try:
            ecart = email.utils.parsedate_to_datetime(date_http or "").timestamp() - self._horloge()
        except (TypeError, ValueError):
            return
        ecart = 0.0 if abs(ecart) < ECART_IGNORE_S else ecart
        if abs(ecart - self._ligne(self._lire(), modele)["decalage"]) < ECART_IGNORE_S:
            return

        def changer(d: dict) -> float:
            d.update(decalage=ecart, remise=prochaine_remise(self._horloge() + ecart))
            return 0.0
        self._modifier(modele, changer)

    def retour(self, modele: str) -> float | None:
        """L'instant où le modèle répondra de nouveau, à l'horloge de cet ordinateur, ou None s'il est disponible."""
        d = self._ligne(self._lire(), modele)
        return d["remise"] - d["decalage"] if d["epuise"] else None

    def etat(self, modele: str) -> dict:
        """{"demandes", "derniere_minute", "epuise", "remise", "limite", "motif", "pause"} : pour l'affichage."""
        d = self._ligne(self._lire(), modele)
        return {"demandes": d["demandes"], "derniere_minute": len(d["departs"]), "epuise": d["epuise"], "remise": d["remise"] - d["decalage"], "limite": d["limite"],
                "motif": d.get("motif"), "pause": d.get("pause")}

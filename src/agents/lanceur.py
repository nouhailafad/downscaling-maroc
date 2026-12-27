"""Lancer les agents depuis une page, sans la bloquer.

La page Streamlit est rejouée à chaque clic. Les agents travaillent donc dans un fil séparé ; la page relit
l'état dans SQLite et le déroulement dans la trace. Fermer ou recharger la page n'arrête rien et ne relance rien.

    demarrer(demande, options) -> id
    etat(id) -> dict
    repondre(id, decision, commentaire, par)      à la pause
    continuer(id)                                 après un arrêt du programme
"""
from __future__ import annotations

import contextlib
import datetime
import os
import re
import sqlite3
import threading
import time
import traceback
import warnings
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import psutil
from langgraph.errors import GraphRecursionError

from src.agents import lancement
from src.agents.demandes import LONGUEUR_MAX
from src.agents.lancement import ReponseImpossible
from src.config import RACINE, charger_config
from src.journal import Journal, chemin_trace, lire_trace, masquer, valeurs_secretes

DOSSIER = RACINE / "executions"
OPTIONS = {"sans_llm": bool, "hors_ligne": bool, "neuf": bool}
NOM_MAX, COMMENTAIRE_MAX = 80, 600
DOUBLE_CLIC_S = 3.0                                      # même question deux fois en trois secondes : un double clic
SILENCE_S = 90.0                                         # sans signe de vie depuis ce temps : l'exécution est coupée


class LancementRefuse(ValueError):
    """La demande ne peut pas partir. Le message est écrit pour l'utilisateur."""


@dataclass
class _Travail:
    id: str
    demande: str
    options: dict
    debut: float = field(default_factory=time.monotonic)
    fil: threading.Thread | None = None
    erreur: str = ""

    @property
    def actif(self) -> bool:
        return self.fil is not None and self.fil.is_alive()


_TRAVAUX: dict[str, _Travail] = {}
_VERROU = threading.Lock()                               # deux clics arrivent parfois en même temps


# ---------------------------------------------------------------- lancer

def _phrase(e: Exception) -> str:
    """Une erreur expliquée en français. Le détail technique va dans la trace, jamais à l'écran."""
    if isinstance(e, (ReponseImpossible, LancementRefuse)):
        return str(e)
    if isinstance(e, MemoryError):
        return "L'ordinateur n'a plus assez de mémoire. Ferme d'autres programmes, puis reprends l'exécution."
    if isinstance(e, GraphRecursionError):
        return "Les agents ont fait trop d'étapes sans conclure. L'exécution est arrêtée."
    if isinstance(e, sqlite3.OperationalError):
        return "Le fichier de mémoire est occupé par un autre programme. Attends un peu, puis reprends l'exécution."
    if isinstance(e, PermissionError):
        return "Un fichier est ouvert dans un autre programme. Ferme-le, puis reprends l'exécution."
    return "Une erreur imprévue a arrêté l'exécution. Le détail est dans la trace."


def _travailler(t: _Travail, action: Callable[[], object]) -> None:
    try:
        action()
    except Exception as e:                               # rien ne doit se perdre dans un fil séparé
        t.erreur = _phrase(e)
        try:
            detail = masquer(traceback.format_exc(), valeurs_secretes())
            Journal(t.id, DOSSIER).ecrire("superviseur", "alerte", "arrêt imprévu", f"{type(e).__name__}\n{detail}")
        except OSError:
            pass                                         # disque plein ou fichier verrouillé : le message reste affiché
    with contextlib.suppress(OSError):
        _marque(t.id).unlink()                           # pas dans un « finally » : si le programme est tué, la marque doit rester


def _marque(id_execution: str) -> Path:
    """Un petit fichier avec le numéro du programme qui travaille. Il permet de voir qu'il a été tué."""
    return DOSSIER / id_execution / "programme.pid"


def _partir(t: _Travail, action: Callable[[], object]) -> str:
    """À appeler avec le verrou."""
    t.fil = threading.Thread(target=_travailler, args=(t, action), name=f"agents-{t.id}", daemon=True)
    _TRAVAUX[t.id] = t
    _marque(t.id).parent.mkdir(parents=True, exist_ok=True)
    _marque(t.id).write_text(str(os.getpid()), encoding="ascii")
    t.fil.start()
    return t.id


def _occupe(sauf: str = "") -> _Travail | None:
    return next((t for t in _TRAVAUX.values() if t.actif and t.id != sauf), None)


def en_cours() -> str | None:
    """L'exécution que ce programme fait tourner en ce moment."""
    t = _occupe()
    return t.id if t else None


def demarrer(demande: str, options: dict | None = None) -> str:
    """Lance une question et rend la main tout de suite. Un double clic renvoie la même exécution."""
    demande, options = " ".join(demande.split()), dict(options or {})
    if not demande:
        raise LancementRefuse("Écris une question avant de lancer.")
    if len(demande) > LONGUEUR_MAX:
        raise LancementRefuse(f"La question est trop longue : {len(demande)} caractères, {LONGUEUR_MAX} au plus.")
    if inconnues := [k for k, v in options.items() if k not in OPTIONS or not isinstance(v, OPTIONS[k])]:
        raise LancementRefuse(f"Options inconnues : {', '.join(inconnues)}.")
    with _VERROU:
        for t in _TRAVAUX.values():
            if (t.demande, t.options) == (demande, options) and (t.actif or time.monotonic() - t.debut < DOUBLE_CLIC_S):
                return t.id
        if autre := _occupe():
            raise LancementRefuse(f"Une autre question est en cours : « {autre.demande} ». Attends la fin avant d'en lancer une nouvelle.")
        t = _Travail(lancement.nouvel_identifiant(), demande, options)
        return _partir(t, lambda: lancement.demarrer(demande, id_execution=t.id, **options))


def _relancer(id_execution: str, **reponse) -> None:
    with _VERROU:
        if (t := _TRAVAUX.get(id_execution)) and t.actif:
            return                                       # second clic : la première réponse est déjà partie
        if autre := _occupe():
            raise LancementRefuse(f"Une autre question est en cours : « {autre.demande} ».")
        s = lancement.lire(id_execution)
        if s.finie:
            raise LancementRefuse("Cette exécution est déjà terminée.")
        if reponse and (not s.attend_humain or reponse["decision"] not in s.reponses):
            raise LancementRefuse("Cette réponse n'est pas possible maintenant.")
        _partir(_Travail(id_execution, s.etat["demande"], {}), lambda: lancement.reprendre(id_execution, **reponse))


def repondre(id_execution: str, decision: str, commentaire: str = "", par: str = "") -> None:
    """Approuver, corriger ou refuser le brouillon. Approuver demande un nom, corriger demande une explication."""
    commentaire, par = " ".join(commentaire.split()), " ".join(par.split())
    if decision == "approuver" and not par:
        raise LancementRefuse("Écris ton nom pour approuver : il est noté dans le rapport.")
    if decision == "corriger" and not commentaire:
        raise LancementRefuse("Écris ce qu'il faut corriger.")
    if len(par) > NOM_MAX or len(commentaire) > COMMENTAIRE_MAX:
        raise LancementRefuse(f"Texte trop long : {NOM_MAX} caractères au plus pour le nom, {COMMENTAIRE_MAX} pour la correction.")
    _relancer(id_execution, decision=decision, commentaire=commentaire, par=par)


def continuer(id_execution: str) -> None:
    """Reprend une exécution coupée, au dernier point enregistré."""
    _relancer(id_execution)


# ---------------------------------------------------------------- suivre

def _heure(evenement: dict) -> datetime.datetime:
    return datetime.datetime.fromisoformat(evenement["heure"])


def _pluriel(texte: str) -> str:
    """« 1 erreur(s) » → « 1 erreur » ; « 2 erreur(s) » → « 2 erreurs »."""
    return re.sub(r"(\d+) (\w+)\(s\)", lambda m: f"{m[1]} {m[2]}{'s' if int(m[1]) > 1 else ''}", texte)


def deroulement(evenements: list[dict]) -> tuple[list[dict], dict | None]:
    """(étapes faites, étape en cours), d'après la trace.

    Une étape : {"agent", "type", "a_s", "duree_s", "resultat", "requetes", "gardees", "refus"}.
    type : « etape », « retour » (le Superviseur renvoie à un agent), « echec », « humain ».
    """
    if not evenements:
        return [], None
    debut, etapes, actuelle = _heure(evenements[0]), [], None
    compte = {"requetes": 0, "gardees": 0, "refus": 0}

    def ajouter(e: dict, type_: str, agent: str = "", **suite) -> None:
        etapes.append({"agent": agent or e["agent"], "type": type_, "a_s": (_heure(e) - debut).total_seconds(), "duree_s": e["duree_s"], "resultat": e["sortie"], **compte, **suite})
        compte.update(requetes=0, gardees=0, refus=0)

    for precedent, e in zip([evenements[0], *evenements], evenements):
        agent, type_ = e["agent"], e["type"]
        debut += datetime.timedelta(seconds=_pauses([precedent, e]))         # l'heure affichée ne compte pas les pauses
        if type_ == "llm":
            compte["gardees" if e["cache"] else "requetes"] += 1
        elif agent == "humain":
            if e["entree"] == "reprise":
                ajouter(e, "humain", texte=e["sortie"])
            actuelle = {"agent": "superviseur", "depuis": _heure(e)}
        elif agent == "superviseur" and str(e["sortie"]).startswith("→ "):
            suivant = e["sortie"][2:]
            if not any(x["agent"] == "superviseur" for x in etapes):
                ajouter(e, "etape", duree_s=(_heure(e) - debut).total_seconds())
            if type_ == "boucle":
                ajouter(e, "retour", suivant, texte=_pluriel(str(e["entree"])))
            actuelle = None if suivant in ("fin", "approbation") else {"agent": suivant, "depuis": _heure(e)}
        elif type_ == "outil" and e["entree"] == "nœud terminé":
            ajouter(e, "etape")
            actuelle = {"agent": "superviseur", "depuis": _heure(e)}
        elif type_ == "alerte" and e["entree"] == "échec du nœud":
            ajouter(e, "echec")
            actuelle = {"agent": "superviseur", "depuis": _heure(e)}
        elif type_ == "boucle" and agent != "verificateur":           # ses remarques sont déjà dans son résultat
            compte["refus"] += 1
    return etapes, actuelle


def _evenements(id_execution: str) -> list[dict]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")                  # la dernière ligne peut être en train de s'écrire
        try:
            return lire_trace(id_execution, DOSSIER)
        except FileNotFoundError:
            return []


def _vivante_ailleurs(id_execution: str, chemin: Path) -> bool:
    """Un autre programme y travaille, par exemple scripts/lancer.py : la trace vient d'être écrite, et ce programme n'a pas été tué."""
    try:
        numero = int(_marque(id_execution).read_text(encoding="ascii"))
    except (OSError, ValueError):
        numero = None                                    # lancée par un script : il n'écrit pas de marque
    if numero is not None and (numero == os.getpid() or not psutil.pid_exists(numero)):
        return False
    return chemin.exists() and time.time() - chemin.stat().st_mtime < SILENCE_S


def _situation(id_execution: str, actif: bool, statut: str, finie: bool, attend: bool) -> str:
    travail = _TRAVAUX.get(id_execution)
    if actif:
        return "en_cours"
    if finie:
        return statut
    if attend:
        return "attente"
    if travail and travail.erreur:
        return "erreur"
    if travail is None and _vivante_ailleurs(id_execution, chemin_trace(id_execution, DOSSIER)):
        return "en_cours"
    return "interrompue"


def historique(maximum: int = 40) -> list[dict]:
    """Les dernières études, la plus récente d'abord : {"id", "date", "demande", "situation", "par", "commentaire"}."""
    dossiers = sorted((d for d in DOSSIER.glob("*") if (d / "trace.jsonl").exists()), key=lambda d: d.name, reverse=True) if DOSSIER.exists() else []
    actifs = {i for i, t in list(_TRAVAUX.items()) if t.actif}
    lignes = []
    # les essais des scripts ont aussi une trace, mais pas de mémoire : on lit un peu plus de dossiers que nécessaire
    noms = [d.name for d in dossiers if d.name[:8].isdigit()][:maximum + 20]
    for i, s in lancement.lire_plusieurs(noms).items():
        e = s.etat
        lignes.append({"id": i, "date": _date(i), "demande": e.get("demande", ""), "situation": _situation(i, i in actifs, e.get("statut", ""), s.finie, s.attend_humain),
                       "par": e.get("valide_par") or "", "commentaire": e.get("commentaire_humain") or ""})
    return lignes[:maximum]


def _date(id_execution: str) -> str:
    """« 20261227_093512_a1b2 » → « 27/12/2026 09:35 »."""
    try:
        return f"{datetime.datetime.strptime(id_execution[:15], '%Y%m%d_%H%M%S'):%d/%m/%Y %H:%M}"
    except ValueError:
        return ""


def etat(id_execution: str) -> dict:
    """Tout ce que la page affiche. Lève ReponseImpossible si l'exécution n'existe pas.

    situation : « en_cours », « attente », « interrompue », « erreur », ou un statut final (publie, refuse, hors_perimetre, arrete).
    """
    try:
        chemin = chemin_trace(id_execution, DOSSIER)
    except ValueError as e:
        raise ReponseImpossible("Cette adresse ne correspond à aucune exécution.") from e
    travail = _TRAVAUX.get(id_execution)
    actif = bool(travail and travail.actif)              # lu AVANT l'état : un fil qui finit entre les deux ne laisse pas un état ancien
    try:
        s = lancement.lire(id_execution)
        donnees, attend, reponses, finie = dict(s.etat), s.attend_humain, s.reponses, s.finie
    except (ReponseImpossible, sqlite3.OperationalError):
        if travail is None:
            raise ReponseImpossible("Cette adresse ne correspond à aucune exécution.") from None
        donnees, attend, reponses, finie = {"id_execution": id_execution, "demande": travail.demande}, False, [], False
    evenements = _evenements(id_execution)
    etapes, actuelle = deroulement(evenements)
    situation = _situation(id_execution, actif, donnees.get("statut", ""), finie, attend)
    maintenant = datetime.datetime.now().astimezone()
    if actuelle and situation == "en_cours":
        actuelle = {"agent": actuelle["agent"], "depuis_s": max(0.0, (maintenant - actuelle["depuis"]).total_seconds())}
    else:
        actuelle = None
    pauses = _pauses(evenements)
    fin = maintenant if situation == "en_cours" else _heure(evenements[-1]) if evenements else maintenant
    duree = (fin - _heure(evenements[0])).total_seconds() - pauses if evenements else 0.0
    return {"id": id_execution, "demande": donnees.get("demande", ""), "situation": situation, "en_cours": situation == "en_cours", "reponses": reponses,
            "message": (travail.erreur if travail and situation == "erreur" else "") or donnees.get("message", ""), "etapes": etapes, "actuelle": actuelle,
            "duree_s": duree, "appels_llm": max(donnees.get("appels_llm", 0), sum(e["type"] == "llm" and not e["cache"] for e in evenements)),
            "limite_llm": charger_config()["limites"]["appels_llm"], "etat": donnees}


def _pauses(evenements: list[dict]) -> float:
    """Le temps passé à attendre l'humain n'est pas du temps de calcul."""
    return sum((_heure(b) - _heure(a)).total_seconds() for a, b in zip(evenements, evenements[1:]) if b["agent"] == "humain" and b["entree"] == "reprise")

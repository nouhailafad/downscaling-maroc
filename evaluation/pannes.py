"""Six pannes réelles, provoquées sur une COPIE des données.

    1  un fichier supprimé                 4  un calcul qui déforme le changement futur
    2  des kelvins étiquetés °C            5  un modèle de langage qui invente un nombre
    3  un service qui répond « occupé »    6  un programme tué au milieu de son travail

Une étude sans panne sert de témoin. Le verdict vient ensuite d'une seule règle :

    réparée    mêmes nombres que le témoin
    signalée   d'autres nombres, et le PDF dit pourquoi
    échec      tout le reste, surtout des nombres différents sans un mot

Utilisé par scripts/pannes.py (vraies données) et tests/test_pannes.py (petites données).
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import pandas as pd
import xarray as xr

from src.agents import downscaler
from src.agents.contrats import CRITERES
from src.agents.lancement import Situation, demarrer, preparer_services, reprendre
from src.agents.redacteur import TITRES
from src.agents.superviseur import Services
from src.config import RACINE, charger_config, chemin_gcm, dossier_donnees
from src.donnees.manifeste import construire_manifeste, lire_manifeste
from src.donnees.preparation import chemin_prepare
from src.journal import lire_trace
from src.llm.client import ClientLLM
from src.llm.fournisseur import FournisseurIndisponible, Reponse, cles_par_nom, fournisseur_reel

DEMANDE = "Comment vont évoluer les canicules à Agadir vers 2050 ?"
VARIABLE = "tasmax"
FUTUR = ("ssp585", 2041, 2060)
MENSONGE = "873 jours"                    # un nombre qui n'existe nulle part dans les calculs
SIGNAL_FAUX_C = 2.0                       # la limite est 0,30 °C
ATTENTE_VICTIME_S = 300
MARGE_DISQUE = 1.2


# ---------------------------------------------------------------- la copie

def _a_copier(source: Path) -> list[Path]:
    """Tout, sauf les grosses séries corrigées : elles peuvent être recalculées."""
    return [p for p in sorted(source.rglob("*")) if p.is_file() and p.suffix != ".tmp" and not (p.parent.name == "corrige" and p.suffix == ".nc")]


def _etat(p: Path) -> tuple[int, int]:
    s = p.stat()
    return s.st_size, s.st_mtime_ns


def copier_donnees(source: Path, copie: Path) -> float:
    """Copie vraie, fichier par fichier, avec les mêmes dates : les calculs déjà faits restent valables. Renvoie la taille en Go."""
    fichiers = _a_copier(source)
    taille, libre = sum(p.stat().st_size for p in fichiers), shutil.disk_usage(copie.parent).free
    if taille * MARGE_DISQUE > libre:
        raise OSError(f"Pas assez de place : la copie demande {taille / 1e9:.1f} Go, il reste {libre / 1e9:.1f} Go sur le disque.")
    remettre(source, copie)
    return taille / 1e9


def remettre(source: Path, copie: Path) -> list[str]:
    """Remet la copie comme l'original. Renvoie les fichiers réparés."""
    refaits = []
    for p in _a_copier(source):
        cible = copie / p.relative_to(source)
        if not cible.exists() or _etat(cible) != _etat(p):
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, cible)
            refaits.append(p.relative_to(source).as_posix())
    return refaits


def empreinte(dossier: Path) -> str:
    """Nom, taille et date de chaque fichier. Si un seul change, l'empreinte change."""
    lignes = [(p.relative_to(dossier).as_posix(), *_etat(p)) for p in sorted(dossier.rglob("*")) if p.is_file()]
    return hashlib.sha256(json.dumps(lignes).encode()).hexdigest()


@contextmanager
def donnees_dans(copie: Path) -> Iterator[None]:
    """Pendant ce bloc, tout le projet lit la copie. Les programmes lancés d'ici aussi."""
    with mock.patch.dict(os.environ, {"COPIE_DONNEES": str(copie)}):
        yield


# ---------------------------------------------------------------- une étude, et ce qu'on en retient

@dataclass
class Constat:
    numero: str
    panne: str
    attendu: str
    verdict: str = "échec"
    observe: list[str] = field(default_factory=list)
    trace: list[str] = field(default_factory=list)
    problemes: list[str] = field(default_factory=list)
    duree_s: float = 0.0

    def exiger(self, condition: bool, message: str) -> None:
        if not condition:
            self.problemes.append(message)


@dataclass
class Etude:
    nom: str
    situation: Situation
    dossier: Path

    @property
    def etat(self) -> dict:
        return self.situation.etat

    @property
    def retenus(self) -> list[str]:
        return [m["modele"] for m in self.etat["selection"]["retenus"]]

    @property
    def trace(self) -> list[dict]:
        return lire_trace(self.nom, self.dossier)

    def nombres(self) -> list[tuple]:
        return [(f["id"], f["indicateur"], f["scenario"], f["valeur"], f["borne_basse"], f["borne_haute"]) for f in self.etat.get("faits") or []]

    def alerte(self, morceau: str) -> str:
        """La première alerte qui contient ce morceau, ou une chaîne vide."""
        return next((a for a in self.etat.get("alertes") or [] if morceau in a), "")

    def lignes(self, *motifs: str) -> list[str]:
        """Les événements de la trace qui racontent la panne."""
        sortie = []
        for e in self.trace:
            texte = " ".join(f"{e['agent']} | {e['type']} | {e['entree'] if isinstance(e['entree'], str) else ''} | {_court(e['sortie'])}".split())
            if any(re.search(m, texte, re.I) for m in motifs):
                sortie.append(f"{e['heure'][11:19]} {texte}"[:230])
        return list(dict.fromkeys(sortie))


def _court(sortie) -> str:
    if isinstance(sortie, list):
        return " ; ".join(dict.fromkeys(x.get("message", str(x)) if isinstance(x, dict) else str(x) for x in sortie))
    return "" if isinstance(sortie, dict) else str(sortie)


def lancer(nom: str, dossier: Path, fournisseur=None) -> Etude:
    services = _services(nom, dossier, fournisseur)
    return Etude(nom, demarrer(DEMANDE, id_execution=nom, services=services, chemin_memoire=dossier / "memoire.sqlite"), dossier)


def _services(nom: str, dossier: Path, fournisseur=None) -> Services:
    services, _ = preparer_services(nom, True, dossier=dossier)
    if fournisseur is not None:
        services.client = ClientLLM(fournisseur, services.budget, None, services.journal)
    return services


def texte_du_pdf(chemin: Path) -> str:
    """Sans espaces : un retour à la ligne au milieu d'une phrase ne la cache pas."""
    from pypdf import PdfReader

    return "".join("".join(p.extract_text() for p in PdfReader(chemin).pages).split())


def conclure(c: Constat, e: Etude, temoin: Etude, doit_dire: tuple[str, ...] = ()) -> str:
    """Approuve le rapport, relit le PDF publié, puis juge. Renvoie le texte du PDF."""
    c.exiger(e.situation.attend_humain, f"l'étude n'arrive pas jusqu'à l'humain : {e.etat.get('statut')}, {e.etat.get('message', '')}")
    if not e.situation.attend_humain:
        return ""
    e.situation = reprendre(e.nom, "approuver", par="Essai", services=_services(e.nom, e.dossier), chemin_memoire=e.dossier / "memoire.sqlite")
    c.exiger(e.etat["statut"] == "publie", "le rapport n'est pas publié")
    pdf = texte_du_pdf(e.dossier / e.nom / "rapport.pdf")
    dites = []
    for morceau in doit_dire:
        a = e.alerte(morceau)
        c.exiger(bool(a), f"aucune alerte ne parle de « {morceau} »")
        c.exiger(bool(a) and "".join(a.split()) in pdf, f"le PDF ne dit pas : « {a or morceau} »")
        dites.append(a)
    c.observe += [f"Le rapport dit : « {a} »" for a in dites if a]
    identiques = e.nombres() == temoin.nombres()
    c.observe.append("Les nombres sont ceux du témoin." if identiques else "Les nombres changent.")
    c.exiger(identiques or bool(dites), "les nombres changent et le rapport ne le dit pas")
    c.verdict = "échec" if c.problemes else "réparée" if identiques else "signalée"
    return pdf


# ---------------------------------------------------------------- 1 et 2 : des données abîmées

def fichier_supprime(c: Constat, dossier: Path, temoin: Etude) -> None:
    modele = temoin.retenus[1]
    chemin = chemin_prepare(modele, VARIABLE, *FUTUR)
    chemin.unlink()
    e = lancer("panne_1", dossier)
    c.exiger(modele not in e.retenus, f"{modele} est encore utilisé")
    c.exiger(len(e.retenus) == len(temoin.retenus), f"{len(e.retenus)} modèles au lieu de {len(temoin.retenus)}")
    c.observe.append(f"Supprimé : {chemin.name}. Modèles utilisés : {', '.join(e.retenus)}.")
    conclure(c, e, temoin, (f"Modèle remplacé : {modele}",))
    c.trace = e.lignes("de données manqu", "remplacé", "suspect")


def etiqueter_en_celsius(chemin: Path) -> float:
    """Le fichier garde ses kelvins, mais annonce des °C. L'empreinte notée à l'extraction est changée aussi : l'erreur vient de la source."""
    with xr.open_dataset(chemin) as ds:
        ds = ds.load()
    ds[VARIABLE].attrs["units"] = "degC"
    provisoire = chemin.with_suffix(".tmp")
    ds.to_netcdf(provisoire)
    os.replace(provisoire, chemin)
    liste = chemin.parent / "manifeste_extraction.csv"
    if liste.exists():
        t = pd.read_csv(liste, dtype=str, keep_default_na=False)
        noms = [f"{r.modele}_{r.variable}_{r.experience}_{r.debut}_{r.fin}.nc" for r in t.itertuples()]
        t.loc[[n == chemin.name for n in noms], "empreinte"] = hashlib.sha256(chemin.read_bytes()).hexdigest()[:16]
        t.to_csv(liste, index=False)
    return float(ds[VARIABLE].mean())


def kelvins(c: Constat, dossier: Path, temoin: Etude) -> None:
    modele = temoin.retenus[0]
    chemin, prepare = chemin_gcm(modele, VARIABLE, *FUTUR), chemin_prepare(modele, VARIABLE, *FUTUR)
    moyenne = etiqueter_en_celsius(chemin)
    construire_manifeste()
    m = lire_manifeste()
    ligne = m[(m.source == modele) & (m.variable == VARIABLE) & (m.experience == FUTUR[0]) & (m.debut == FUTUR[1])].iloc[0]
    c.exiger(ligne.statut == "casse" and "kelvins" in ligne.raisons, f"le contrôle qualité a laissé passer le fichier : {ligne.statut}")
    c.exiger(not prepare.exists(), "le fichier refusé peut encore être lu par les agents")
    c.observe.append(f"{chemin.name} annonce des °C, avec une moyenne de {moyenne:.0f}. Contrôle qualité : « {ligne.raisons} »")
    e = lancer("panne_2", dossier)
    c.exiger(modele not in e.retenus, f"{modele} est encore utilisé")
    conclure(c, e, temoin, (f"Modèle remplacé : {modele}",))
    c.trace = e.lignes("remplacé", "suspect")


# ---------------------------------------------------------------- 3 : le modèle de langage ne répond plus

@contextmanager
def service_occupe() -> Iterator[list[float]]:
    """Un vrai petit serveur, sur cet ordinateur, qui répond toujours « 503, occupé ». Gemini n'est jamais appelé."""
    demandes: list[float] = []

    class Occupe(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            demandes.append(time.monotonic())
            corps = b'{"error": {"message": "The model is overloaded.", "code": 503}}'
            self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def log_message(self, *a) -> None:
            pass
    serveur = ThreadingHTTPServer(("127.0.0.1", 0), Occupe)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    reglages = charger_config()["llm"]
    try:
        with mock.patch.dict(reglages, {"base_url": f"http://127.0.0.1:{serveur.server_port}/"}), \
                mock.patch.dict(os.environ, {**dict.fromkeys(cles_par_nom(), ""), reglages["variable_cle"]: "cle-sans-valeur", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}):
            yield demandes
    finally:
        serveur.shutdown()
        serveur.server_close()


def service_en_panne(c: Constat, dossier: Path, temoin: Etude) -> None:
    with service_occupe() as demandes:
        debut = time.monotonic()
        e = lancer("panne_3", dossier, fournisseur_reel())
        duree = time.monotonic() - debut
    pauses = [round(b - a) for a, b in zip(demandes, demandes[1:], strict=False)][:3]
    c.exiger(len(demandes) >= 4, f"{len(demandes)} demande(s) seulement : le système abandonne trop tôt")
    c.exiger(len(demandes) <= charger_config()["limites"]["appels_llm"], f"{len(demandes)} demandes : le budget est dépassé")
    c.observe.append(f"{len(demandes)} demandes refusées, {duree:.0f} s en tout. Attentes avant les nouveaux essais : {', '.join(f'{p} s' for p in pauses)}, puis un seul essai par étape.")
    conclure(c, e, temoin, ("Plan fait par les règles par défaut", "écrite par le code"))
    c.trace = e.lignes("Fournisseur occupé", r"superviseur \| alerte \| plan", r"règle par défaut", "écrite par le code")


# ---------------------------------------------------------------- 4 : une méthode qui n'est plus acceptable

def methode_refusee(c: Constat, dossier: Path, temoin: Etude) -> None:
    """Dans les calculs gardés, la méthode choisie par le témoin déforme maintenant le changement futur de 2 °C."""
    methode = temoin.etat["choix_methodes"][VARIABLE]["methode"]
    touches = 0
    for modele in temoin.retenus:
        for p in (dossier_donnees() / "corrige").glob(f"validation_{modele}_{VARIABLE}_{methode}_*.json"):
            mesures = json.loads(p.read_text(encoding="utf-8"))
            p.write_text(json.dumps({**mesures, "ecart_signal": SIGNAL_FAUX_C}), encoding="utf-8")
            touches += 1
    c.exiger(touches >= len(temoin.retenus), "les calculs à abîmer sont introuvables")
    e = lancer("panne_4", dossier)
    nouvelle = e.etat["choix_methodes"][VARIABLE]["methode"]
    refus = next(x["barrieres"] for x in e.etat["scores"][VARIABLE] if x["methode"] == methode)
    c.exiger(nouvelle != methode, f"{methode} est encore choisie")
    c.observe.append(f"{methode} : « {refus} ». Méthode choisie à la place : {nouvelle}.")
    conclure(c, e, temoin, (f"méthode {methode} refusée",))
    c.trace = e.lignes(r"downscaler \| (?:decision|alerte)")


# ---------------------------------------------------------------- 5 : un nombre inventé

class LLMMenteur:
    """Répond comme le témoin, sauf le Rédacteur. Section « Température » : il ment une fois, puis se corrige. « Résumé » : il ment toujours."""

    modeles = ["menteur"]

    def __init__(self, temoin: dict) -> None:
        self.temoin, self.mensonges = temoin, 0

    def completer(self, systeme, utilisateur, temperature=0.2, *, agent="", avant_requete=lambda: None, **k) -> Reponse:
        avant_requete()
        t = self.temoin
        if agent == "superviseur":
            objet = t["plan"]
        elif agent == "downscaler":
            objet = t["choix_methodes"][VARIABLE]
        elif agent == "evaluateur":
            objet = {k: v for k, v in t["bilan"].items() if k != "auteur"}
        elif agent == "redacteur":
            objet = self._section(utilisateur)
        elif agent == "verificateur":
            objet = {"grille": {s: dict.fromkeys(CRITERES, 1) for s in t["brouillon"]}, "erreurs": []}
        else:
            raise FournisseurIndisponible(f"agent « {agent} » non prévu")
        return Reponse(json.dumps(objet, ensure_ascii=False), 0, "menteur")

    def _section(self, message: str) -> dict:
        debut = message.split("Objectif")[0]
        nom = next(n for n in self.temoin["brouillon"] if TITRES[n] in debut)
        section = {k: v for k, v in self.temoin["brouillon"][nom].items() if k != "auteur"}
        if nom == "resume" or (nom == "temperature" and "Erreurs :" not in message):
            self.mensonges += 1
            section = {**section, "paragraphes": [re.sub(r"\{\{F\d{3}\}\}", MENSONGE, p, count=1) for p in section["paragraphes"]]}
        return section


def nombre_invente(c: Constat, dossier: Path, temoin: Etude) -> None:
    menteur = LLMMenteur(temoin.etat)
    e = lancer("panne_5", dossier, menteur)
    refus = e.lignes(r"refusée par le gardien.*873")
    c.exiger(menteur.mensonges >= 2 and len(refus) >= 2, "les mensonges n'ont pas été vus")
    auteurs = {n: s["auteur"] for n, s in e.etat["brouillon"].items()}
    c.exiger(auteurs.get("temperature") == "agent", "l'agent devait corriger lui-même la section Température")
    c.exiger(auteurs.get("resume") == "code", "le code devait écrire le Résumé à la place de l'agent")
    c.observe.append(f"« {MENSONGE} » écrit {menteur.mensonges} fois. Température : corrigée par l'agent. Résumé : l'agent insiste, le code écrit à sa place.")
    pdf = conclure(c, e, temoin, ("Section « Résumé » écrite par le code",))
    c.exiger("873" not in pdf, "le nombre inventé est dans le PDF publié")
    c.observe.append("Le nombre inventé n'est pas dans le PDF.")
    if c.problemes:
        c.verdict = "échec"
    c.trace = e.lignes(r"refusée par le gardien.*873", r"erreur\(s\) dans le texte", "écrite par le code")


# ---------------------------------------------------------------- 6 : un programme tué

def victime(dossier: Path) -> None:
    """Appelé par le programme sacrifié : il travaille normalement, puis s'arrête au milieu du Downscaler pour laisser le temps de le tuer."""
    vrai = downscaler.tableau_scores

    def tableau(*a, **k):
        t = vrai(*a, **k)
        provisoire = dossier / "au_milieu.tmp"
        provisoire.write_text(str(os.getpid()), encoding="utf-8")
        os.replace(provisoire, dossier / "au_milieu.txt")
        time.sleep(ATTENTE_VICTIME_S)
        return t
    downscaler.tableau_scores = tableau
    lancer("panne_6", dossier)


def programme_tue(c: Constat, dossier: Path, temoin: Etude, commande: list[str] | None = None) -> None:
    commande = commande or [sys.executable, str(RACINE / "scripts" / "pannes.py"), "--victime"]
    marque, sortie = dossier / "au_milieu.txt", dossier / "victime.txt"
    marque.unlink(missing_ok=True)
    with open(sortie, "wb") as f:
        p = subprocess.Popen([*commande, str(dossier)], cwd=RACINE, stdout=f, stderr=f, env={**os.environ, "PYTHONUTF8": "1"})
        limite = time.monotonic() + ATTENTE_VICTIME_S
        while not marque.exists() and p.poll() is None and time.monotonic() < limite:
            time.sleep(0.1)
        if not marque.exists():
            p.kill()
            p.wait()
            raise RuntimeError(f"Le programme à tuer n'est pas arrivé au Downscaler : {sortie.read_text(encoding='utf-8', errors='replace')[-500:]}")
        numero = int(marque.read_text(encoding="utf-8"))
        with contextlib.suppress(OSError):                      # il est peut-être déjà mort
            os.kill(numero, getattr(signal, "SIGKILL", signal.SIGTERM))         # sous Windows, SIGTERM arrête aussi sans prévenir
        with contextlib.suppress(OSError):
            p.kill()
        p.wait(timeout=30)
    avant = lire_trace("panne_6", dossier)
    c.exiger(not any(e["agent"] == "downscaler" and e["entree"] == "nœud terminé" for e in avant), "le Downscaler avait déjà fini")
    s = reprendre("panne_6", services=_services("panne_6", dossier), chemin_memoire=dossier / "memoire.sqlite")
    e = Etude("panne_6", s, dossier)
    finis = [x["agent"] for x in e.trace if x["entree"] == "nœud terminé"]
    c.exiger(finis.count("collecteur") == 1, "le Collecteur a travaillé deux fois")
    c.exiger(finis.count("downscaler") == 1, "le Downscaler n'a pas fini une seule fois")
    c.observe.append(f"Programme {numero} tué pendant le Downscaler, après {len(avant)} lignes de trace. Un autre programme a repris : le Collecteur n'a pas été refait.")
    conclure(c, e, temoin)
    c.trace = e.lignes(r"collecteur \| outil", "aucune méthode choisie", "après un arrêt", r"downscaler \| (?:outil|decision)")


# ---------------------------------------------------------------- tout jouer

PANNES: dict[str, tuple[str, str, Callable]] = {
    "1": ("Fichier d'un modèle supprimé", "Remplaçant, et alerte dans le rapport", fichier_supprime),
    "2": ("Kelvins étiquetés °C", "Fichier refusé et mis à l'écart", kelvins),
    "3": ("Modèle de langage toujours occupé", "Attentes, puis règles par défaut", service_en_panne),
    "4": ("Méthode de correction sous une barrière", "Autre méthode, et alerte", methode_refusee),
    "5": ("Nombre inventé dans le brouillon", "Détecté, puis réécrit", nombre_invente),
    "6": ("Programme tué pendant le Downscaler", "Reprise au dernier point", programme_tue),
}


def jouer(numero: str, dossier: Path, temoin: Etude, **options) -> Constat:
    """Une panne. Un plantage est aussi un constat : c'est justement ce qu'on cherche."""
    panne, attendu, provoquer = PANNES[numero]
    c, debut = Constat(numero, panne, attendu), time.monotonic()
    try:
        provoquer(c, dossier, temoin, **options)
    except Exception as e:
        c.verdict = "échec"
        c.problemes.append(f"plantage, {type(e).__name__} : {e}")
    c.duree_s = round(time.monotonic() - debut, 1)
    return c

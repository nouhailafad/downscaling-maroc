"""Sept situations difficiles pour le système d'agents, avec les vrais calculs.

Chaque scénario provoque une panne, laisse les agents travailler, puis vérifie des règles simples.
Utilisé par scripts/scenarios.py (vraies données) et tests/test_scenarios.py (petites données).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from unittest import mock

from src.agents import collecteur, downscaler
from src.agents.demandes import plan_par_regles
from src.agents.lancement import Situation, demarrer, preparer_services, reprendre
from src.agents.superviseur import Services
from src.config import RACINE, charger_config
from src.journal import lire_trace
from src.llm.client import Budget, ClientLLM
from src.llm.fournisseur import FournisseurIndisponible, Reponse
from src.science.choix import choisir_par_regle

DEMANDE = "Comment vont évoluer la chaleur et la pluie à Agadir en fin de siècle ?"
CODE_TUE = 9


# ---------------------------------------------------------------- pannes

@contextmanager
def modeles_illisibles(*noms: str) -> Iterator[None]:
    """Pendant l'exécution, tout calcul qui touche à ces modèles échoue. Aucun fichier n'est modifié."""
    vrai_tableau, vrai_valider = downscaler.tableau_scores, downscaler.valider

    def tableau(variable, modeles, *a, **k):
        if set(modeles) & set(noms):
            raise OSError("fichier NetCDF illisible (panne simulée)")
        return vrai_tableau(variable, modeles, *a, **k)

    def valider(modele, *a, **k):
        if modele in noms:
            raise OSError("fichier NetCDF illisible (panne simulée)")
        return vrai_valider(modele, *a, **k)
    with mock.patch.object(downscaler, "tableau_scores", tableau), mock.patch.object(downscaler, "valider", valider):
        yield


@contextmanager
def barriere_durcie(variable: str, competence: float) -> Iterator[None]:
    """Demande une compétence que rien ne peut atteindre."""
    seuils = charger_config()["validation"]["seuils"][variable]
    with mock.patch.dict(seuils, {"competence_min": competence}):
        yield


class LLMMuet:
    """Fournisseur qui ne répond jamais."""

    modeles = ["muet"]

    def completer(self, *a, avant_requete=lambda: None, requete_perdue=lambda: None, **k):
        avant_requete()
        requete_perdue()
        raise FournisseurIndisponible("aucune réponse (panne simulée)")


class LLMSimule:
    """Fournisseur qui répond comme les règles par défaut, au bon format. Il sert à compter les requêtes sans réseau."""

    modeles = ["simule"]

    def completer(self, systeme, utilisateur, temperature=0.2, *, agent="", avant_requete=lambda: None, **k):
        avant_requete()
        if agent == "superviseur":
            objet = plan_par_regles(DEMANDE)
        elif agent == "collecteur":
            objet = collecteur.choisir_par_regle(collecteur.lire_candidats(), charger_config()["nombre_modeles_retenus"])[0]
        elif agent == "downscaler":
            variable = re.search(r"Variable : (\w+)", utilisateur)[1]
            modeles = [m.modele for m in collecteur.choisir_par_regle(collecteur.lire_candidats(), charger_config()["nombre_modeles_retenus"])[0].retenus]
            objet = choisir_par_regle(downscaler.tableau_scores(variable, modeles), variable)
        else:
            raise FournisseurIndisponible(f"agent « {agent} » non simulé")
        return Reponse(json.dumps(objet.model_dump(by_alias=True), ensure_ascii=False), 0, "simule")


# ---------------------------------------------------------------- jouer un scénario

@dataclass
class Resultat:
    nom: str
    situation: Situation
    trace: list[dict]
    problemes: list[str] = field(default_factory=list)

    def exiger(self, condition: bool, message: str) -> None:
        if not condition:
            self.problemes.append(message)

    @property
    def retenus(self) -> list[str]:
        return [m["modele"] for m in (self.situation.etat.get("selection") or {}).get("retenus", [])]

    def alerte(self, morceau: str) -> bool:
        return any(morceau in a for a in self.situation.etat.get("alertes", []))

    def passages(self, agent: str) -> int:
        """Combien de fois cet agent a terminé son travail."""
        return sum(e["agent"] == agent and e["entree"] == "nœud terminé" for e in self.trace)


def _services(nom: str, dossier: Path, fournisseur=None, budget: int | None = None) -> Services:
    services, _ = preparer_services(nom, True, dossier=dossier)
    if budget is not None:
        services.budget = Budget(budget)
    if fournisseur is not None:
        services.client = ClientLLM(fournisseur, services.budget, None, services.journal)
    return services


def _lancer(nom: str, dossier: Path, services: Services | None = None, modeles: list[str] | None = None) -> Resultat:
    s = demarrer(DEMANDE, id_execution=nom, modeles=modeles, rechoisir=True, services=services or _services(nom, dossier), chemin_memoire=dossier / "memoire.sqlite")
    return Resultat(nom, s, lire_trace(nom, dossier))


def controles_communs(r: Resultat, dossier: Path) -> None:
    """Vrai dans TOUTES les situations."""
    e, limites = r.situation.etat, charger_config()["limites"]
    r.exiger(r.situation.finie or r.situation.attend_humain, "l'exécution n'est ni finie ni en pause")
    r.exiger(e.get("appels_llm", 0) <= limites["appels_llm"], "trop d'appels au modèle de langage")
    maximum = {"modele": "essais_modele", "methode": "essais_methode", "redaction": "essais_redaction", "imprevu": "essais_imprevu", "humain": "corrections_humaines"}
    for boucle, n in (e.get("essais") or {}).items():
        r.exiger(n <= limites[maximum[boucle]], f"boucle {boucle} : {n} essais")
    r.exiger(len(json.dumps(e)) < 200_000, "l'état est trop gros")
    if r.situation.attend_humain:
        r.exiger(set(e["choix_methodes"]) == set(e["plan"]["variables"]), "une variable n'a pas de méthode")
        r.exiger(len(set(r.retenus)) == len(r.retenus), "un modèle est retenu deux fois")
        r.exiger(set(e["brouillon"]) >= {"resume", "incertitude"}, "le rapport est incomplet")
        r.exiger((dossier / r.nom / e["pdf"]["brouillon"]).stat().st_size > 10_000, "le brouillon PDF manque")
        p = e["plan"]
        attendus = len(p["indicateurs"]) * len(p["zones"]) * len(p["periodes"]) * len(p["scenarios"])
        r.exiger(len(e["faits"]) == attendus, f"{len(e['faits'])} faits au lieu de {attendus}")


# ---------------------------------------------------------------- les sept scénarios

def tout_va_bien(dossier: Path) -> Resultat:
    r = _lancer("s1_normal", dossier)
    r.exiger(r.situation.attend_humain and len(r.retenus) == 5, "cinq modèles et une pause attendus")
    r.exiger(not r.situation.etat.get("essais"), "aucun nouvel essai attendu")
    return r


def un_modele_casse(dossier: Path) -> Resultat:
    with modeles_illisibles("EC-Earth3"):
        r = _lancer("s2_un_casse", dossier)
    r.exiger("EC-Earth3" not in r.retenus and len(r.retenus) == 5, "un remplaçant était attendu")
    r.exiger(r.situation.etat["essais"] == {"modele": 1} and r.passages("collecteur") == 2, "un seul remplacement attendu")
    r.exiger(r.alerte("Modèle remplacé : EC-Earth3"), "alerte de remplacement absente")
    return r


def deux_modeles_casses(dossier: Path) -> Resultat:
    with modeles_illisibles("EC-Earth3", "IPSL-CM6A-LR"):
        r = _lancer("s3_deux_casses", dossier)
    r.exiger(not {"EC-Earth3", "IPSL-CM6A-LR"} & set(r.retenus) and len(r.retenus) >= 3, "au moins trois modèles sains attendus")
    r.exiger(r.alerte("moins varié"), "la diversité perdue n'est pas annoncée")
    return r


def methode_refusee(dossier: Path) -> Resultat:
    """Avec un seul modèle : chaque réglage demande un nouveau calcul."""
    with barriere_durcie("pr", 0.95):
        r = _lancer("s4_methode", dossier, modeles=[charger_config()["modele_socle"]])
    choix = r.situation.etat["choix_methodes"]
    r.exiger(r.situation.etat["essais"] == {"methode": 2}, "deux réglages devaient être essayés")
    r.exiger(choix["pr"]["methode"] == "interpolation" and r.alerte("pr : aucune méthode acceptée"), "repli et alerte attendus pour la pluie")
    r.exiger(choix["tasmax"]["methode"] != "interpolation", "la température ne devait pas changer")
    return r


def llm_muet(dossier: Path) -> Resultat:
    r = _lancer("s5_llm_muet", dossier, _services("s5_llm_muet", dossier, LLMMuet()))
    r.exiger(r.situation.attend_humain, "les règles par défaut devaient finir le travail")
    r.exiger(r.situation.etat["appels_llm"] == 0, "une requête perdue ne compte pas")
    r.exiger(r.alerte("Plan fait par les règles par défaut") and r.alerte("Modèles choisis par la règle par défaut"), "alertes absentes")
    return r


def budget_de_trois(dossier: Path) -> Resultat:
    r = _lancer("s6_budget", dossier, _services("s6_budget", dossier, LLMSimule(), budget=3))
    r.exiger(r.situation.attend_humain and r.situation.etat["appels_llm"] == 3, "exactement trois appels attendus")
    r.exiger(r.alerte("budget de requêtes épuisé"), "l'alerte de budget est absente")
    return r


def tuer_puis_reprendre(dossier: Path, lanceur: list[str] | None = None) -> Resultat:
    """Un autre programme meurt au milieu du Downscaler. Celui-ci reprend, sans refaire le Collecteur."""
    nom = "s7_reprise"
    lanceur = lanceur or [sys.executable, str(RACINE / "scripts" / "scenarios.py"), "--mourir"]
    p = subprocess.run([*lanceur, str(dossier)], cwd=RACINE, capture_output=True, env={**os.environ, "PYTHONUTF8": "1"})
    if p.returncode != CODE_TUE:
        raise RuntimeError(f"Le programme devait être tué : {p.stderr.decode('utf-8', 'replace')[-500:]}")
    s = reprendre(nom, services=_services(nom, dossier), chemin_memoire=dossier / "memoire.sqlite")
    r = Resultat(nom, s, lire_trace(nom, dossier))
    r.exiger(s.attend_humain, "l'exécution devait aller jusqu'à la pause")
    r.exiger(r.passages("collecteur") == 1 and r.passages("downscaler") == 1, "un travail déjà fait a été refait")
    return r


def mourir(dossier: Path) -> None:
    """Appelé par le programme sacrifié : arrêt brutal, sans aucun nettoyage, pendant le Downscaler."""
    services = _services("s7_reprise", dossier)
    services.agents["downscaler"] = lambda etat, services: os._exit(CODE_TUE)
    _lancer("s7_reprise", dossier, services)


SCENARIOS: dict[str, tuple[str, Callable[[Path], Resultat]]] = {
    "1": ("Tout va bien", tout_va_bien),
    "2": ("Un modèle cassé pendant le calcul", un_modele_casse),
    "3": ("Deux modèles cassés, les deux plus sensibles", deux_modeles_casses),
    "4": ("Aucune méthode acceptée pour la pluie", methode_refusee),
    "5": ("Le modèle de langage ne répond jamais", llm_muet),
    "6": ("Budget de trois appels seulement", budget_de_trois),
    "7": ("Programme tué, puis reprise", tuer_puis_reprendre),
}


def jouer(numero: str, dossier: Path) -> Resultat:
    """Joue un scénario et ajoute les contrôles communs. « Rien n'est recalculé » est vérifié en comptant les tableaux demandés."""
    demandes, vrai = [], downscaler.tableau_scores

    def compter(variable, modeles, *a, reglages=None, **k):
        t = vrai(variable, modeles, *a, reglages=reglages, **k)
        demandes.append((variable, tuple(modeles), json.dumps(reglages)))
        return t
    with mock.patch.object(downscaler, "tableau_scores", compter):
        r = SCENARIOS[numero][1](dossier)
    controles_communs(r, dossier)
    if numero != "6":                                    # le faux LLM du scénario 6 relit lui-même les tableaux
        r.exiger(len(demandes) == len(set(demandes)), "un même tableau de scores a été demandé deux fois")
    return r


def dossier_propre(chemin: Path) -> Path:
    shutil.rmtree(chemin, ignore_errors=True)
    chemin.mkdir(parents=True, exist_ok=True)
    return chemin

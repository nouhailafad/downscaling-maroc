"""Ce que chaque agent a fait, dit en une phrase. Aucun appel à Streamlit ici : ces fonctions se testent seules."""
from __future__ import annotations

import re
from collections import Counter

from src.agents import demandes
from src.config import charger_config

NOMS = {"superviseur": "Superviseur", "collecteur": "Collecteur", "downscaler": "Downscaler", "faits": "Calcul des changements", "evaluateur": "Évaluateur",
        "redacteur": "Rédacteur", "verificateur": "Vérificateur", "mise_en_page": "Mise en page", "approbation": "Validation humaine", "publication": "Publication", "humain": "Reprise"}
ORDRE = ("superviseur", "collecteur", "downscaler", "faits", "evaluateur", "redacteur", "verificateur", "mise_en_page", "approbation")
SANS_LLM = ("faits", "mise_en_page", "publication")      # des étapes de calcul : elles ne consultent jamais le modèle de langage
AU_TRAVAIL = {"superviseur": "lit la question et choisit la suite", "collecteur": "choisit les modèles climatiques", "downscaler": "compare les méthodes de correction",
              "faits": "mesure les changements entre 1981-2014 et le futur", "evaluateur": "cherche d'où viennent les différences", "redacteur": "écrit le texte",
              "verificateur": "relit le texte", "mise_en_page": "dessine les cartes et assemble le PDF", "publication": "publie le rapport"}
VARIABLES = {"tasmax": "température", "pr": "pluie"}
SCENARIOS = {"ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5"}
_SOURCES = {"modele": "au modèle climatique", "scenario": "au scénario d'émissions", "methode": "à la méthode de correction", "combinaisons": "à la combinaison des trois"}


def en_clair(texte: str) -> str:
    """Les raisons des agents citent des noms de fichiers : « tasmax historical » → « la température du passé »."""
    return demandes.en_clair(re.sub(r"\bstatut est casse\b", "statut est « cassé »", texte)).replace(" historical", " du passé")


def liste(mots: list[str]) -> str:
    """« a », « a et b », « a, b et c »."""
    return " et ".join([", ".join(mots[:-1]), mots[-1]] if len(mots) > 1 else mots)


def regrouper_alertes(alertes: list[str]) -> list[str]:
    """Une seule phrase quand le modèle de langage a manqué à plusieurs étapes pour la même raison."""
    motif = re.compile(r"modèle de langage \((.+)\)\.$")
    raisons = Counter(m[1] for a in alertes if (m := motif.search(a)))
    sortie = []
    for a in alertes:
        m = motif.search(a)
        if not m or raisons[m[1]] < 2:
            sortie.append(a)
        elif not any(m[1] in x for x in sortie):
            sortie.append(f"Le modèle de langage n'a pas servi à {raisons[m[1]]} étapes ({m[1]}). Les règles du programme les ont faites.")
    return sortie


def accorder(n: int, mot: str) -> str:
    return f"{n} {mot if n < 2 else ' '.join(m + 's' for m in mot.split())}"


def decimal(x: float, chiffres: int = 2) -> str:
    return f"{x:.{chiffres}f}".replace(".", ",").replace("-", "−")


def duree(secondes: float) -> str:
    if secondes < 9.95:
        return f"{decimal(secondes, 1)} s"
    if secondes < 60:
        return f"{secondes:.0f} s"
    return f"{int(secondes) // 60} min {int(secondes) % 60:02d} s"


def noms_zones(zones: list[str]) -> str:
    c = charger_config()["zones"]
    return "les six régions" if len(zones) == len(c) else liste([c[z]["nom"] for z in zones])


def _plan(plan: dict) -> str:
    if plan["hors_perimetre"]:
        return "La question sort du cadre de l'étude."
    quoi = liste([VARIABLES[v] for v in plan["variables"]])
    return f"{quoi[0].upper()}{quoi[1:]}, {noms_zones(plan['zones'])}, {liste(plan['periodes'])}."


def _methodes(maj: dict) -> str:
    if maj.get("modeles_casses"):
        return f"Modèle inutilisable : {liste(maj['modeles_casses'])}."
    par_methode: dict[str, list[str]] = {}
    for v, x in (maj.get("choix_methodes") or {}).items():
        par_methode.setdefault(x["methode"], []).append(f"la {VARIABLES[v]}")
    phrases = [f"{m} pour {liste(v)}" for m, v in par_methode.items()]
    essais = [f"réglage à essayer pour la {VARIABLES[v]} : {r[-1]}" for v, r in (maj.get("reglages_essayes") or {}).items() if r and v not in (maj.get("choix_methodes") or {})]
    return f"{', '.join([*phrases, *essais])}." if phrases or essais else "Aucune méthode acceptée."


def _incertitude(maj: dict) -> str:
    par_source: dict[str, list[str]] = {}
    for s in (maj.get("bilan") or {}).get("sources", []):
        nom = f"la {VARIABLES[s['variable']]}"
        if nom not in par_source.setdefault(s["source_dominante"], []):
            par_source[s["source_dominante"]].append(nom)
    if not par_source:
        return "Bilan d'incertitude fait."
    return "Les différences tiennent surtout " + ", ".join(f"{_SOURCES.get(k, k)} pour {liste(v)}" for k, v in par_source.items()) + "."


def _texte(maj: dict, passage: int) -> str:
    sections = list((maj.get("brouillon") or {}).values())
    code = sum(s.get("auteur") == "code" for s in sections)
    if passage > 1:
        return "Texte corrigé."
    return f"{accorder(len(sections), 'section écrite')}" + (", par le programme" if code == len(sections) else f", dont {code} par le programme" if code else "") + "."


def _verification(maj: dict) -> str:
    v = maj.get("verification") or {}
    n = len(v.get("erreurs", []))
    return (f"{accorder(n, 'erreur')} à corriger" if n else "Aucune erreur") + ("." if v.get("relu") else ", contrôle fait par le programme seul.")


def raconter(etape: dict, plan: dict | None, passage: int = 1) -> str:
    """Une phrase pour une étape finie. `passage` : la énième fois que cet agent travaille."""
    agent, maj = etape["agent"], etape["resultat"] if isinstance(etape["resultat"], dict) else {}
    if etape["type"] == "retour":
        texte = re.sub(r"(après une erreur) : \w+$", r"\1", etape["texte"])          # « OSError » n'aide pas le lecteur ; la trace le garde
        return f"{texte[0].upper()}{texte[1:]}."
    if etape["type"] == "echec":
        return "Cette étape a échoué. Le Superviseur décide de la suite."
    if etape["type"] == "humain":
        reponse = {"approuver": "Brouillon approuvé.", "corriger": "Correction demandée.", "refuser": "Brouillon refusé."}
        return reponse.get(str(etape["texte"]), "Exécution reprise après un arrêt.")
    if agent == "superviseur":
        return _plan(plan) if plan else "Plan fait."
    if agent == "collecteur":
        s = maj.get("selection") or {}
        return f"{len(s.get('retenus', []))} modèles retenus sur {len(charger_config()['modeles_candidats'])}."
    if agent == "downscaler":
        return _methodes(maj)
    if agent == "faits":
        if maj.get("modeles_casses"):
            return f"Modèle inutilisable : {liste(maj['modeles_casses'])}."
        compte = Counter(f["etiquette"] for f in maj.get("faits") or [])
        fragiles = compte["fragile"]
        return f"{accorder(sum(compte.values()), 'changement calculé')}" + (f", dont {fragiles} où les modèles ne s'accordent pas" if fragiles else "") + "."
    if agent == "evaluateur":
        return _incertitude(maj)
    if agent == "redacteur":
        return _texte(maj, passage)
    if agent == "verificateur":
        return _verification(maj)
    if agent == "mise_en_page":
        return f"Brouillon PDF, {accorder(len((maj.get('pdf') or {}).get('cartes', [])), 'figure')}."
    return maj.get("message") or "Terminé."


def appels(etape: dict) -> str:
    """Ce que l'agent a demandé au modèle de langage pendant cette étape."""
    morceaux = []
    if etape["requetes"]:
        morceaux.append(accorder(etape["requetes"], "requête"))
    if etape["gardees"]:
        morceaux.append(accorder(etape["gardees"], "réponse gardée"))
    if etape["refus"]:
        morceaux.append(accorder(etape["refus"], "réponse refusée"))
    return ", ".join(morceaux)


def a_venir(etapes: list[dict], actuelle: dict | None, situation: str) -> list[str]:
    """Les agents qui n'ont pas encore travaillé, dans l'ordre habituel."""
    if situation not in ("en_cours", "interrompue", "erreur"):
        return []
    vus = {e["agent"] for e in etapes} | ({actuelle["agent"]} if actuelle else set())
    if "publication" in vus or any(e["type"] == "humain" and e["texte"] == "approuver" for e in etapes):
        return []
    dernier = max((ORDRE.index(a) for a in vus if a in ORDRE), default=-1)
    return [a for i, a in enumerate(ORDRE) if i > dernier]

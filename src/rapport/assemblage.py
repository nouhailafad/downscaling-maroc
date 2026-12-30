"""Le rapport complet, à partir de l'état : texte final, encadrés écrits par le code, annexe des faits.

`contenu` donne les morceaux ; le PDF (étape 5.3) et la version texte utilisent les mêmes.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from src.agents.contrats import Fait, variable_de
from src.agents.etat import Etat
from src.config import charger_config
from src.periodes import futurs
from src.rapport.faits import ESPACE, SCENARIOS, _nombre, _unite, remplacer_etiquettes
from src.rapport.limites import LIMITES, UN_SEUL_MODELE
from src.rapport.methode import _LETTRES, NOMS_VARIABLES, _liste, references, texte_methode
from src.rapport.trous import TITRES
from src.science.incertitude import en_pourcents
from src.science.indices import NOMS

ORDRE = ("resume", "temperature", "pluie", "incertitude")
COLONNES_MAX = 4
DEMANDE_LONGUE = 3                                       # au-delà, le titre ne cite plus les zones


@dataclass
class Tableau:
    """Les valeurs d'une variable : une ligne par indicateur, zone par zone, une colonne par période et scénario.

    Une page n'a la place que pour quatre colonnes : avec plus de périodes, une variable a plusieurs tableaux.
    """

    variable: str
    colonnes: list[tuple[str, str]]                      # (période, scénario)
    zones: list[tuple[str, list[tuple[str, ...]]]]       # (zone, lignes) ; une ligne = libellé avec unité, puis les cellules


@dataclass
class Contenu:
    titre: str
    sous_titre: str
    demande: str
    sections: list[tuple[str, list[str]]]                # (titre, paragraphes avec les vraies valeurs)
    methode: list[str]                                   # écrite par le code
    corrections: list[tuple[str, ...]]                   # variable, méthode, note, critère le moins bien corrigé
    modeles: list[str]
    limites: list[str]
    alertes: list[str]
    hypotheses: list[str]
    references: list[str]
    tableaux: list[Tableau] = field(default_factory=list)
    sources: list[tuple[str, ...]] = field(default_factory=list)      # d'où vient l'incertitude, une ligne par variable et période
    note_sources: str = ""
    intervalle: str = ""                                 # ce que les crochets veulent dire
    erreurs: list[str] = field(default_factory=list)     # ce que la relecture n'a pas pu corriger
    annexe: list[tuple[str, ...]] = field(default_factory=list)


def empreinte(c: Contenu) -> str:
    """Résumé du contenu lu par l'humain. Le PDF publié doit avoir le même. Les alertes n'en font pas partie : elles peuvent s'ajouter."""
    tout = [c.titre, c.demande, c.sections, c.methode, c.corrections, c.modeles, c.limites, c.erreurs, c.annexe, c.sources, c.note_sources]
    return hashlib.sha256(json.dumps(tout, ensure_ascii=False).encode()).hexdigest()[:16]


def _cellule(f: Fait) -> str:
    """« −26 [−47 ; −1] » ; une croix si les modèles ne s'accordent pas. L'unité est dans la première colonne."""
    texte = _nombre(f.valeur, f.unite, True)
    if f.borne_basse is not None:
        texte += f" [{_nombre(f.borne_basse, f.unite, True)}{ESPACE};{ESPACE}{_nombre(f.borne_haute, f.unite, True)}]"
    return texte + ("†" if f.etiquette == "fragile" else "")


def _tableaux(faits: list[Fait]) -> list[Tableau]:
    noms, sortie = charger_config()["zones"], []
    for v in dict.fromkeys(variable_de(f.indicateur) for f in faits):
        siens = {(f.zone, f.indicateur, f.periode, f.scenario): f for f in faits if variable_de(f.indicateur) == v}
        periodes, scenarios = sorted({k[2] for k in siens}), sorted({k[3] for k in siens})
        pas = max(1, COLONNES_MAX // len(scenarios))                       # les scénarios d'une période restent côte à côte
        for debut in range(0, len(periodes), pas):
            futurs = [(p, s) for p in periodes[debut:debut + pas] for s in scenarios if any(k[2:] == (p, s) for k in siens)]
            zones = []
            for z in dict.fromkeys(k[0] for k in siens):
                lignes = []
                for i in dict.fromkeys(k[1] for k in siens if k[0] == z):
                    cases = [siens.get((z, i, p, s)) for p, s in futurs]
                    unite = next(f.unite for f in cases if f)
                    lignes.append((f"{NOMS[i]} ({unite})", *(_cellule(f) if f else "-" for f in cases)))
                zones.append((noms[z]["nom"], lignes))
            sortie.append(Tableau(v, [(p, SCENARIOS[s]) for p, s in futurs], zones))
    return sortie


def valeur_signee(f: Fait) -> str:
    """Dans un tableau, il n'y a pas de verbe : chaque nombre garde son signe."""
    principal = f"{_nombre(f.valeur, f.unite, True)}{ESPACE}{_unite(f.valeur, f.unite)}"
    if f.borne_basse is None:
        return principal
    return f"{principal} (entre {_nombre(f.borne_basse, f.unite, True)} et {_nombre(f.borne_haute, f.unite, True)}{ESPACE}{_unite(f.borne_haute, f.unite)})"


ENTETES_SOURCES = ["Variable", "Période", "Modèle", "Scénario", "Méthode", "Combinaisons", "Source principale"]
_COURT = {"modele": "Modèle", "scenario": "Scénario", "methode": "Méthode", "combinaisons": "Combinaisons"}


def _sources(incertitude: list[dict]) -> tuple[list[tuple[str, ...]], str]:
    lignes = []
    for x in incertitude:
        parts = en_pourcents(x["parts"])
        lignes.append((NOMS_VARIABLES[x["variable"]], x["periode"], *(f"{parts[s]}{ESPACE}%" for s in _COURT), _COURT[x["dominante"]] + ("" if x["nette"] else ", de peu")))
    if not lignes:
        return [], ""
    note = f"Part de chaque source dans les différences entre les résultats, en moyenne sur les zones et les indicateurs demandés. On compare les modèles, les deux scénarios et les méthodes {', '.join(incertitude[0]['methodes'])}. Ces parts décrivent cet ensemble de simulations, pas une probabilité. Décomposition de la variance dans l'esprit de Hawkins et Sutton (2009)."
    changees = [f"{NOMS_VARIABLES[x['variable']].lower()} {x['periode']} : {_COURT[x['dominante_sans_eqm']].lower()}" for x in incertitude if x["dominante_sans_eqm"] not in (None, x["dominante"])]
    if changees:
        note += f" Sans la méthode EQM, la source principale change pour : {', '.join(changees)}."
    elif all(x["dominante_sans_eqm"] for x in incertitude):
        note += " Sans la méthode EQM, la source principale reste la même."
    return lignes, note


def _quand(periodes: list[str]) -> str:
    """« 2041-2060 et 2081-2100 », ou « de 2021 à 2100 » quand au moins trois périodes se suivent."""
    tri = [p for p in futurs() if p in periodes]
    rangs = [list(futurs()).index(p) for p in tri]
    suivies = len(tri) > 2 and rangs[-1] - rangs[0] == len(tri) - 1
    return f"de {futurs()[tri[0]][0]} à {futurs()[tri[-1]][1]}" if suivies else _liste(periodes)


def _titre(etat: Etat) -> tuple[str, str]:
    plan, zones = etat["plan"], charger_config()["zones"]
    ou = _liste([zones[z]["nom"] for z in plan["zones"]]) if len(plan["zones"]) <= DEMANDE_LONGUE else f"{_LETTRES[len(plan['zones'])]} régions du Maroc"
    quoi = _liste([{"tasmax": "température maximale", "pr": "précipitations"}[v] for v in plan["variables"]])
    return f"Projections climatiques : {ou}", f"{quoi[0].upper()}{quoi[1:]}, {_quand(plan['periodes'])}, par rapport à {charger_config()['periodes']['passe'][0]}-{charger_config()['periodes']['passe'][1]}"


def _corrections(etat: Etat) -> list[tuple[str, ...]]:
    """Variable, méthode, note, et le critère le moins bien corrigé, déjà trouvé par le code du Downscaler."""
    lignes = []
    for v, c in etat["choix_methodes"].items():
        faible = re.search(r": (?:le |la |les )?(.+), compétence ([\d,−-]+)", c["reserve"] or "")
        lignes.append((NOMS_VARIABLES[v], c["methode"], f"{c['scores_cites']['global']:.2f}".replace(".", ","), f"{faible[1]} ({faible[2]})" if faible else c["reserve"] or "-"))
    return lignes


def contenu(etat: Etat) -> Contenu:
    faits = [Fait.model_validate(f) for f in etat["faits"]]
    zones, seul = charger_config()["zones"], len(etat["selection"]["retenus"]) == 1
    brouillon = etat["brouillon"]
    erreurs = [f"{e['critere']} : « {e['phrase']} »" if e["phrase"] else e["correction"] for e in (etat.get("verification") or {}).get("erreurs", [])]
    sources, note = _sources(etat.get("incertitude") or [])
    titre, sous_titre = _titre(etat)
    return Contenu(
        titre=titre, sous_titre=sous_titre, demande=etat["demande"], sources=sources, note_sources=note,
        intervalle="10e et 90e centiles des modèles et des méthodes de correction" if sources else "10e et 90e centiles des modèles",
        sections=[(TITRES[s], [remplacer_etiquettes(p, faits) for p in brouillon[s]["paragraphes"]]) for s in ORDRE if s in brouillon],
        methode=texte_methode(etat), corrections=_corrections(etat), references=references(etat), modeles=[m["modele"] for m in etat["selection"]["retenus"]],
        limites=[*LIMITES, *([UN_SEUL_MODELE] if seul else [])], alertes=list(etat.get("alertes", [])), hypotheses=list(etat["plan"]["hypotheses"]),
        erreurs=[remplacer_etiquettes(e, faits) for e in erreurs], tableaux=_tableaux(faits),
        annexe=[(f.id, zones[f.zone]["nom"], NOMS[f.indicateur], f.periode, SCENARIOS[f.scenario], valeur_signee(f), f.accord or "-") for f in faits])


ENTETES_CORRECTIONS = ["Variable", "Méthode", "Note (0 à 1)", "Critère le moins bien corrigé"]


def en_texte(c: Contenu) -> str:
    """Version Markdown, pour lire le rapport sans PDF."""
    def tableau(entetes: list[str], lignes: list[tuple[str, ...]]) -> list[str]:
        return ["| " + " | ".join(entetes) + " |", "|" + "---|" * len(entetes), *("| " + " | ".join(x) + " |" for x in lignes), ""]
    lignes = [f"# {c.titre}", "", c.sous_titre, "", f"Question posée : {c.demande}", ""]
    for i, (titre, paragraphes) in enumerate(c.sections):
        lignes += [f"## {titre}", "", *(x for p in paragraphes for x in (p, ""))]
        if titre == TITRES["incertitude"] and c.sources:
            lignes += [*tableau(ENTETES_SOURCES, c.sources), c.note_sources, ""]
        if i == 0:
            lignes += ["## Données et méthode", "", *(x for p in c.methode for x in (p, "")), *tableau(ENTETES_CORRECTIONS, c.corrections)]
    lignes += ["## Limites", "", *(f"- {x}" for x in c.limites), ""]
    for titre, liste in (("Choix faits pour répondre", c.hypotheses), ("Avertissements", c.alertes), ("Défauts connus du texte", c.erreurs)):
        if liste:
            lignes += [f"## {titre}", "", *(f"- {x}" for x in liste), ""]
    lignes += ["## Références", "", *(f"- {re.sub('</?i>', '', x)}" for x in c.references), ""]
    lignes += ["## Annexe : tous les résultats", "", *tableau(["Id", "Zone", "Indicateur", "Période", "Scénario", "Changement", "Accord"], c.annexe)]
    return "\n".join(lignes)

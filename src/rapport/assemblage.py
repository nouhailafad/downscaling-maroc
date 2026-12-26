"""Le rapport complet, à partir de l'état : texte final, encadrés écrits par le code, annexe des faits.

`contenu` donne les morceaux ; le PDF (étape 5.3) et la version texte utilisent les mêmes.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from src.agents.contrats import Fait
from src.agents.etat import Etat
from src.config import charger_config
from src.rapport.faits import ESPACE, SCENARIOS, _nombre, _unite, remplacer_etiquettes
from src.rapport.limites import LIMITES, UN_SEUL_MODELE
from src.rapport.trous import TITRES
from src.science.incertitude import en_pourcents
from src.science.indices import JOURS_CANICULE, NOMS

ORDRE = ("resume", "temperature", "pluie", "incertitude", "methode")
NOMS_VARIABLES = {"tasmax": "Température", "pr": "Pluie"}


@dataclass
class Contenu:
    demande: str
    sections: list[tuple[str, list[str]]]                # (titre, paragraphes avec les vraies valeurs)
    methodes: list[str]                                  # encadré : méthode et note de chaque variable
    modeles: list[str]
    limites: list[str]
    alertes: list[str]
    hypotheses: list[str]
    sources: list[tuple[str, ...]] = field(default_factory=list)      # d'où vient l'incertitude, une ligne par variable et période
    note_sources: str = ""
    definitions: list[str] = field(default_factory=list)
    intervalle: str = ""                                 # ce que les parenthèses de l'annexe veulent dire
    erreurs: list[str] = field(default_factory=list)     # ce que la relecture n'a pas pu corriger
    annexe: list[tuple[str, ...]] = field(default_factory=list)
    zones: list[str] = field(default_factory=list)
    entetes_tableaux: list[str] = field(default_factory=list)
    tableaux: list[tuple[str, list[tuple[str, ...]]]] = field(default_factory=list)      # (zone, lignes) : valeurs sans intervalle


def empreinte(c: Contenu) -> str:
    """Résumé du contenu lu par l'humain. Le PDF publié doit avoir le même. Les alertes n'en font pas partie : elles peuvent s'ajouter."""
    return hashlib.sha256(json.dumps([c.demande, c.sections, c.methodes, c.modeles, c.limites, c.erreurs, c.annexe, *([c.sources, c.note_sources] if c.sources else [])], ensure_ascii=False).encode()).hexdigest()[:16]


def _tableaux(faits: list[Fait]) -> tuple[list[str], list[tuple[str, list[tuple[str, ...]]]]]:
    zones, futurs = charger_config()["zones"], sorted({(f.periode, f.scenario) for f in faits})
    valeurs = {(f.zone, f.indicateur, f.periode, f.scenario): f"{_nombre(f.valeur, f.unite, True)}{ESPACE}{_unite(f.valeur, f.unite)}" for f in faits}
    parties = [(zones[z]["nom"], [(NOMS[i], *(valeurs.get((z, i, p, s), "-") for p, s in futurs)) for i in dict.fromkeys(f.indicateur for f in faits)])
               for z in dict.fromkeys(f.zone for f in faits)]
    return ["Indicateur", *(f"{p}, {SCENARIOS[s]}" for p, s in futurs)], parties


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
    note = f"Part de chaque source dans les différences entre les résultats, en moyenne sur les zones et les indicateurs demandés. On compare les modèles, les deux scénarios et les méthodes {', '.join(incertitude[0]['methodes'])}. Ces parts décrivent cet ensemble de simulations, pas une probabilité."
    changees = [f"{NOMS_VARIABLES[x['variable']].lower()} {x['periode']} : {_COURT[x['dominante_sans_eqm']].lower()}" for x in incertitude if x["dominante_sans_eqm"] not in (None, x["dominante"])]
    if changees:
        note += f" Sans la méthode EQM, la source principale change pour : {', '.join(changees)}."
    elif all(x["dominante_sans_eqm"] for x in incertitude):
        note += " Sans la méthode EQM, la source principale reste la même."
    return lignes, note


def contenu(etat: Etat) -> Contenu:
    faits = [Fait.model_validate(f) for f in etat["faits"]]
    zones, seul = charger_config()["zones"], len(etat["selection"]["retenus"]) == 1
    brouillon = etat["brouillon"]
    entetes, tableaux = _tableaux(faits)
    methodes = [f"{NOMS_VARIABLES[v]} : méthode {c['methode']}, note globale {c['scores_cites']['global']:.2f} sur 1. {c['reserve']}".replace("0.", "0,", 1)
                for v, c in etat["choix_methodes"].items()]
    erreurs = [f"{e['critere']} : « {e['phrase']} »" if e["phrase"] else e["correction"] for e in (etat.get("verification") or {}).get("erreurs", [])]
    sources, note = _sources(etat.get("incertitude") or [])
    definitions = [f"Vague de chaleur : au moins {JOURS_CANICULE} jours de suite, chacun plus chaud que 90 % des jours de mai à septembre de la période 1981-2014."] if any(f.indicateur == "VCJ" for f in faits) else []
    return Contenu(
        sources=sources, note_sources=note, definitions=definitions,
        intervalle="du 10ᵉ au 90ᵉ centile des modèles et des méthodes de correction" if sources else "du 10ᵉ au 90ᵉ centile",
        demande=etat["demande"],
        sections=[(brouillon[s]["titre_section"], [remplacer_etiquettes(p, faits) for p in brouillon[s]["paragraphes"]]) for s in ORDRE if s in brouillon],
        methodes=methodes, modeles=[m["modele"] for m in etat["selection"]["retenus"]],
        limites=[*LIMITES, *([UN_SEUL_MODELE] if seul else [])], alertes=list(etat.get("alertes", [])), hypotheses=list(etat["plan"]["hypotheses"]),
        erreurs=[remplacer_etiquettes(e, faits) for e in erreurs],
        annexe=[(f.id, zones[f.zone]["nom"], NOMS[f.indicateur], f.periode, SCENARIOS[f.scenario], valeur_signee(f), f.accord or "-") for f in faits],
        zones=[zones[z]["nom"] for z in etat["plan"]["zones"]], entetes_tableaux=entetes, tableaux=tableaux)


def en_texte(c: Contenu) -> str:
    """Version Markdown, pour lire le rapport sans PDF."""
    lignes = ["# Rapport climatique", "", f"Demande : {c.demande}", ""]
    for titre, paragraphes in c.sections:
        lignes += [f"## {titre}", "", *(x for p in paragraphes for x in (p, ""))]
        if titre == TITRES["incertitude"] and c.sources:
            lignes += ["| " + " | ".join(ENTETES_SOURCES) + " |", "|" + "---|" * len(ENTETES_SOURCES), *("| " + " | ".join(x) + " |" for x in c.sources), "", c.note_sources, ""]
    lignes += ["## Modèles et corrections", "", f"Modèles : {', '.join(c.modeles)}", "", *(f"- {m}" for m in c.methodes), "",
               "## Limites", "", *(f"- {x}" for x in c.limites), ""]
    for titre, liste in (("Hypothèses", c.hypotheses), ("Alertes", c.alertes), ("Défauts connus du texte", c.erreurs)):
        if liste:
            lignes += [f"## {titre}", "", *(f"- {x}" for x in liste), ""]
    lignes += ["## Annexe : tous les faits", "", "| Id | Zone | Indicateur | Période | Scénario | Changement | Accord |", "|---|---|---|---|---|---|---|",
               *("| " + " | ".join(ligne) + " |" for ligne in c.annexe)]
    return "\n".join(lignes) + "\n"

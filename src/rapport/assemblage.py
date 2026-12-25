"""Le rapport complet, à partir de l'état : texte final, encadrés écrits par le code, annexe des faits.

`contenu` donne les morceaux ; le PDF (étape 5.3) et la version texte utilisent les mêmes.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from src.agents.contrats import Fait
from src.agents.etat import Etat
from src.config import charger_config
from src.rapport.faits import SCENARIOS, afficher, remplacer_etiquettes, sens
from src.rapport.limites import LIMITES, UN_SEUL_MODELE
from src.science.indices import NOMS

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
    erreurs: list[str] = field(default_factory=list)     # ce que la relecture n'a pas pu corriger
    annexe: list[tuple[str, ...]] = field(default_factory=list)


def valeur_signee(f: Fait) -> str:
    """Dans un tableau, il n'y a pas de verbe : le signe est écrit."""
    return {"hausse": "+", "baisse": "−"}.get(sens(f), "") + afficher(f).replace("un changement de ", "").replace("un changement presque nul", "≈ 0")


def contenu(etat: Etat) -> Contenu:
    faits = [Fait.model_validate(f) for f in etat["faits"]]
    zones, seul = charger_config()["zones"], len(etat["selection"]["retenus"]) == 1
    brouillon = etat["brouillon"]
    methodes = [f"{NOMS_VARIABLES[v]} : méthode {c['methode']}, note globale {c['scores_cites']['global']:.2f} sur 1. {c['reserve']}".replace("0.", "0,", 1)
                for v, c in etat["choix_methodes"].items()]
    erreurs = [f"{e['critere']} : « {e['phrase']} »" if e["phrase"] else e["correction"] for e in (etat.get("verification") or {}).get("erreurs", [])]
    return Contenu(
        demande=etat["demande"],
        sections=[(brouillon[s]["titre_section"], [remplacer_etiquettes(p, faits) for p in brouillon[s]["paragraphes"]]) for s in ORDRE if s in brouillon],
        methodes=methodes, modeles=[m["modele"] for m in etat["selection"]["retenus"]],
        limites=[*LIMITES, *([UN_SEUL_MODELE] if seul else [])], alertes=list(etat.get("alertes", [])), hypotheses=list(etat["plan"]["hypotheses"]),
        erreurs=[remplacer_etiquettes(e, faits) for e in erreurs],
        annexe=[(f.id, zones[f.zone]["nom"], NOMS[f.indicateur], f.periode, SCENARIOS[f.scenario], valeur_signee(f), f.accord or "-") for f in faits])


def en_texte(c: Contenu) -> str:
    """Version Markdown, pour lire le rapport sans PDF."""
    lignes = ["# Rapport climatique", "", f"Demande : {c.demande}", ""]
    for titre, paragraphes in c.sections:
        lignes += [f"## {titre}", "", *(x for p in paragraphes for x in (p, ""))]
    lignes += ["## Modèles et corrections", "", f"Modèles : {', '.join(c.modeles)}", "", *(f"- {m}" for m in c.methodes), "",
               "## Limites", "", *(f"- {x}" for x in c.limites), ""]
    for titre, liste in (("Hypothèses", c.hypotheses), ("Alertes", c.alertes), ("Défauts connus du texte", c.erreurs)):
        if liste:
            lignes += [f"## {titre}", "", *(f"- {x}" for x in liste), ""]
    lignes += ["## Annexe : tous les faits", "", "| Id | Zone | Indicateur | Période | Scénario | Changement | Accord |", "|---|---|---|---|---|---|---|",
               *("| " + " | ".join(ligne) + " |" for ligne in c.annexe)]
    return "\n".join(lignes) + "\n"

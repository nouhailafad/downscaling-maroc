"""Les règles par défaut de chaque étape : le « pipeline fixe », sans aucun modèle de langage.

Deux usages : remplacer un agent quand le LLM ne répond pas, et servir de comparaison (expérience E1).

Trois fonctions sont PROVISOIRES : faits (étape 5.1), rédaction et vérification (étape 5.2). Elles n'inventent
aucun résultat : elles rendent une réponse vide, avec une alerte.
"""
from __future__ import annotations

import datetime
import json
from typing import TYPE_CHECKING

from src.agents.contrats import CRITERES, BilanIncertitude, ChoixMethode, GrilleVerification, Section, SelectionModeles
from src.agents.etat import Etat
from src.config import charger_config
from src.donnees.manifeste import lire_manifeste, statut_modele
from src.donnees.notation import lire_notation
from src.science.choix import choisir_par_regle
from src.science.validation import REFERENCE, tableau_scores

if TYPE_CHECKING:
    from src.agents.superviseur import Services

INTERDITS = ("casse", "absent")


def collecter(etat: Etat, services: Services) -> dict:
    """Modèles imposés par l'humain, ou modèle du socle. Le vrai choix de cinq modèles est dans collecteur.py. Un modèle inutilisable est remplacé par le mieux noté."""
    notes = lire_notation().set_index("modele")
    manifeste = lire_manifeste()
    voulus = etat.get("options", {}).get("modeles") or [charger_config()["modele_socle"]]
    casses = {m for m in notes.index if statut_modele(manifeste, m)[0] in INTERDITS} | set(etat.get("modeles_casses") or [])
    retenus = [m for m in voulus if m not in casses]
    libres = [m for m in notes.sort_values("score_global", ascending=False).index if m not in casses and m not in voulus]
    ajoutes = libres[:len(voulus) - len(retenus)]
    retenus += ajoutes
    if not retenus:
        raise RuntimeError("Aucun modèle utilisable. Regarde donnees/prepare/manifeste.csv.")
    alertes = [f"Modèle remplacé : {', '.join(m for m in voulus if m in casses)} → {', '.join(ajoutes) or 'aucun'}."] if set(voulus) & casses else []
    if len(retenus) == 1:
        alertes.append(f"Un seul modèle ({retenus[0]}) : l'incertitude entre modèles n'est pas mesurée.")
    selection = SelectionModeles(
        retenus=[{"modele": m, "score_cite": round(float(notes.score_global[m]), 4),
                  "raison": "remplaçant le mieux noté" if m in ajoutes else "modèle demandé"} for m in retenus],
        remplacants=[], reserve=" ".join(alertes),
        ecartes=[{"modele": m, "raison": "inutilisable"} for m in notes.index if m in casses])
    return {"selection": selection.model_dump(), "alertes": alertes}


def corriger(etat: Etat, services: Services) -> dict:
    """Une méthode par variable : la règle de src/science/choix.py, sur les vrais scores."""
    modeles = [m["modele"] for m in etat["selection"]["retenus"]]
    choix, alertes = dict(etat.get("choix_methodes") or {}), []
    for variable in etat["plan"]["variables"]:
        if variable in choix:
            continue
        tableau = tableau_scores(variable, modeles)
        c = choisir_par_regle(tableau, variable)
        choix[variable] = c.model_dump(by_alias=True)
        alertes += [*tableau.attrs["alertes"], *([c.reserve] if c.reserve else [])]
    return {"choix_methodes": choix, "alertes": alertes}


def methode_de_repli(variable: str) -> dict:
    """Dernier recours : l'interpolation, sans correction. Ses scores valent 0, car elle sert de référence."""
    return ChoixMethode(action="choisir", variable=variable, methode=REFERENCE, reglage=None,
                        scores_cites={"global": 0.0, "ecart_signal": 0.0}, raison="Repli : aucune méthode acceptée.",
                        methodes_ecartees=[], reserve=f"{variable} n'est pas corrigée : le biais du modèle mondial reste.").model_dump(by_alias=True)


def evaluer(etat: Etat, services: Services) -> dict:
    """Bilan minimal. La vraie mesure de l'incertitude, avec plusieurs modèles, arrive à l'étape 6.2."""
    seul = len(etat["selection"]["retenus"]) == 1
    texte = ("Un seul modèle mondial : l'écart entre modèles n'est pas mesuré." if seul
             else "L'écart entre les modèles n'est pas encore mesuré.")
    return {"bilan": BilanIncertitude(sources=[], messages_solides=[], messages_fragiles=[], avertissements=[texte]).model_dump(),
            "alertes": [] if seul else [texte]}


# ---------------------------------------------------------------- provisoire

def faits_provisoires(etat: Etat, services: Services) -> dict:
    return {"faits": [], "alertes": ["PROVISOIRE : aucun fait calculé, prévu à l'étape 5.1."]}


def rediger_provisoire(etat: Etat, services: Services) -> dict:
    section = Section(titre_section="Texte provisoire", faits_utilises=[],
                      paragraphes=["Le circuit des agents fonctionne. Le texte du rapport sera écrit plus tard."])
    return {"brouillon": {"provisoire": section.model_dump()}, "alertes": ["PROVISOIRE : texte sans contenu, prévu à l'étape 5.2."]}


def verifier_provisoire(etat: Etat, services: Services) -> dict:
    grille = GrilleVerification(grille={s: dict.fromkeys(CRITERES, 1) for s in etat["brouillon"]}, erreurs=[])
    return {"verification": grille.model_dump(), "alertes": ["PROVISOIRE : texte non vérifié, prévu à l'étape 5.2."]}


def publier(etat: Etat, services: Services) -> dict:
    """Après l'accord de l'humain seulement. Écrit la décision ; le PDF arrive à l'étape 5.3."""
    chemin = services.journal.chemin.parent / "approbation.json"
    contenu = {"id_execution": etat["id_execution"], "decision": etat["decision_humaine"], "commentaire": etat.get("commentaire_humain", ""),
               "date": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "alertes": etat.get("alertes", [])}
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"statut": "publie", "message": "Approuvé par l'humain.", "chemins": {"approbation": chemin.name}}


AGENTS_PAR_DEFAUT = {"collecteur": collecter, "downscaler": corriger, "evaluateur": evaluer, "faits": faits_provisoires,
                     "redacteur": rediger_provisoire, "verificateur": verifier_provisoire, "publication": publier}


def secours_downscaler(etat: Etat, services: Services) -> dict:
    deja = etat.get("choix_methodes") or {}
    return {"choix_methodes": {v: deja.get(v) or methode_de_repli(v) for v in etat["plan"]["variables"]}}


# Collecteur, faits, rédaction : pas de secours. Sans eux, un rapport serait trompeur.
SECOURS = {"downscaler": secours_downscaler, "evaluateur": evaluer}

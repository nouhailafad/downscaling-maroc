"""Le Vérificateur : il relit un texte qu'il n'a pas écrit, avec sept critères.

Deux relectures, dans cet ordre :
1. le gardien (code) : si un nombre est mal employé, le texte repart tout de suite, sans appel au modèle de langage ;
2. le modèle de langage : clarté, certitudes, causes inventées. Le code contrôle ses remarques :
   une phrase citée qui n'existe pas dans le rapport ne compte pas.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from src.agents.contrats import Fait, GrilleVerification, Section
from src.agents.etat import Etat
from src.agents.redacteur import ORDRE_DU_RAPPORT, controler_section, faits_pour, sources_attendues
from src.llm.client import ERREURS_LLM
from src.llm.prompts import remplir, systeme
from src.rapport.controle import ACCORD_DIT, DESACCORD_AFFIRME, phrases
from src.rapport.faits import ETIQUETTE, SCENARIOS, remplacer_etiquettes
from src.rapport.trous import SUJETS

if TYPE_CHECKING:
    from src.agents.superviseur import Services

PROUVES_PAR_LE_CODE = ("scenario_nomme", "periode_et_zone", "incertitude_dite")      # déjà contrôlés pour toute phrase avec une étiquette


def _plat(texte: str) -> str:
    """Pour comparer deux phrases : sans guillemets, sans espaces multiples, sans ponctuation finale."""
    return re.sub(r"[\s\u00a0\u202f]+", " ", re.sub(r"[«»\"“”]", " ", texte.replace("’", "'"))).strip().rstrip(".!…").strip().lower()


def erreurs_du_code(etat: Etat) -> list[dict]:
    faits, n = [Fait.model_validate(f) for f in etat["faits"]], len(etat["selection"]["retenus"])
    brouillon, sortie = etat["brouillon"], []
    for nom, s in brouillon.items():
        if s.get("auteur") == "code":
            continue                                     # correct par construction : un test le prouve
        autres = {k: v for k, v in brouillon.items() if k != "resume"}
        for e in controler_section(nom, Section.model_validate(s), faits, faits_pour(nom, etat, autres), n, sources_attendues(etat)):
            sortie.append({"section": nom, "critere": e.regle, "phrase": e.phrase, "correction": e.message, "origine": "code"})
    return sortie


def rapport_lisible(etat: Etat) -> str:
    """Le texte avec les vraies valeurs, une section après l'autre."""
    faits = [Fait.model_validate(f) for f in etat["faits"]]
    return "\n\n".join(f"[{nom}]\n" + "\n".join(remplacer_etiquettes(p, faits) for p in etat["brouillon"][nom]["paragraphes"])
                       for nom in ORDRE_DU_RAPPORT if nom in etat["brouillon"])


def _messages_fragiles(etat: Etat) -> str:
    fragiles = [f"{SUJETS[f['indicateur']]}, {f['zone']}, {f['periode']}, {SCENARIOS[f['scenario']]}" for f in etat["faits"] if f["etiquette"] == "fragile"]
    return "\n".join(f"- {x}" for x in fragiles[:12]) or "aucun"


def controler_remarques(grille: GrilleVerification, etat: Etat) -> tuple[list[dict], list[str]]:
    """(remarques gardées, raisons des remarques ignorées)."""
    faits = [Fait.model_validate(f) for f in etat["faits"]]
    gardees, ignorees = [], []
    for e in grille.erreurs:
        if e.section not in etat["brouillon"]:
            ignorees.append(f"section inconnue : {e.section}")
            continue
        cherchee = _plat(e.phrase)
        trouvees = [p for par in etat["brouillon"][e.section]["paragraphes"] for p in phrases(par)
                    if len(cherchee) > 8 and (cherchee in _plat(remplacer_etiquettes(p, faits)) or _plat(remplacer_etiquettes(p, faits)) in cherchee)]
        if not trouvees:
            ignorees.append(f"phrase introuvable : « {e.phrase[:80]} »")
        elif e.critere in PROUVES_PAR_LE_CODE and (ETIQUETTE.search(trouvees[0]) or ACCORD_DIT.search(trouvees[0]) or DESACCORD_AFFIRME.search(trouvees[0])):
            ignorees.append(f"déjà vérifié par le code : {e.critere}")
        else:
            gardees.append({"section": e.section, "critere": e.critere, "phrase": trouvees[0], "correction": e.correction, "origine": "relecture"})
    return gardees, ignorees


def verifier(etat: Etat, services: Services) -> dict:
    """Le nœud Vérificateur."""
    erreurs, alertes = erreurs_du_code(etat), []
    grille: dict = {}
    ecrites_par_l_agent = any(s.get("auteur") != "code" for s in etat["brouillon"].values())
    relu = False
    if not erreurs and services.client is not None and ecrites_par_l_agent:
        try:
            g = services.client.appeler("verificateur", systeme("verificateur"),
                                        remplir("verificateur_utilisateur", messages_fragiles=_messages_fragiles(etat), sections=", ".join(etat["brouillon"]),
                                                rapport=rapport_lisible(etat)), GrilleVerification)
            grille, relu = g.grille, True
            erreurs, ignorees = controler_remarques(g, etat)
            erreurs = [e for e in erreurs if etat["brouillon"][e["section"]].get("auteur") != "code"]
            if ignorees:
                services.journal.ecrire("verificateur", "decision", "remarques ignorées par le code", ignorees)
        except ERREURS_LLM as e:
            alertes.append(f"Texte contrôlé par le code, mais non relu par un modèle de langage ({type(e).__name__}).")
    for e in erreurs:
        services.journal.ecrire("verificateur", "boucle", f"{e['section']}, {e['critere']}", f"« {e['phrase']} » : {e['correction']}")
    notes = [n for s in grille.values() for n in s.values()]
    return {"verification": {"grille": grille, "erreurs": erreurs, "relu": relu,
                             "note": f"{sum(notes)}/{len(notes)}" if notes else ""}, "alertes": alertes}



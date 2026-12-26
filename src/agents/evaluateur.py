"""L'Évaluateur : il dit d'où viennent les différences, ce qui est solide et ce qui est fragile.

Le code calcule les parts et les étiquettes de solidité. L'agent choisit les messages utiles au lecteur et les explique.
Le code contrôle ensuite : source exacte, faits existants, aucun fait incertain parmi les messages solides,
aucun chiffre, aucune probabilité, et aucun mot qui contredit les faits cités.
"""
from __future__ import annotations

import re
from collections import Counter
from typing import TYPE_CHECKING

from src.agents.contrats import MAX_FRAGILES, MAX_SOLIDES, BilanIncertitude, Fait, MessageSolide, SourceIncertitude, variable_de
from src.agents.demandes import simplifier
from src.agents.etat import Etat
from src.config import charger_config
from src.llm.client import ERREURS_LLM
from src.llm.prompts import remplir, systeme
from src.rapport.controle import (
    ACCORD_DIT, INDICATEURS, controler_phrase, directions_dites, motifs_connus, phrases, source_mal_attribuee, trouver_mentions,
)
from src.rapport.faits import ETIQUETTE, SCENARIOS, faits_de_section, indicateurs_demandes, sens
from src.rapport.trous import SUJETS
from src.science.incertitude import NOMS_SOURCES, SOURCES
from src.science.indices import NOMS

if TYPE_CHECKING:
    from src.agents.superviseur import Services

ESSAIS_LLM = 2
SENS_INCONNU = re.compile(r"n'(?:est|sont) pas (?:établi|connu|clair)\w*|incertain\w*|incertitude|ne s'accordent pas", re.I)
INTRODUCTION = re.compile(r"^Pour (?:savoir|comprendre|répondre)\b[^,:]*[,:]\s*", re.I)
EN_GENERAL = {"tasmax": r"(?<!vague de )(?<!vagues de )\b(?:chaleur|réchauffement)\b", "pr": r"\b(?:pluies?|précipitations?)\b"}      # « la chaleur augmente » suffit pour une température
MAX_SOLIDES_MONTRES, MAX_FRAGILES_MONTRES = 20, 14
UN_MODELE = "Un seul modèle mondial : l'écart entre modèles n'est pas mesuré."
MOTS_SOURCES = {"modele": r"modèles?", "scenario": r"scénarios?|émissions", "methode": r"méthodes?|corrections?", "combinaisons": r"combin\w+|ensemble"}


# ---------------------------------------------------------------- ce que l'agent reçoit

def candidats(faits: list[Fait], demande: str) -> tuple[list[Fait], list[Fait]]:
    """(solides, fragiles) : assez de faits pour choisir, équilibrés entre les zones, la chaleur et la pluie."""
    premiers = indicateurs_demandes(demande)
    solides, autres = ([f for f in faits if (f.etiquette == "solide") == garde] for garde in (True, False))
    return faits_de_section(solides, "resume", MAX_SOLIDES_MONTRES, premiers), faits_de_section(autres, "incertitude", MAX_FRAGILES_MONTRES, premiers)


def _decrire(faits: list[Fait]) -> str:
    """Sans aucune valeur : l'agent ne peut donc pas en recopier."""
    zones = charger_config()["zones"]
    return "\n".join(f"{f.id} | {NOMS[f.indicateur]} | {zones[f.zone]['nom']} | {f.periode} | {SCENARIOS[f.scenario]} | {sens(f)} | {f.formule_autorisee}" for f in faits) or "aucun"


def _decrire_sources(incertitude: list[dict]) -> str:
    lignes = []
    for x in incertitude:
        ordre = sorted(SOURCES, key=lambda s: -x["parts"][s])
        stable = "" if x["dominante_sans_eqm"] in (None, x["dominante"]) else f" ; sans la méthode EQM : {x['dominante_sans_eqm']}"
        lignes.append(f"{x['variable']} | {x['periode']} | source_dominante = {x['dominante']} | {'nettement devant' if x['nette'] else 'de peu devant'} | ordre : {' > '.join(ordre)}{stable}")
    return "\n".join(lignes) or "non mesurées"


# ---------------------------------------------------------------- les contrôles

def _controler_message(texte: str, faits: list[Fait], zones_du_plan: list[str], fragile: bool) -> list[str]:
    """Le message ne porte aucun nombre. Ce qu'il dit en mots doit être vrai pour les faits cités."""
    erreurs = [m for p in phrases(texte) for _, m in controler_phrase(p)]
    if ETIQUETTE.search(texte):
        erreurs.append("n'écris aucune étiquette dans le message, cite les faits dans « faits ».")
    vrais = {sens(f) for f in faits}
    if faux := sorted(directions_dites(texte) - vrais):
        if not (fragile and vrais & {"incertain", "stable"} and SENS_INCONNU.search(texte)):         # « la hausse n'est pas établie » est juste
            erreurs.append(f"le message parle de {' et de '.join(faux)}, les faits cités disent : {', '.join(sorted(vrais))}." + (" Écris : « le sens du changement n'est pas établi »." if "incertain" in vrais else ""))
    noms = {"zone": lambda z: charger_config()["zones"][z]["nom"], "scenario": SCENARIOS.get, "periode": str}
    for dimension, liste in motifs_connus().items():
        dites, reelles = {v for _, v in trouver_mentions(texte, liste)}, {getattr(f, dimension) for f in faits}
        if en_trop := dites - reelles:
            erreurs.append(f"{', '.join(noms[dimension](x) for x in sorted(en_trop))} : aucun fait cité ne correspond.")
    if re.search(r"\btoutes les (?:zones|régions)|\bpartout\b|\bdans tout le (?:pays|Maroc)\b", texte, re.I) and {f.zone for f in faits} != set(zones_du_plan):
        erreurs.append("« toutes les zones » : cite un fait pour chaque zone, ou nomme seulement les zones citées.")
    if not any(re.search(INDICATEURS[f.indicateur], texte, re.I) or re.search(EN_GENERAL[variable_de(f.indicateur)], texte, re.I) for f in faits):
        erreurs.append(f"nomme l'indicateur : {', '.join(sorted({NOMS[f.indicateur].lower() for f in faits}))}.")
    if re.search(r"\btous les modèles\b|\bunanim\w*", texte, re.I) and any(len(set(f.accord.split("/"))) > 1 for f in faits if f.accord):
        erreurs.append("un modèle au moins va dans l'autre sens, n'écris pas « tous les modèles ».")
    if fragile and (m := ACCORD_DIT.search(texte)) and not re.search(r"ne\s+$", texte[:m.start()]) and "ne s'accordent pas" not in texte:
        erreurs.append("un message fragile ne dit pas que les modèles s'accordent.")
    return erreurs


def nettoyer(bilan: BilanIncertitude) -> BilanIncertitude:
    """Deux défauts de forme sans gravité, corrigés sans nouvelle requête : « scenarios » pour « scenario », et la question recopiée au début."""
    b = bilan.model_dump()
    for s in b["sources"]:
        mot = simplifier(s["source_dominante"]).strip()
        s["source_dominante"] = next((x for x in SOURCES if mot.rstrip("s") == x.rstrip("s")), s["source_dominante"])
    for m in (*b["messages_solides"], *b["messages_fragiles"]):
        reste = INTRODUCTION.sub("", m["message"], count=1).strip()
        if reste:
            m["message"] = reste[0].upper() + reste[1:]
    return BilanIncertitude.model_validate(b)


def _erreurs_source(s: SourceIncertitude, vraie: str) -> list[str]:
    erreurs = [] if s.source_dominante == vraie else [f"source_dominante est « {vraie} », pas « {s.source_dominante} »."]
    if not re.search(rf"\b(?:{MOTS_SOURCES[vraie]})\b", s.explication, re.I):
        erreurs.append(f"l'explication doit parler de la source principale, {NOMS_SOURCES[vraie]}.")
    for p in phrases(s.explication):
        erreurs += [m for _, m in controler_phrase(p)]
        erreurs += [m] if (m := source_mal_attribuee(p, {(s.variable, s.periode): vraie})) else []
    return erreurs


def _erreurs_message(m: MessageSolide, connus: dict[str, Fait], zones: list[str], fragile: bool) -> list[str]:
    if inconnus := [i for i in m.faits if i not in connus]:
        return [f"faits inconnus {', '.join(inconnus)}."]
    erreurs = []
    if mauvais := [i for i in m.faits if (connus[i].etiquette == "solide") == fragile]:
        erreurs.append(f"{', '.join(mauvais)} {'est solide, mets-le ailleurs' if fragile else 'n’est pas solide'}.")
    erreurs += _controler_message(m.message, [connus[i] for i in m.faits], zones, fragile)
    if fragile:
        erreurs += [f"pourquoi, {x}" for p in phrases(m.pourquoi) for _, x in controler_phrase(p)]
    return erreurs


def controler_bilan(bilan: BilanIncertitude, faits: list[Fait], incertitude: list[dict], zones: list[str]) -> list[str]:
    """Toutes les erreurs d'un coup, pour une seule demande de correction."""
    connus, erreurs = {f.id: f for f in faits}, []
    attendues = {(x["variable"], x["periode"]): x["dominante"] for x in incertitude}
    if sorted((s.variable, s.periode) for s in bilan.sources) != sorted(attendues):
        erreurs.append(f"sources : une ligne exactement pour {', '.join(f'{v} {p}' for v, p in attendues) or 'rien, laisse la liste vide'}.")
    for s in bilan.sources:
        if vraie := attendues.get((s.variable, s.periode)):
            erreurs += [f"sources, {s.variable} {s.periode} : {x}" for x in _erreurs_source(s, vraie)]
    for nom, fragile in (("messages_solides", False), ("messages_fragiles", True)):
        messages = getattr(bilan, nom)
        if not messages and any((f.etiquette != "solide") == fragile for f in faits):
            erreurs.append(f"{nom} : au moins un message, avec un fait de la liste.")
        erreurs += [f"{nom}, {n} : {x}" for n, m in enumerate(messages, 1) for x in _erreurs_message(m, connus, zones, fragile)]
    return [*erreurs, *(f"avertissements : {x}" for a in bilan.avertissements for x in _erreurs_avertissement(a))]


def _erreurs_avertissement(texte: str) -> list[str]:
    return [x for p in phrases(texte) for _, x in controler_phrase(p)]


def reparer(bilan: BilanIncertitude, faits: list[Fait], incertitude: list[dict], etat: Etat) -> BilanIncertitude | None:
    """Garde ce qui est juste, remplace le reste par le bilan du code. None si aucun message de l'agent n'est juste."""
    connus, zones, defaut = {f.id: f for f in faits}, etat["plan"]["zones"], bilan_par_regles(faits, incertitude, etat["demande"])
    solides, fragiles = ([m for m in liste if not _erreurs_message(m, connus, zones, fragile)] for liste, fragile in ((bilan.messages_solides, False), (bilan.messages_fragiles, True)))
    if not (solides or fragiles):
        return None
    justes = {(s.variable, s.periode): s for s in bilan.sources}
    attendues = {(x["variable"], x["periode"]): x["dominante"] for x in incertitude}
    sources = [s if (s := justes.get((d.variable, d.periode))) and not _erreurs_source(s, attendues[d.variable, d.periode]) else d for d in defaut.sources]
    return BilanIncertitude(sources=[s.model_dump() for s in sources], messages_solides=[m.model_dump() for m in solides or defaut.messages_solides],
                            messages_fragiles=[m.model_dump() for m in fragiles or defaut.messages_fragiles],
                            avertissements=[a for a in bilan.avertissements if not _erreurs_avertissement(a)])


# ---------------------------------------------------------------- le bilan par défaut

_EXPLICATIONS = {
    "modele": "Les modèles mondiaux ne réagissent pas tous de la même façon : le choix du modèle change le plus le résultat.",
    "scenario": "Les émissions futures changent le plus le résultat : cela dépend des choix des sociétés, pas de la qualité des modèles.",
    "methode": "La méthode de correction change le plus le résultat : il faut lire les valeurs avec prudence.",
    "combinaisons": "Aucune source ne domine seule : le résultat dépend de la combinaison du modèle, du scénario et de la méthode.",
}


def _message_du_code(groupe: list[Fait]) -> str:
    f = groupe[0]
    vers = {"hausse": "augmente", "baisse": "diminue"}
    if sens(f) in vers:
        quoi = f"{SUJETS[f.indicateur]} {vers[sens(f)]}"
    else:
        quoi = f"{SUJETS[f.indicateur]} change très peu" if sens(f) == "stable" else f"pour {SUJETS[f.indicateur]}, le sens du changement n'est pas établi"
    return f"Dans la zone {charger_config()['zones'][f.zone]['nom']}, en {f.periode}, sous {' et '.join(SCENARIOS[x.scenario] for x in groupe)}, {quoi}."


def _varier(groupes: list[list[Fait]]) -> list[list[Fait]]:
    """La chaleur et la pluie à tour de rôle, la fin du siècle d'abord."""
    vus, ordre, reste = Counter(), [], list(groupes)
    while reste:
        g = min(reste, key=lambda g: (vus[variable_de(g[0].indicateur)], vus[g[0].zone], -int(g[0].periode[:4])))
        reste.remove(g)
        vus.update([variable_de(g[0].indicateur), g[0].zone])
        ordre.append(g)
    return ordre


def bilan_par_regles(faits: list[Fait], incertitude: list[dict], demande: str) -> BilanIncertitude:
    """Sans modèle de langage : les faits les plus utiles, regroupés par scénario quand ils disent la même chose."""
    def messages(liste: list[Fait], maximum: int) -> list[dict]:
        groupes: dict[tuple, list[Fait]] = {}
        for f in liste:
            groupes.setdefault((f.indicateur, f.zone, f.periode, sens(f), f.etiquette), []).append(f)
        return [{"faits": [f.id for f in g], "message": _message_du_code(g),
                 "pourquoi": "Les modèles ne s'accordent pas." if g[0].etiquette == "fragile" else "Une partie des calculs donne le sens contraire."} for g in _varier(list(groupes.values()))[:maximum]]
    if any(f.etiquette == "un_seul_modele" for f in faits):
        return BilanIncertitude(sources=[], messages_solides=[], messages_fragiles=[], avertissements=[UN_MODELE])
    solides, fragiles = candidats(faits, demande)
    return BilanIncertitude(
        sources=[{"variable": x["variable"], "periode": x["periode"], "source_dominante": x["dominante"], "explication": _EXPLICATIONS[x["dominante"]]} for x in incertitude],
        messages_solides=messages(solides, MAX_SOLIDES), messages_fragiles=messages(fragiles, MAX_FRAGILES),
        avertissements=[] if incertitude else ["Les sources d'incertitude n'ont pas pu être comparées."])


# ---------------------------------------------------------------- l'agent

def demander_bilan(services: Services, faits: list[Fait], incertitude: list[dict], etat: Etat) -> tuple[BilanIncertitude | None, str]:
    """(bilan, auteur). Accepté tel quel, ou réparé par le code après deux refus. (None, "code") si rien n'est juste."""
    def propre(texte: str) -> str:
        return texte.replace("<", "‹").replace(">", "›")
    solides, fragiles = candidats(faits, etat["demande"])
    demande = remplir("evaluateur_utilisateur", demande=propre(etat["demande"]), sources=_decrire_sources(incertitude), faits_solides=_decrire(solides),
                      faits_fragiles=_decrire(fragiles), alertes=propre(" ; ".join(etat.get("alertes") or [])) or "aucune")
    message = demande
    for _ in range(ESSAIS_LLM):
        bilan = nettoyer(services.client.appeler("evaluateur", systeme("evaluateur"), message, BilanIncertitude))
        erreurs = controler_bilan(bilan, faits, incertitude, etat["plan"]["zones"])
        if not erreurs:
            return bilan, "agent"
        services.journal.ecrire("evaluateur", "boucle", "bilan refusé par le code", erreurs)
        message = f"{demande}\n\nTon bilan précédent :\n{bilan.model_dump_json()}\nIl a été refusé par le code. Corrige seulement ceci :\n" + "\n".join(f"- {e}" for e in erreurs)
    if repare := reparer(bilan, faits, incertitude, etat):
        services.journal.ecrire("evaluateur", "decision", "bilan réparé : les parties justes de l'agent sont gardées", repare.model_dump())
        return repare, "agent et code"
    return None, "code"


def evaluer(etat: Etat, services: Services) -> dict:
    """Le nœud Évaluateur."""
    faits, incertitude = [Fait.model_validate(f) for f in etat["faits"]], etat.get("incertitude") or []
    bilan, auteur, alertes = None, "code", []
    if services.client is not None and incertitude:            # un seul modèle : rien à évaluer, pas d'appel
        try:
            bilan, auteur = demander_bilan(services, faits, incertitude, etat)
            if bilan is None:
                alertes.append("Bilan d'incertitude écrit par les règles par défaut : la proposition du modèle de langage a été refusée deux fois.")
        except ERREURS_LLM as e:
            alertes.append(f"Bilan d'incertitude écrit par les règles par défaut, sans modèle de langage ({type(e).__name__}).")
    bilan = bilan or bilan_par_regles(faits, incertitude, etat["demande"])
    return {"bilan": {**bilan.model_dump(), "auteur": auteur}, "alertes": alertes}


def secours(etat: Etat, services: Services) -> dict:
    """Si l'Évaluateur lui-même tombe en panne : le rapport le dit."""
    vide = BilanIncertitude(sources=[], messages_solides=[], messages_fragiles=[], avertissements=["Le bilan d'incertitude n'a pas pu être fait."])
    return {"bilan": {**vide.model_dump(), "auteur": "code"}}

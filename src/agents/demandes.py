"""Comprendre une demande avec des règles simples, sans modèle de langage.

Trois usages : remplacer le LLM s'il ne répond pas, servir de « pipeline fixe » dans l'expérience E1,
et contrôler les villes du plan écrit par le LLM.
"""
from __future__ import annotations

import datetime
import re
import unicodedata

from src.agents.contrats import ETAPES, Plan
from src.config import charger_config
from src.periodes import en_liste, expression_sans_periode, futurs, periode_de, periodes_citees

LONGUEUR_MAX = 1000

_NOMS_ZONES = {"rif": "rif_nord", "casablanca-settat": "casablanca_settat", "haut atlas": "marrakech_haut_atlas",
               "souss": "souss_massa", "oriental": "oriental", "sahara": "sud_saharien", "sud saharien": "sud_saharien"}
_MOTS = {"tasmax": r"chaleurs?|chaude?s?|canicules?|temperatures?|rechauffement|degres?",
         "pr": r"pluies?|pluvieux|pluviometrie|precipitations?|secheresses?|eau|pleuvoir|inondations?"}
_CLIMAT = r"climat|climatiques?|avenir|maroc|marocaine?s?"
_COURT_TERME = r"demain|aujourd'?hui|ce soir|ce week-?end|(?:cette|la) semaine|(?:semaine|mois|annee|ete|hiver) prochaine?|meteo"
_CONSEIL = r"dois-je|doit-on|faut-il|est-ce que je (?:dois|peux)|conseille"
_SCENARIOS = {"ssp245": r"ssp ?2-?4\.?5|emissions? (?:moyennes?|moderees?)",
              "ssp585": r"ssp ?5-?8\.?5|emissions? (?:tres )?(?:fortes?|elevees?)|pire scenario|pessimiste"}


def simplifier(texte: str) -> str:
    """Minuscules, sans accents, espaces simples : « Laâyoune » → « laayoune »."""
    sans_accent = "".join(c for c in unicodedata.normalize("NFKD", texte) if not unicodedata.combining(c))
    return " ".join(sans_accent.lower().replace("’", "'").split())


def _contient(motif: str, texte: str) -> bool:
    return re.search(rf"(?<!\w)(?:{motif})(?!\w)", texte) is not None


def zones_citees(demande: str) -> list[str]:
    """Zones dont le nom, ou une ville, est écrit dans la demande."""
    texte, villes = simplifier(demande), charger_config()["villes_par_zone"]
    trouvees = {zone for zone, noms in villes.items() for v in noms if _contient(re.escape(simplifier(v)), texte)}
    trouvees |= {zone for nom, zone in _NOMS_ZONES.items() if _contient(re.escape(nom), texte)}
    return [z for z in villes if z in trouvees]


def villes_hors_zones(demande: str) -> list[str]:
    texte = simplifier(demande)
    return [v for v in charger_config()["villes_hors_zones"] if _contient(re.escape(simplifier(v)), texte)]


def _lieu_inconnu(demande: str) -> str:
    """« à Paris », « en France » : un nom propre qui n'est ni le Maroc ni une ville connue."""
    c = charger_config()
    connus = {simplifier(m).split()[0] for v in c["villes_par_zone"].values() for m in v} | {n.split()[0] for n in _NOMS_ZONES}
    for mot in re.findall(r"(?:^|\s)(?:[ÀAàa]|[Ee]n|[Aa]ux?)\s+([A-ZÀ-Ý][\w-]+)", demande):
        nom = simplifier(mot)
        if nom not in connus | {"maroc", "ssp"} and not nom.startswith("ssp"):
            return mot
    return ""


def refus(raison: str) -> Plan:
    return Plan(hors_perimetre=True, raison_hors_perimetre=raison, zones=[], variables=[], scenarios=[], periodes=[],
                indicateurs=[], etapes=[], hypotheses=[], justification="Règle écrite en code.")


def refus_ville(villes: list[str]) -> Plan:
    noms = ", ".join(z["nom"] for z in charger_config()["zones"].values())
    return refus(f"{' et '.join(villes)} : hors des six zones étudiées. Zones possibles : {noms}.")


def annees_citees(demande: str) -> list[int]:
    """Années écrites dans la demande, et « dans 10 ans » calculé depuis aujourd'hui."""
    texte = simplifier(demande)
    annees = [int(a) for a in re.findall(r"(?<![\d.,-])((?:19|20|21)\d\d)(?![\d]|[.,]\d)(?! ?(?:mm|°|%|jours))", texte)]
    return [*annees, *(datetime.date.today().year + int(n) for n in re.findall(r"\bdans (\d{1,3}) ans\b", texte))]


def annees_non_couvertes(demande: str) -> tuple[list[str], bool]:
    """(années hors des périodes étudiées, une période valable est aussi demandée ?)."""
    annees = annees_citees(demande)
    dehors = [str(x) for x in dict.fromkeys(annees) if periode_de(x) is None]
    if not annees and (mots := expression_sans_periode(simplifier(demande))):
        dehors = [f"« {mots} »"]
    return dehors, bool(_periodes(demande))


def refus_annees(dehors: list[str]) -> Plan:
    """Aucun résultat n'est inventé pour une année sans données : on propose les périodes possibles."""
    verbe = "n'est pas couvert" if len(dehors) == 1 else "ne sont pas couverts"
    return refus(f"{' et '.join(dehors)} {verbe} : ce système n'a pas de données pour cet horizon. Périodes possibles : {en_liste(list(futurs()))}. "
                 f"Tu peux demander, par exemple, « vers 2030 », « vers 2050 » ou « en fin de siècle ».")


def note_annees(dehors: list[str]) -> str:
    return f"{', '.join(dehors)} : sans données, non étudié. Le rapport porte seulement sur les périodes couvertes."


def _periodes(demande: str) -> list[str]:
    """Les périodes demandées. « dans 20 ans » compte comme une année écrite."""
    trouvees = {*periodes_citees(simplifier(demande)), *(p for x in annees_citees(demande) if (p := periode_de(x)))}
    return [nom for nom in futurs() if nom in trouvees]


def plan_par_regles(demande: str) -> Plan:
    """Plan fait avec des mots-clés. Ce qui n'est pas reconnu prend toutes les options, et c'est noté."""
    c, texte = charger_config(), simplifier(demande)
    zones = zones_citees(demande)
    if _contient(_COURT_TERME, texte):
        a, b = min(x for x, _ in futurs().values()), max(x for _, x in futurs().values())
        return refus(f"Prévision à court terme : ce système étudie le climat de {a} à {b}, pas la météo.")
    if _contient(_CONSEIL, texte):
        return refus("Le système décrit l'évolution du climat. Il ne prend pas de décision à ta place.")
    sans_donnees, valable = annees_non_couvertes(demande)
    if sans_donnees and not valable:
        return refus_annees(sans_donnees)
    if (dehors := villes_hors_zones(demande)) and not zones:
        return refus_ville(dehors)
    if lieu := ("" if zones else _lieu_inconnu(demande)):
        return refus(f"« {lieu} » n'est pas dans les six zones étudiées au Maroc.")
    variables = [v for v, motif in _MOTS.items() if _contient(motif, texte)]
    if not (variables or zones or _contient(_CLIMAT, texte)):
        return refus("La demande ne parle ni de chaleur, ni de pluie, ni d'une région du Maroc.")

    hypotheses = [f"{', '.join(dehors)} : hors des six zones, non étudiée."] if dehors else []
    if sans_donnees:
        hypotheses.append(note_annees(sans_donnees))

    def ou_tout(trouvees: list[str], toutes: list[str], quoi: str) -> list[str]:
        if not trouvees:
            hypotheses.append(f"{quoi} non reconnu dans la demande : tout est étudié.")
        return trouvees or list(toutes)

    zones = ou_tout(zones, list(c["zones"]), "Lieu")
    variables = ou_tout(variables, c["variables"], "Sujet")
    scenarios = ou_tout([s for s, motif in _SCENARIOS.items() if _contient(motif, texte)], c["scenarios"], "Scénario")
    periodes = ou_tout(_periodes(demande), list(futurs()), "Horizon")
    return Plan(hors_perimetre=False, raison_hors_perimetre="", zones=zones, variables=variables, scenarios=scenarios,
                periodes=periodes, indicateurs=[i for v in variables for i in c["indicateurs_par_variable"][v]],
                etapes=list(ETAPES), hypotheses=hypotheses, justification="Plan fait par mots-clés, sans modèle de langage.")


def en_clair(texte: str) -> str:
    """Les hypothèses sont lues dans le rapport : « les variables tasmax et pr » → « la température et la pluie »."""
    from src.science.indices import NOMS                 # ici : ce module doit rester léger à importer
    texte = re.sub(r"\b(?:les |la )?variables? (?=(?:tasmax|pr)\b)", "", texte)
    noms = {"tasmax": "la température", "pr": "la pluie", "ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5",
            **{z: d["nom"] for z, d in charger_config()["zones"].items()}, **{code: nom.lower() for code, nom in NOMS.items()}}
    return re.sub(rf"(?<!\w)(?:{'|'.join(sorted(map(re.escape, noms), key=len, reverse=True))})(?!\w)", lambda m: noms[m[0]], texte)


def controler_plan(plan: Plan, demande: str) -> tuple[Plan, list[str]]:
    """Contrôle du SENS : le plan du LLM respecte-t-il les villes citées ? Renvoie (plan, corrections)."""
    if plan.hors_perimetre:
        return plan, []
    plan = plan.model_copy(update={"hypotheses": [en_clair(h) for h in plan.hypotheses]})
    citees, dehors = zones_citees(demande), villes_hors_zones(demande)
    if dehors and not citees:
        return refus_ville(dehors), [f"Plan refusé par le code : {', '.join(dehors)} n'est dans aucune zone."]
    sans_donnees, _ = annees_non_couvertes(demande)
    voulues, corrections = _periodes(demande), []
    if sans_donnees and voulues and (set(plan.periodes) != set(voulues) or note_annees(sans_donnees) not in plan.hypotheses):
        corrections = [note_annees(sans_donnees)]        # le modèle de langage ne doit pas remplacer 2030 par une autre période en silence
        plan = Plan.model_validate({**plan.model_dump(), "periodes": voulues, "hypotheses": [*plan.hypotheses, *corrections]})
    elif manquantes := [p for p in voulues if p not in plan.periodes]:
        gardees = plan.periodes if set(plan.periodes) & set(voulues) else []         # tout est faux : seules les périodes de la demande restent
        corrections = [f"Période corrigée par le code, d'après la demande : {en_liste(manquantes)}."]
        plan = Plan.model_validate({**plan.model_dump(), "periodes": [p for p in futurs() if p in {*gardees, *voulues}]})
    oubliees = [z for z in citees if z not in plan.zones]
    if not oubliees or _contient("sauf|hors|excepte|sans", simplifier(demande)):
        return plan, corrections
    corrige = Plan.model_validate({**plan.model_dump(), "zones": [*plan.zones, *oubliees]})
    return corrige, [*corrections, f"Zone ajoutée par le code, car elle est citée dans la demande : {', '.join(oubliees)}."]

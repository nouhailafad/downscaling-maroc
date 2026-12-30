"""Les faits : la seule source de nombres du rapport.

Un fait est un changement calculé : un indicateur, une zone, une période, un scénario. Le modèle de langage
écrit son étiquette, {{F007}}, et le code la remplace par la valeur, l'unité et l'intervalle.
"""
from __future__ import annotations

import re
import warnings
from collections import Counter
from collections.abc import Iterable
from itertools import zip_longest
from typing import TYPE_CHECKING, Literal

import numpy as np

from src.agents.contrats import Fait, Plan, variable_de
from src.agents.etat import Etat
from src.config import charger_config
from src.periodes import a_ecrire
from src.science.incertitude import bilan_des_parts
from src.science.indices import NOMS, changements_par_zone

if TYPE_CHECKING:
    from src.agents.superviseur import Services

Cle = tuple[str, str, str, str]                          # indicateur, zone, période, scénario
Valeurs = dict[Cle, dict[tuple[str, str], tuple[float, str]]]    # clé → (modèle, méthode) → (changement, unité)
Sens = Literal["hausse", "baisse", "incertain", "stable"]
ETIQUETTE = re.compile(r"\{\{(F\d{3})\}\}")
ETIQUETTE_COURTE = re.compile(r"\{\{(F\d{3})\|([nvs])\}\}")          # réservée au code : n = nombre, v = valeur avec unité, s = valeur avec signe
ACCORD_FORT = 0.8                                        # 4 modèles sur 5
MAX_PAR_SECTION = 12
METHODES_COMPAREES = ("EQM", "QDM", "BCSD")
ESPACE = "\u00a0"                                        # insécable : un nombre ne quitte pas son unité
ORDRE = {"tasmax": ("TXmoy", "TX35", "VCJ", "TXx"), "pr": ("PRtot", "CDD", "R1", "RX1")}       # le plus parlant d'abord
SCENARIOS = {"ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5"}
FORMULES = {"solide": "Les modèles s'accordent sur ce changement", "moyen": "La plupart des modèles indiquent ce changement",
            "fragile": "Les modèles ne s'accordent pas sur ce changement", "un_seul_modele": "Un seul modèle : son accord avec d'autres n'est pas connu"}


class ModeleEnPanne(RuntimeError):
    """Le calcul a échoué pour un modèle précis."""

    def __init__(self, modele: str, cause: Exception) -> None:
        super().__init__(f"{modele} : {type(cause).__name__}")
        self.modele = modele


# ---------------------------------------------------------------- calculer

def _reglages(choix: dict) -> dict | None:
    if not choix["reglage"]:
        return None
    from src.agents.downscaler import lire_reglage       # ici, pour éviter un import en boucle
    return lire_reglage(choix["reglage"])


def valeurs_des_modeles(plan: Plan, modeles: list[str], choix: dict[str, dict]) -> Valeurs:
    """Le changement de chaque modèle, avec la méthode choisie, puis avec les autres méthodes de correction.

    Les deux scénarios sont toujours lus, même si un seul est demandé : il faut les deux pour mesurer d'où vient l'incertitude.
    Une autre méthode qui échoue est seulement absente. Si la méthode choisie échoue, c'est le modèle qui est en panne.
    """
    valeurs: Valeurs = {}
    for variable in plan.variables:
        principale = choix[variable]["methode"]
        voulues = {(i, z, p, s) for i in plan.indicateurs if variable_de(i) == variable for z in plan.zones for p in plan.periodes for s in charger_config()["scenarios"]}
        autres = [k for k in METHODES_COMPAREES if k != principale] if len(modeles) > 1 else []
        for methode in (principale, *autres):
            lues = {}
            try:
                for m in modeles:
                    lues[m] = changements_par_zone(m, variable, methode, _reglages(choix[variable]) if methode == principale else None)
            except MemoryError:
                raise
            except Exception as e:
                if methode == principale:
                    raise ModeleEnPanne(m, e) from e
                continue
            for m, par_cle in lues.items():
                for cle in voulues:
                    valeurs.setdefault(cle, {})[m, methode] = par_cle[cle]
    return valeurs


def methodes_absentes(valeurs: Valeurs, variables: Iterable[str]) -> list[str]:
    """Ce que l'intervalle ne compte pas, en clair."""
    presentes = {v: {k for cle, x in valeurs.items() if variable_de(cle[0]) == v for _, k in x} for v in variables}
    noms = {"tasmax": "la température", "pr": "la pluie"}
    return [f"L'intervalle de {noms[v]} ne compte pas la méthode {k} : son calcul n'est pas disponible." for v in variables for k in METHODES_COMPAREES if k not in presentes[v]]


def juger(principales: list[float], basse: float, haute: float) -> tuple[str, str]:
    """(accord, étiquette). L'accord compte les modèles qui vont dans le même sens que la médiane."""
    signe = np.sign(np.median(principales))
    memes = max(1, sum(np.sign(v) == signe for v in principales))
    if memes / len(principales) < ACCORD_FORT:
        etiquette = "fragile"
    else:
        etiquette = "solide" if basse > 0 or haute < 0 else "moyen"
    return f"{memes}/{len(principales)}", etiquette


def _ordre(cle: Cle) -> tuple:
    c = charger_config()
    code, zone, periode, s = cle
    v = variable_de(code)
    return (c["variables"].index(v), list(c["zones"]).index(zone), ORDRE[v].index(code), list(c["periodes"]["futurs"]).index(periode), c["scenarios"].index(s))


def fabriquer_faits(plan: Plan, selection: dict, choix: dict[str, dict], valeurs: Valeurs | None = None) -> list[Fait]:
    """Un fait par indicateur, zone, période et scénario du plan.

    Valeur : médiane des modèles, avec la méthode choisie. Intervalle : 10e et 90e centiles de toutes les valeurs reçues.
    """
    modeles = [m["modele"] for m in selection["retenus"]]
    valeurs = valeurs if valeurs is not None else valeurs_des_modeles(plan, modeles, choix)
    faits = []
    for n, cle in enumerate(sorted(valeurs, key=_ordre), 1):
        code, zone, periode, s = cle
        methode = choix[variable_de(code)]["methode"]
        toutes = [v for v, _ in valeurs[cle].values()]
        principales = [v for (_, k), (v, _) in valeurs[cle].items() if k == methode]
        if not np.isfinite(toutes).all():
            raise ValueError(f"Valeur vide pour {cle}.")
        commun = {"id": f"F{n:03d}", "indicateur": code, "zone": zone, "periode": periode, "scenario": s, "valeur": float(np.median(principales)),
                  "unite": next(iter(valeurs[cle].values()))[1]}
        unites = {u for _, u in valeurs[cle].values()}
        if len(unites) > 1:                              # les modèles corrigés ont presque le même passé : ne doit pas arriver
            raise ValueError(f"Unités différentes selon les modèles pour {cle} : {sorted(unites)}.")
        if len(modeles) == 1:
            faits.append(Fait(**commun, borne_basse=None, borne_haute=None, accord=None, etiquette="un_seul_modele", formule_autorisee=FORMULES["un_seul_modele"]))
            continue
        basse, haute = (float(x) for x in np.quantile(toutes, [0.1, 0.9]))
        accord, etiquette = juger(principales, basse, haute)
        faits.append(Fait(**commun, borne_basse=basse, borne_haute=haute, accord=accord, etiquette=etiquette, formule_autorisee=FORMULES[etiquette]))
    return faits


# ---------------------------------------------------------------- afficher

def _arrondi(x: float, unite: str) -> float:
    return round(x, 1 if unite == "°C" else 0) + 0.0      # + 0.0 : jamais « −0 »


def _nombre(x: float, unite: str, signe: bool = False) -> str:
    """0,1 °C ; un jour ; 1 % ; 1 mm. Virgule française et vrai signe moins."""
    x = _arrondi(x, unite)
    return f"{x:{'+' if signe and x else ''}.{1 if unite == '°C' else 0}f}".replace(".", ",").replace("-", "−")


def _unite(x: float, unite: str) -> str:
    return "jour" if unite == "jours" and abs(_arrondi(x, unite)) < 2 else unite


def sens(f: Fait) -> Sens:
    """Ce que le texte a le droit de dire : augmente, diminue, ou ni l'un ni l'autre."""
    v = _arrondi(f.valeur, f.unite)
    if f.borne_basse is not None and _arrondi(f.borne_basse, f.unite) < 0 < _arrondi(f.borne_haute, f.unite):
        return "incertain"
    return "stable" if v == 0 else "hausse" if v > 0 else "baisse"


def afficher(f: Fait) -> str:
    """Le texte qui remplace l'étiquette.

    « 13 jours (entre 8 et 20 jours) » après « augmente de » ou « diminue de » : le signe est dans le verbe.
    « un changement de −6 % (entre −19 et +8 %) » si le signe est incertain, après « montre » ou « indique ».
    """
    s, u = sens(f), f.unite
    if s in ("hausse", "baisse"):
        principal = f"{_nombre(abs(f.valeur), u)}{ESPACE}{_unite(f.valeur, u)}"
        if f.borne_basse is None:
            return principal
        a, b = (f.borne_basse, f.borne_haute) if s == "hausse" else (-f.borne_haute, -f.borne_basse)
        return f"{principal} (entre {_nombre(a, u)} et {_nombre(b, u)}{ESPACE}{_unite(b, u)})"
    if s == "stable":
        texte = "un changement presque nul"
    else:
        texte = f"un changement de {_nombre(f.valeur, u, True)}{ESPACE}{_unite(f.valeur, u)}"
    if f.borne_basse is None:
        return texte
    return f"{texte} (entre {_nombre(f.borne_basse, u, True)} et {_nombre(f.borne_haute, u, True)}{ESPACE}{_unite(f.borne_haute, u)})"


def remplacer_etiquettes(texte: str, faits: Iterable[Fait]) -> str:
    connus = {f.id: f for f in faits}

    def valeur(m: re.Match) -> str:
        if m[1] not in connus:
            raise ValueError(f"Étiquette inconnue : {m[0]}.")
        return afficher(connus[m[1]])

    def courte(m: re.Match) -> str:
        f = connus[m[1]]
        if m[2] == "n":
            return _nombre(abs(f.valeur), f.unite)
        return f"{_nombre(abs(f.valeur) if m[2] == 'v' else f.valeur, f.unite, m[2] == 's')}{ESPACE}{_unite(f.valeur, f.unite)}"
    return ETIQUETTE_COURTE.sub(courte, ETIQUETTE.sub(valeur, texte))


def mode_emploi(f: Fait) -> str:
    """Comment placer l'étiquette dans une phrase."""
    e = f"{{{{{f.id}}}}}"
    return {"hausse": f"« augmente de {e} »", "baisse": f"« diminue de {e} »"}.get(sens(f), f"« les simulations montrent {e} »")


def decrire_faits(faits: Iterable[Fait]) -> str:
    """Le tableau donné au Rédacteur. Sans les valeurs : il ne peut donc pas les recopier."""
    c = charger_config()
    return "\n".join(f"{f.id} | {NOMS[f.indicateur]} | {c['zones'][f.zone]['nom']} | {f.periode} | {SCENARIOS[f.scenario]} | {sens(f)} | "
                     f"écrire {mode_emploi(f)} | {f.formule_autorisee}" for f in faits)


# ---------------------------------------------------------------- choisir

def indicateurs_demandes(demande: str) -> tuple[str, ...]:
    """Les indicateurs qui répondent aux mots de l'utilisateur, le plus direct d'abord."""
    from src.agents.demandes import simplifier           # ici, pour éviter un import en boucle
    texte = simplifier(demande)
    mots = ((r"canicul|vagues? de chaleur", ("VCJ", "TX35")), (r"jours? (?:tres )?chauds?|35 ?°", ("TX35",)), (r"secheresse|secs?\b|seche", ("CDD", "PRtot")),
            (r"inondation|averse|orage|pluies? (?:tres )?(?:forte|extreme|intense)|fortes? pluie", ("RX1",)), (r"jours? de pluie|pluvieux", ("R1",)))
    return tuple(dict.fromkeys(i for motif, codes in mots if re.search(rf"\b(?:{motif})", texte) for i in codes))


def faits_de_section(faits: list[Fait], section: str, maximum: int = MAX_PAR_SECTION, premiers: tuple[str, ...] = ()) -> list[Fait]:
    """Les faits les plus utiles à une section : « temperature », « pluie », « incertitude » ou « resume ».

    Les deux scénarios d'un même fait restent ensemble : le lecteur peut les comparer. Ensuite, on équilibre
    les zones, les indicateurs et les périodes. `premiers` : ce que l'utilisateur a demandé passe devant. L'annexe garde tous les faits.
    """
    variables = {"temperature": ("tasmax",), "pluie": ("pr",)}.get(section, ("tasmax", "pr"))
    if section not in ("temperature", "pluie", "incertitude", "resume"):
        raise ValueError(f"Section inconnue : « {section} ».")
    groupes: dict[tuple, list[Fait]] = {}
    for f in faits:
        if variable_de(f.indicateur) in variables:
            groupes.setdefault((variable_de(f.indicateur), f.zone, f.indicateur, f.periode), []).append(f)
    vus, choisis, taille = Counter(), [], 0
    fragilite = {"fragile": 0, "moyen": 1, "solide": 2, "un_seul_modele": 2}

    def rang(cle: tuple) -> tuple:
        variable, zone, code, periode = cle
        importance = premiers.index(code) - 10 if code in premiers else ORDRE[variable].index(code)
        fragile = min(fragilite[f.etiquette] for f in groupes[cle]) if section == "incertitude" else 0
        return (vus["v", variable], vus["z", zone], fragile, vus["i", code] + importance, vus["p", periode], -int(periode[:4]))
    while groupes:
        cle = min(groupes, key=rang)
        groupe = groupes.pop(cle)
        if taille + len(groupe) > maximum:
            if taille:
                break
            groupe = groupe[:maximum]
        choisis += groupe
        taille += len(groupe)
        variable, zone, code, periode = cle
        vus.update([("v", variable), ("z", zone), ("i", code), ("p", periode)])
    return sorted(choisis, key=lambda f: (premiers.index(f.indicateur) if f.indicateur in premiers else len(premiers), f.id))


def faits_par_theme(faits: list[Fait], section: str, maximum: int, premiers: tuple[str, ...] = ()) -> list[Fait]:
    """Les faits d'une section du rapport : « temperature », « pluie » ou « resume ».

    Un thème est un indicateur à une période, pour TOUTES les zones et tous les scénarios : le lecteur peut comparer les zones.
    D'abord l'indicateur demandé, à la période la plus lointaine puis à la plus proche ; ensuite les autres indicateurs, de la même façon.
    """
    variables = {"temperature": ("tasmax",), "pluie": ("pr",), "resume": ("tasmax", "pr")}[section]
    listes = []
    for v in variables:
        siens = [f for f in faits if variable_de(f.indicateur) == v]
        presents = {f.indicateur for f in siens}
        codes = [i for i in dict.fromkeys([*premiers, *ORDRE[v]]) if i in presents]
        periodes = a_ecrire([f.periode for f in siens])
        if section == "resume":
            ordre = [(i, periodes[0]) for i in codes[:2]]
        else:
            ordre = [(i, p) for i in codes for p in periodes]
        listes.append([[f for f in siens if (f.indicateur, f.periode) == t] for t in ordre])
    choisis: list[Fait] = []
    for theme in (t for tour in zip_longest(*listes) for t in tour if t):          # la chaleur et la pluie à tour de rôle
        if choisis and len(choisis) + len(theme) > maximum:
            break
        choisis += theme[:maximum]
    return choisis


def zones_extremes(faits: list[Fait]) -> list[Fait]:
    """Pour chaque indicateur et chaque période : la zone qui change le moins et celle qui change le plus.

    La comparaison se fait sous le scénario le plus fort, entre les zones qui ont la même unité. Les autres zones sont dans les tableaux.
    """
    themes: dict[tuple[str, str], list[Fait]] = {}
    for f in faits:
        themes.setdefault((f.indicateur, f.periode), []).append(f)
    gardes = []
    for siens in themes.values():
        unite = Counter(f.unite for f in siens).most_common(1)[0][0]
        fort = max(f.scenario for f in siens)
        compares = sorted((f for f in siens if f.unite == unite and f.scenario == fort), key=lambda f: abs(f.valeur))
        gardes += [f for f in siens if f.zone in (compares[0].zone, compares[-1].zone)]
    return gardes


# ---------------------------------------------------------------- le nœud du graphe

def noeud_faits(etat: Etat, services: Services) -> dict:
    """Calcule les faits et les sources d'incertitude. Un modèle illisible est signalé au Superviseur, qui demandera un remplaçant."""
    plan = Plan.model_validate(etat["plan"])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        try:
            modeles = [m["modele"] for m in etat["selection"]["retenus"]]
            toutes = valeurs_des_modeles(plan, modeles, etat["choix_methodes"])
            faits = fabriquer_faits(plan, etat["selection"], etat["choix_methodes"], {c: x for c, x in toutes.items() if c[3] in plan.scenarios})
            incertitude = bilan_des_parts(toutes, plan.variables, plan.indicateurs, plan.zones, plan.periodes, modeles, charger_config()["scenarios"])
        except ModeleEnPanne as e:
            return {"modeles_casses": [e.modele], "alertes": [f"Faits impossibles à calculer pour {e}."]}
    alertes = methodes_absentes(toutes, plan.variables) if len(modeles) > 1 else []
    if seches := sorted({f.zone for f in faits if f.unite == "mm"}):
        noms = ", ".join(charger_config()["zones"][z]["nom"] for z in seches)
        alertes.append(f"Zone très sèche ({noms}) : la pluie est donnée en mm, un pourcentage n'aurait pas de sens.")
    for f in faits:
        if f.borne_basse is not None and not f.borne_basse <= f.valeur <= f.borne_haute:
            alertes.append(f"{f.id} : la valeur sort de son intervalle, la méthode choisie s'écarte des autres.")
    return {"faits": [f.model_dump() for f in faits], "incertitude": incertitude, "alertes": alertes}

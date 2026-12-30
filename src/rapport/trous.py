"""Le rapport à trous : un texte simple, écrit par le code, toujours correct.

Il remplace le modèle de langage quand celui-ci ne répond pas, ou quand une section garde des erreurs de nombres.
"""
from __future__ import annotations

import re
from collections import Counter

from src.agents.contrats import Fait, Section, variable_de
from src.config import charger_config
from src.periodes import en_liste
from src.rapport.faits import SCENARIOS, faits_par_theme, sens

TITRES = {"resume": "Résumé", "temperature": "Température", "pluie": "Précipitations", "incertitude": "Incertitudes"}
SUJETS = {
    "TXmoy": "la température maximale moyenne", "TXx": "la température du jour le plus chaud de l'année", "TX35": "le nombre de jours au-dessus de 35 °C",
    "VCJ": "le nombre de jours de vague de chaleur", "PRtot": "la pluie totale de l'année", "R1": "le nombre de jours de pluie",
    "CDD": "la plus longue série de jours secs", "RX1": "la plus forte pluie en un jour",
}
_VARIABLES = {"tasmax": "la température", "pr": "la pluie"}
_ORIGINES = {"modele": "du choix du modèle mondial", "scenario": "du scénario d'émissions", "methode": "de la méthode de correction",
             "combinaisons": "de la combinaison du modèle, du scénario et de la méthode"}
A_EGALITE = "presque autant"
_ACCORD = {"moyen": "La plupart des modèles indiquent ce changement.", "fragile": "Les modèles ne s'accordent pas sur ce changement."}


def phrases_des_sources(incertitude: list[dict]) -> list[str]:
    """D'où viennent les différences entre les résultats, une phrase par variable et par source. Deux sources presque égales sont citées ensemble."""
    groupes: dict[tuple[str, str], list[str]] = {}
    for x in incertitude:
        if x["nette"]:
            fin = f"surtout {_ORIGINES[x['dominante']]}"
        else:
            seconde = max((s for s in x["parts"] if s != x["dominante"]), key=x["parts"].get)
            fin = f"{A_EGALITE} {_ORIGINES[seconde]} que {_ORIGINES[x['dominante']]}"
        groupes.setdefault((x["variable"], fin), []).append(x["periode"])
    return [f"Pour {_VARIABLES[v]}, en {en_liste(periodes)}, les différences entre les résultats viennent {fin}." for (v, fin), periodes in groupes.items()]


def _phrases(groupe: list[Fait], avec_zone: bool = True) -> list[str]:
    """Un même indicateur, une zone, une période : les scénarios sont comparés dans une phrase quand c'est possible."""
    f = groupe[0]
    zone = f"Dans la zone {charger_config()['zones'][f.zone]['nom']}, en" if avec_zone else "En"
    debut = f"{zone} {f.periode}, "
    sujet = SUJETS[f.indicateur]
    clairs = all(sens(x) in ("hausse", "baisse") and x.etiquette in ("solide", "un_seul_modele") for x in groupe)
    if clairs and len({sens(x) for x in groupe}) == 1:
        verbe = "augmente" if sens(f) == "hausse" else "diminue"
        suite = " et ".join(f"de {{{{{x.id}}}}} sous {SCENARIOS[x.scenario]}" for x in groupe)
        fin = [] if f.etiquette == "un_seul_modele" else [f"Les modèles s'accordent sur {'ces changements' if len(groupe) > 1 else 'ce changement'}."]
        return [f"{debut}{sujet} {verbe} {suite}.", *fin]
    phrases = []
    for x in groupe:
        lieu = f"{debut}sous {SCENARIOS[x.scenario]}, "
        if sens(x) in ("hausse", "baisse"):
            phrases.append(f"{lieu}{sujet} {'augmente' if sens(x) == 'hausse' else 'diminue'} de {{{{{x.id}}}}}.")
        else:
            phrases.append(f"{lieu}les simulations montrent {{{{{x.id}}}}} pour {sujet}.")
        if x.etiquette in _ACCORD:
            phrases.append(_ACCORD[x.etiquette])
    return phrases


def section_a_trous(nom: str, faits: list[Fait], modeles: list[str], avertissements: list[str], une_seule_zone: bool = False) -> Section:
    """Une section complète. `faits` : ceux que `faits_de_section` a choisis.

    `une_seule_zone` : tout le rapport porte sur une zone, il suffit de la nommer au début.
    """
    paragraphes: list[str] = []
    if nom == "incertitude":
        paragraphes = [" ".join(a if a.endswith(".") else f"{a}." for a in avertissements)] if avertissements else []
    groupes: dict[tuple, list[Fait]] = {}
    for f in faits:
        groupes.setdefault((f.zone, f.indicateur, f.periode), []).append(f)
    une_zone, deja = len({f.zone for f in faits}) == 1 and une_seule_zone, False
    for groupe in groupes.values():
        paragraphes.append(" ".join(_phrases(groupe, not (une_zone and deja))))
        deja = True
    return Section(titre_section=TITRES[nom], paragraphes=paragraphes, faits_utilises=[f.id for f in faits])


def resume_de_plusieurs_zones(faits: list[Fait], premiers: tuple[str, ...] = ()) -> Section:
    """À partir de quatre zones, énumérer chaque zone n'est plus un résumé : on donne la plus petite et la plus grande valeur."""
    noms, paragraphes = {z: d["nom"] for z, d in charger_config()["zones"].items()}, []
    choisis = faits_par_theme(faits, "resume", 10**6, premiers)
    codes = {variable_de(f.indicateur): f.indicateur for f in reversed(choisis)}                    # le premier indicateur de chaque variable
    for v in ("tasmax", "pr"):
        siens = [f for f in choisis if f.indicateur == codes.get(v)]
        if not siens:
            continue
        unite = Counter(f.unite for f in siens).most_common(1)[0][0]
        memes, autres = [f for f in siens if f.unite == unite], [f for f in siens if f.unite != unite]
        groupes = {s: sorted((f for f in memes if f.scenario == s), key=lambda f: abs(f.valeur)) for s in dict.fromkeys(f.scenario for f in memes)}
        if len({f.valeur > 0 for f in memes}) == 1:
            verbe = "augmente" if memes[0].valeur > 0 else "diminue"
            suite = " et ".join(f"de {{{{{g[0].id}|v}}}} ({noms[g[0].zone]}) à {{{{{g[-1].id}|v}}}} ({noms[g[-1].zone]}) sous {SCENARIOS[s]}" for s, g in groupes.items())
            phrases = [f"En {siens[0].periode}, {SUJETS[codes[v]]} {verbe} {suite}."]
        else:
            tries = {s: sorted(g, key=lambda f: f.valeur) for s, g in groupes.items()}
            suite = " et ".join(f"de {{{{{g[0].id}|s}}}} ({noms[g[0].zone]}) à {{{{{g[-1].id}|s}}}} ({noms[g[-1].zone]}) sous {SCENARIOS[s]}" for s, g in tries.items())
            phrases = [f"En {siens[0].periode}, le changement va {suite} pour {SUJETS[codes[v]]}."]
        for zone in dict.fromkeys(f.zone for f in autres):
            suite = " et de ".join(f"{{{{{f.id}|s}}}} sous {SCENARIOS[f.scenario]}" for f in autres if f.zone == zone)
            phrases.append(f"Dans la zone {noms[zone]}, trop sèche pour un pourcentage, le changement est de {suite}.")
        faibles: dict[str, list[str]] = {}
        for f in siens:
            if f.etiquette != "solide":
                faibles.setdefault(noms[f.zone], []).append(SCENARIOS[f.scenario])
        phrases.append(f"Le signe reste incertain pour {' et '.join(f'{z} ({" et ".join(x)})' for z, x in faibles.items())}." if faibles else "Les modèles s'accordent dans toutes ces zones.")
        paragraphes.append(" ".join(phrases))
    ids = list(dict.fromkeys(i for p in paragraphes for i in re.findall(r"F\d{3}", p)))
    return Section(titre_section=TITRES["resume"], paragraphes=paragraphes, faits_utilises=ids)

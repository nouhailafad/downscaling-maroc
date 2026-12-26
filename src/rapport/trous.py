"""Le rapport à trous : un texte simple, écrit par le code, toujours correct.

Il remplace le modèle de langage quand celui-ci ne répond pas, ou quand une section garde des erreurs de nombres.
"""
from __future__ import annotations

from src.agents.contrats import Fait, Section
from src.config import charger_config
from src.rapport.faits import SCENARIOS, sens

TITRES = {"resume": "Résumé", "temperature": "Température et canicules", "pluie": "Pluie et sécheresse",
          "incertitude": "Ce qui est sûr, ce qui l'est moins", "methode": "Méthode"}
SUJETS = {
    "TXmoy": "la température maximale moyenne", "TXx": "la température du jour le plus chaud de l'année", "TX35": "le nombre de jours au-dessus de 35 °C",
    "VCJ": "le nombre de jours de vague de chaleur", "PRtot": "la pluie totale de l'année", "R1": "le nombre de jours de pluie",
    "CDD": "la plus longue série de jours secs", "RX1": "la plus forte pluie en un jour",
}
DEFINITIONS = {
    "VCJ": "Une vague de chaleur dure au moins trois jours, plus chauds que la plupart des jours d'été du passé.",
    "CDD": "Un jour sec est un jour presque sans pluie.",
}
_VARIABLES = {"tasmax": "la température", "pr": "la pluie"}
_ORIGINES = {"modele": "du choix du modèle mondial", "scenario": "du scénario d'émissions", "methode": "de la méthode de correction",
             "combinaisons": "de la combinaison du modèle, du scénario et de la méthode"}
_ACCORD = {"moyen": "La plupart des modèles indiquent ce changement.", "fragile": "Les modèles ne s'accordent pas sur ce changement."}


def phrases_des_sources(incertitude: list[dict]) -> list[str]:
    """D'où viennent les différences entre les résultats, une phrase par variable et par source."""
    groupes: dict[tuple[str, str], list[str]] = {}
    for x in incertitude:
        groupes.setdefault((x["variable"], x["dominante"]), []).append(x["periode"])
    return [f"Pour {_VARIABLES[v]}, en {' et en '.join(periodes)}, les différences entre les résultats viennent surtout {_ORIGINES[s]}." for (v, s), periodes in groupes.items()]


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
    if nom == "methode":
        paragraphes = [f"Ce rapport utilise {'un modèle climatique mondial' if len(modeles) == 1 else 'plusieurs modèles climatiques mondiaux'} : {', '.join(modeles)}.",
                       "Leurs résultats sont trop grossiers pour une région. Une correction statistique les compare à ERA5 sur le passé, puis applique la même correction au futur.",
                       "Le scénario SSP2-4.5 suppose des émissions moyennes de gaz à effet de serre, et SSP5-8.5 des émissions très fortes. Ce sont des hypothèses, pas des prévisions."]
    else:
        if nom == "incertitude":
            paragraphes = [a if a.endswith(".") else f"{a}." for a in avertissements]
            if len({f.etiquette == "solide" for f in faits}) == 2:
                paragraphes.append("Voici d'abord les résultats les plus solides, puis les plus fragiles.")
        groupes: dict[tuple, list[Fait]] = {}
        for f in faits:
            groupes.setdefault((f.zone, f.indicateur, f.periode), []).append(f)
        definis, une_zone, deja = set(), len({f.zone for f in faits}) == 1 and une_seule_zone, False
        for (_, code, _), groupe in groupes.items():
            texte = _phrases(groupe, not (une_zone and deja))
            deja = True
            if code in DEFINITIONS and code not in definis and nom != "resume":
                texte.append(DEFINITIONS[code])
                definis.add(code)
            paragraphes.append(" ".join(texte))
    return Section(titre_section=TITRES[nom], paragraphes=paragraphes, faits_utilises=[f.id for f in faits] if nom != "methode" else [])

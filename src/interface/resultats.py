"""Explorer les résultats d'une étude : une valeur, sa carte, les autres régions, et d'où vient l'incertitude.

Tout est lu : les faits sont dans l'état de l'étude, les cartes dans un fichier déjà calculé.
"""
from __future__ import annotations

from html import escape

import streamlit as st

from src.agents.contrats import Fait, variable_de
from src.config import charger_config
from src.interface import recit, style
from src.rapport import cartes_du_rapport as cartes
from src.rapport.assemblage import _cellule, valeur_signee
from src.rapport.faits import SCENARIOS, indicateurs_demandes
from src.science.incertitude import en_pourcents
from src.science.indices import NOMS

SOURCES = {"modele": "Modèle climatique", "scenario": "Scénario", "methode": "Méthode de correction", "combinaisons": "Combinaisons"}
_TEINTES = ("#3a3a3a", "#787878", "#aeaeae", "#dcdcdc")


def faits_de(etat: dict) -> list[Fait]:
    return [Fait.model_validate(f) for f in etat.get("faits") or []]


def nom_zone(z: str) -> str:
    return charger_config()["zones"][z]["nom"]


def fiche(f: Fait) -> str:
    """La valeur choisie, avec tout ce qu'il faut pour ne pas la citer de travers."""
    accord = ""
    if f.accord:
        oui, total = f.accord.split("/")
        accord = f"{oui} modèles sur {total} donnent le même sens de changement. "
    return (f'<p class="valeur">{escape(valeur_signee(f))}</p>'
            f'<p class="chapeau">{style.texte(f"{NOMS[f.indicateur]}, {nom_zone(f.zone)}, {f.periode}, {SCENARIOS[f.scenario]}, par rapport à 1981-2014.")}</p>'
            f'<p class="note">{style.texte(f"{accord}{f.formule_autorisee}. Repère dans le rapport : {f.id}.")}</p>')


def tableau_des_regions(faits: list[Fait], code: str, zone: str) -> str:
    """Toutes les valeurs d'un indicateur : une ligne par région. La région choisie est en couleur."""
    siens = {(f.zone, f.periode, f.scenario): f for f in faits if f.indicateur == code}
    zones, colonnes = list(dict.fromkeys(k[0] for k in siens)), sorted({k[1:] for k in siens})
    unites = {z: next(f.unite for k, f in siens.items() if k[0] == z) for z in zones}
    lignes = [(f"{nom_zone(z)} ({unites[z]})" if len(set(unites.values())) > 1 else nom_zone(z), *(_cellule(siens[z, *c]) if (z, *c) in siens else "-" for c in colonnes)) for z in zones]
    unite = "" if len(set(unites.values())) > 1 else f" ({next(iter(unites.values()))})"
    html = style.titre(f"{NOMS[code]}{unite}", 3) + '<div class="large">' + style.tableau(["Région", *(f"{p}\n{SCENARIOS[s]}" for p, s in colonnes)], lignes, tuple(range(1, len(colonnes) + 1)), zones.index(zone)) + "</div>"
    note = "Entre crochets : du 10e au 90e centile. " if any(f.borne_basse is not None for f in siens.values()) else ""
    return html + f'<p class="note">{note}{"† : les modèles ne s'accordent pas sur le sens du changement." if any(f.etiquette == "fragile" for f in siens.values()) else ""}</p>'


def parts(incertitude: list[dict], variable: str, periode: str) -> str:
    """D'où viennent les différences entre les résultats : une barre, avec les pourcentages écrits."""
    x = next((x for x in incertitude if (x["variable"], x["periode"]) == (variable, periode)), None)
    if x is None:
        return ""
    pour_cent = en_pourcents(x["parts"])
    barre = "".join(f'<span style="width:{pour_cent[s]}%;background:{style.ACCENT if s == x["dominante"] else t}"></span>' for s, t in zip(SOURCES, _TEINTES, strict=True) if pour_cent[s])
    legende = "".join(f'<li><i style="background:{style.ACCENT if s == x["dominante"] else t}"></i>{escape(SOURCES[s])} : {pour_cent[s]} %</li>' for s, t in zip(SOURCES, _TEINTES, strict=True))
    quoi = {"tasmax": "la température", "pr": "la pluie"}[variable]
    return (style.titre("D'où vient l'incertitude", 3) + f'<div class="parts">{barre}</div><ul class="parts-legende">{legende}</ul>'
            f'<p class="note">{style.texte(f"Part de chaque source dans les différences entre les résultats, pour {quoi} en {periode}, en moyenne sur les régions et les indicateurs de l'étude.")}</p>')


@st.cache_data(show_spinner=False, max_entries=64)
def _carte(modeles: tuple[str, ...], variable: str, choix: dict, code: str, periode: str, scenario: str, zone: str) -> bytes | None:
    ds = cartes.champs_gardes(list(modeles), variable, choix)
    return None if ds is None else cartes.carte_seule(ds, code, periode, scenario, [zone], len(modeles) > 1)


def _choisir(colonne, libelle: str, options: list[str], cle: str, noms) -> str:
    return colonne.selectbox(libelle, options, key=cle, format_func=noms)


def afficher(info: dict) -> None:
    etat, faits = info["etat"], faits_de(info["etat"])
    if not faits:
        style.bloc('<p class="note">Les résultats apparaissent ici quand les changements sont calculés.</p>')
        return
    i = info["id"]
    a, b, c, d = st.columns([1.5, 1.2, 1, 1])
    presents = list(dict.fromkeys(f.indicateur for f in faits))
    demandes = [x for x in indicateurs_demandes(info["demande"]) if x in presents]                       # ce que la question demande passe devant
    code = _choisir(a, "Indicateur", list(dict.fromkeys([*demandes, *presents])), f"indicateur_{i}", lambda x: NOMS[x])
    zone = _choisir(b, "Région", list(dict.fromkeys(f.zone for f in faits)), f"zone_{i}", nom_zone)
    periode = _choisir(c, "Période", sorted({f.periode for f in faits}), f"periode_{i}", str)
    scenario = _choisir(d, "Scénario", sorted({f.scenario for f in faits}), f"scenario_{i}", lambda x: SCENARIOS[x])
    choisi = next((f for f in faits if (f.indicateur, f.zone, f.periode, f.scenario) == (code, zone, periode, scenario)), None)
    variable = variable_de(code)
    gauche, droite = st.columns([1, 1.25], gap="large")
    with gauche:
        _montrer_carte(etat, variable, code, periode, scenario, zone)
    with droite:
        style.bloc((fiche(choisi) if choisi else style.avis("Pas de valeur pour ce choix.")) + tableau_des_regions(faits, code, zone) + parts(etat.get("incertitude") or [], variable, periode))


def _montrer_carte(etat: dict, variable: str, code: str, periode: str, scenario: str, zone: str) -> None:
    if code not in cartes.UNITES:
        possibles = recit.liste([NOMS[x].lower() for x in cartes.UNITES if variable_de(x) == variable])
        style.bloc(f'<p class="note">{style.texte(f"Pas de carte pour cet indicateur. Les cartes existent pour : {possibles}.")}</p>')
        return
    modeles = tuple(m["modele"] for m in etat["selection"]["retenus"])
    image = _carte(modeles, variable, etat["choix_methodes"][variable], code, periode, scenario, zone)
    if image is None:
        style.bloc('<p class="note">La carte de cette étude n\'est plus gardée sur cet ordinateur. Relance la même question pour la refaire.</p>')
        return
    st.image(image, width="stretch")
    style.bloc(f'<p class="note">{style.texte(f"Médiane de {len(modeles)} modèles. Hachures : les modèles ne s'accordent pas sur le sens. Trait épais : région choisie. Gris : hors des six régions, ou trop sec pour un pourcentage. Les couleurs gardent la même échelle quand on change de période ou de scénario.")}</p>')


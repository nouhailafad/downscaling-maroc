"""Explorer les résultats d'une étude : une valeur, sa carte, les autres régions, et d'où vient l'incertitude.

Tout est lu : les faits sont dans l'état de l'étude, les cartes dans un fichier déjà calculé.
"""
from __future__ import annotations

import math
from html import escape

import streamlit as st

from src.agents.contrats import Fait, variable_de
from src.config import charger_config
from src.interface import mouvement, recit, style
from src.rapport import cartes_du_rapport as cartes
from src.rapport.assemblage import COLONNES_MAX, _cellule, valeur_signee
from src.rapport.faits import SCENARIOS, _nombre, _unite, indicateurs_demandes
from src.science.incertitude import en_pourcents
from src.science.indices import NOMS

SOURCES = {"modele": "Modèle climatique", "scenario": "Scénario", "methode": "Méthode de correction", "combinaisons": "Combinaisons"}
_TEINTES = ("#e4e6ea", "#aeb3bb", "#767c86", "#4b5059")


def faits_de(etat: dict) -> list[Fait]:
    return [Fait.model_validate(f) for f in etat.get("faits") or []]


def nom_zone(z: str) -> str:
    return charger_config()["zones"][z]["nom"]


def fiche(f: Fait, avant: Fait | None = None) -> str:
    """La valeur choisie, avec tout ce qu'il faut pour ne pas la citer de travers. `avant` : la valeur affichée juste avant."""
    accord = ""
    if f.accord:
        oui, total = f.accord.split("/")
        accord = f"{oui} modèles sur {total} donnent le même sens de changement. "
    nombre, unite = _nombre(f.valeur, f.unite, True), _unite(f.valeur, f.unite)
    ancien = _nombre(avant.valeur, avant.unite, True) if avant and avant.unite == f.unite else ""
    return (f'<p class="valeur{" longue" if len(nombre) > 3 else ""}">{mouvement.rouler(escape(nombre), ancien)}<small>{escape(unite)}</small></p>'
            f'<p class="chapeau">{style.texte(f"{NOMS[f.indicateur]}, {nom_zone(f.zone)}, {f.periode}, {SCENARIOS[f.scenario]}, par rapport à 1981-2014\u00a0: {valeur_signee(f)}.")}</p>'
            f'<p class="note">{style.texte(f"{accord}{f.formule_autorisee}. Repère dans le rapport : {f.id}.")}</p>')


def _graduations(bas: float, haut: float) -> list[float]:
    """Quatre à sept repères ronds, zéro compris."""
    bas, haut = min(bas, 0.0), max(haut, 0.0)
    brut = (haut - bas or 1.0) / 5
    dizaine = 10 ** math.floor(math.log10(brut))
    pas = next(m * dizaine for m in (1, 2, 5, 10) if m * dizaine >= brut)
    return [k * pas for k in range(math.floor(bas / pas), math.ceil(haut / pas) + 1)]


def _sur_l_axe(faits: list[Fait], choisi: Fait) -> tuple[list[Fait], list[float]]:
    """Les scénarios à montrer ensemble, et les repères de leur axe."""
    siens = sorted((f for f in faits if (f.indicateur, f.zone, f.periode) == (choisi.indicateur, choisi.zone, choisi.periode) and f.borne_basse is not None), key=lambda f: f.scenario)
    return siens, _graduations(min(f.borne_basse for f in siens), max(f.borne_haute for f in siens)) if siens else []


def intervalles(faits: list[Fait], choisi: Fait, avant: Fait | None = None) -> str:
    """Les deux scénarios sur le même axe : la valeur, et l'intervalle du 10e au 90e centile. Le choix en cours est en couleur.

    Les barres glissent depuis les anciennes seulement si l'axe est le même : sinon, le trajet n'aurait pas de sens.
    """
    siens, reperes = _sur_l_axe(faits, choisi)
    if not siens:
        return ""
    anciens, vieux = _sur_l_axe(faits, avant) if avant and avant.indicateur == choisi.indicateur else ([], [])
    depuis = {f.scenario: f for f in anciens} if vieux == reperes else {}
    debut, etendue = reperes[0], reperes[-1] - reperes[0]
    decimales = 0 if all(float(v).is_integer() for v in reperes) else 1

    def x(v: float) -> str:
        return f"{(v - debut) / etendue * 100:.1f}%"

    def signe(v: float) -> str:
        return f"{v:+.{decimales}f}".replace("-", "−").replace(".", ",") if v else "0"
    traits = "".join(f'<i class="repere{" zero" if v == 0 else ""}" style="left:{x(v)}"></i><span class="gradue" style="left:{x(v)}">{signe(v)}</span>' for v in reperes)
    for f in siens:
        largeur = f"{(f.borne_haute - f.borne_basse) / etendue * 100:.1f}%"
        o, glisse, ecart, point = depuis.get(f.scenario), " pousse", "", ""
        if o:
            glisse, ecart, point = " glisse", f";--d:{(o.borne_basse - f.borne_basse) / etendue * 100:.1f}", f";--d:{(o.valeur - f.valeur) / etendue * 100:.1f}"
        taille = f";--e:{(o.borne_haute - o.borne_basse) / (f.borne_haute - f.borne_basse):.3f}" if o and f.borne_haute > f.borne_basse else ""
        traits += (f'<div class="barre-s{" choisie" if f.id == choisi.id else ""}{glisse}"><span style="left:{x(f.borne_basse)}{ecart}">{escape(SCENARIOS[f.scenario])}</span>'
                   f'<b style="left:{x(f.borne_basse)};width:{largeur}{ecart}{taille}"></b><em style="left:{x(f.valeur)}{point}"></em></div>')
    return f'<div class="intervalles">{traits}</div><p class="note">Changement ({escape(choisi.unite)}) : la valeur, et du 10e au 90e centile.</p>'


def tableau_des_regions(faits: list[Fait], code: str, zone: str, scenario: str) -> str:
    """Les valeurs d'un indicateur : une ligne par région. La région choisie est en couleur.

    L'écran n'a la place que pour quatre colonnes de valeurs. Avec plus de deux périodes, on lit l'évolution dans le temps, pour le scénario choisi.
    """
    siens = {(f.zone, f.periode, f.scenario): f for f in faits if f.indicateur == code}
    un_seul = len({k[1:] for k in siens}) > COLONNES_MAX
    if un_seul:
        siens = {k: f for k, f in siens.items() if k[2] == scenario}
    zones, colonnes = list(dict.fromkeys(k[0] for k in siens)), sorted({k[1:] for k in siens})
    unites = {z: next(f.unite for k, f in siens.items() if k[0] == z) for z in zones}
    lignes = [(f"{nom_zone(z)} ({unites[z]})" if len(set(unites.values())) > 1 else nom_zone(z), *(_cellule(siens[z, *c]) if (z, *c) in siens else "-" for c in colonnes)) for z in zones]
    unite = "" if len(set(unites.values())) > 1 else f" ({next(iter(unites.values()))})"
    html = style.titre(f"{NOMS[code]}{unite}{f', {SCENARIOS[scenario]}' if un_seul else ''}", 3) + '<div class="large">' + style.tableau(["Région", *(p if un_seul else f"{p}\n{SCENARIOS[s]}" for p, s in colonnes)], lignes, tuple(range(1, len(colonnes) + 1)), zones.index(zone)) + "</div>"
    note = "Entre crochets : du 10e au 90e centile. " if any(f.borne_basse is not None for f in siens.values()) else ""
    return html + f'<p class="note">{note}{"† : les modèles ne s'accordent pas sur le sens du changement." if any(f.etiquette == "fragile" for f in siens.values()) else ""}</p>'


def parts(incertitude: list[dict], variable: str, periode: str) -> str:
    """D'où viennent les différences entre les résultats : une barre, avec les pourcentages écrits."""
    x = next((x for x in incertitude if (x["variable"], x["periode"]) == (variable, periode)), None)
    if x is None:
        return ""
    pour_cent = en_pourcents(x["parts"])
    barre = "".join(f'<span style="width:{pour_cent[s]}%;background:{style.VIF if s == x["dominante"] else t}"></span>' for s, t in zip(SOURCES, _TEINTES, strict=True) if pour_cent[s])
    legende = "".join(f'<li><i style="background:{style.VIF if s == x["dominante"] else t}"></i>{escape(SOURCES[s])} : {pour_cent[s]} %</li>' for s, t in zip(SOURCES, _TEINTES, strict=True))
    quoi = {"tasmax": "la température", "pr": "la pluie"}[variable]
    return (style.titre("D'où vient l'incertitude", 3) + f'<div class="parts">{barre}</div><ul class="parts-legende">{legende}</ul>'
            f'<p class="note">{style.texte(f"Part de chaque source dans les différences entre les résultats, pour {quoi} en {periode}, en moyenne sur les régions et les indicateurs de l'étude.")}</p>')


@st.cache_data(show_spinner=False, max_entries=64)
def _carte(modeles: tuple[str, ...], variable: str, choix: dict, code: str, periode: str, scenario: str, zone: str) -> bytes | None:
    ds = cartes.champs_gardes(list(modeles), variable, choix)
    return None if ds is None else cartes.carte_seule(ds, code, periode, scenario, [zone], len(modeles) > 1)


def _choisir(colonne, libelle: str, options: list[str], cle: str, noms) -> str:
    return colonne.selectbox(libelle, options, key=cle, format_func=noms)


def premiers(demande: str, presents: list[str]) -> list[str]:
    """Ce que la question demande, en commençant par un indicateur qui a une carte."""
    return sorted((x for x in indicateurs_demandes(demande) if x in presents), key=lambda x: x not in cartes.UNITES)


def afficher(info: dict) -> None:
    etat, faits = info["etat"], faits_de(info["etat"])
    if not faits:
        style.bloc('<p class="note">Les résultats apparaissent ici quand les changements sont calculés.</p>')
        return
    i = info["id"]
    a, b, c, d = st.columns([1.5, 1.2, 1, 1])
    presents = list(dict.fromkeys(f.indicateur for f in faits))
    demandes = premiers(info["demande"], presents)
    code = _choisir(a, "Indicateur", list(dict.fromkeys([*demandes, *presents])), f"indicateur_{i}", lambda x: NOMS[x])
    zone = _choisir(b, "Région", list(dict.fromkeys(f.zone for f in faits)), f"zone_{i}", nom_zone)
    periode = _choisir(c, "Période", sorted({f.periode for f in faits}), f"periode_{i}", str)
    scenario = _choisir(d, "Scénario", sorted({f.scenario for f in faits}), f"scenario_{i}", lambda x: SCENARIOS[x])
    choisi = next((f for f in faits if (f.indicateur, f.zone, f.periode, f.scenario) == (code, zone, periode, scenario)), None)
    cle = f"choix_{i}"
    ancien = mouvement.precedent(cle, (code, zone, periode, scenario))
    avant = next((f for f in faits if (f.indicateur, f.zone, f.periode, f.scenario) == ancien), None)
    variable = variable_de(code)
    if code in cartes.UNITES:
        gauche, milieu, droite = st.columns([1, 1.35, .85], gap="large")
    else:                                                # pas de carte : deux colonnes, sans trou au milieu
        gauche, droite = st.columns(2, gap="large")
    with gauche:
        style.bloc(fiche(choisi, avant) + intervalles(faits, choisi, avant) if choisi else style.avis("Pas de valeur pour ce choix."))
    if code in cartes.UNITES:
        with milieu, st.container(key=f"carte_{mouvement.tour(cle)}"):
            _montrer_carte(etat, variable, code, periode, scenario, zone)
    with droite:
        style.bloc(parts(etat.get("incertitude") or [], variable, periode))
        if code not in cartes.UNITES:
            _montrer_carte(etat, variable, code, periode, scenario, zone)
    style.bloc(tableau_des_regions(faits, code, zone, scenario))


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


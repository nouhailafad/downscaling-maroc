"""Les cartes d'une exécution : la médiane des modèles retenus, en chaque point des six zones.

Elles utilisent les indicateurs déjà calculés pour les faits : aucun nouveau calcul climatique.
"""
from __future__ import annotations

import warnings
from pathlib import Path

import numpy as np
import xarray as xr

from src.agents.etat import Etat
from src.config import charger_config
from src.rapport.cartes import carte
from src.rapport.faits import SCENARIOS, _reglages, indicateurs_demandes
from src.science.execution import points_de_calcul
from src.science.indices import calculer_indices, carte_changement, cle_futur

STYLES = {"TXmoy": ("changement_tasmax", "Température maximale moyenne"), "TX35": ("changement_jours_chauds", "Jours au-dessus de 35 °C en plus"),
          "VCJ": ("changement_jours_chauds", "Jours de vague de chaleur en plus"), "PRtot": ("changement_pr", "Pluie totale de l'année")}
PAR_DEFAUT = {"tasmax": "TXmoy", "pr": "PRtot"}


def indicateur_de_la_carte(variable: str, etat: Etat) -> str:
    """Ce que l'utilisateur a demandé si on sait le dessiner, sinon l'indicateur principal."""
    possibles = [i for i in indicateurs_demandes(etat["demande"]) if i in STYLES and i in charger_config()["indicateurs_par_variable"][variable]]
    return next((i for i in possibles if i in etat["plan"]["indicateurs"]), PAR_DEFAUT[variable])


def dessiner(etat: Etat, dossier: Path) -> list[dict]:
    """Une planche par variable, une carte par scénario, pour la période la plus lointaine. Renvoie [{fichier, legende}]."""
    plan, modeles = etat["plan"], [m["modele"] for m in etat["selection"]["retenus"]]
    calcul, periode, planches = points_de_calcul("zones"), max(plan["periodes"]), []
    for variable in plan["variables"]:
        code = indicateur_de_la_carte(variable, etat)
        style, nom = STYLES[code]
        choix = etat["choix_methodes"][variable]
        series = [calculer_indices(m, variable, choix["methode"], _reglages(choix), etendue="zones") for m in modeles]
        champs = {}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)          # points de mer : aucune valeur
            for s in plan["scenarios"]:
                piles = [carte_changement(x["passe"], x[cle_futur(s, periode)], code, calcul) for x in series]
                champs[SCENARIOS[s]] = xr.concat(piles, "modele").median("modele")
        assert all(np.isfinite(c.values).any() for c in champs.values()), "carte vide"
        qui = f"médiane de {len(modeles)} modèles" if len(modeles) > 1 else modeles[0]
        fichier = carte(champs, style, f"{nom}, {periode}", dossier / f"carte_{variable}.png", note="Gris : hors des six zones, ou trop sec pour un pourcentage. Cadre : zone de la demande.",
                        zones=tuple(plan["zones"]) if len(plan["zones"]) < len(charger_config()["zones"]) else ())
        planches.append({"fichier": fichier.name, "legende": f"{nom} : changement entre 1981-2014 et {periode}, {qui}. Chaque case mesure environ 25 km, "
                                                             "mais les modèles mondiaux n'ont pas ce niveau de détail."})
    return planches

"""Lecture de config.yaml et des dossiers de données."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[1]
DOSSIERS = {"reelles": "donnees", "synthetiques": "donnees_synthetiques", "demo": "donnees_demo"}      # valeurs de MODE_DONNEES


@lru_cache(maxsize=1)
def charger_config() -> dict:
    """Lit config.yaml une seule fois."""
    with open(RACINE / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def dossier_donnees() -> Path:
    """Dossier des données.

    Vaut `donnees/` en temps normal. Avec la variable d'environnement
    MODE_DONNEES=synthetiques, vaut `donnees_synthetiques/` : on peut alors coder
    et tester sans attendre la fin des téléchargements.

    MODE_DONNEES=demo vaut `donnees_demo/` : les vrais résultats, déjà calculés, livrés avec le code.

    La variable COPIE_DONNEES donne un autre dossier : les pannes de l'étape 7.3 y sont provoquées,
    jamais dans les vraies données.
    """
    if copie := os.environ.get("COPIE_DONNEES"):
        return Path(copie)
    mode = os.environ.get("MODE_DONNEES", "reelles")
    if mode not in DOSSIERS:
        raise ValueError(f"MODE_DONNEES vaut « {mode} » : utilise {', '.join(f'« {m} »' for m in DOSSIERS)}.")
    return RACINE / DOSSIERS[mode]


def mode_demo() -> bool:
    """Démonstration : les résultats sont là, pas les séries quotidiennes. Rien ne peut être recalculé."""
    return dossier_donnees() == RACINE / DOSSIERS["demo"]


def chemin_gcm(modele: str, variable: str, experience: str, debut: int, fin: int) -> Path:
    """Chemin d'un fichier de modèle mondial extrait par le notebook Colab."""
    return dossier_donnees() / "brut" / "cmip6" / f"{modele}_{variable}_{experience}_{debut}_{fin}.nc"


def chemin_era5(variable: str, annee: int) -> Path:
    """Chemin d'une année d'ERA5."""
    return dossier_donnees() / "brut" / "era5" / f"era5_{variable}_{annee}.nc"


def boite_attendue() -> list[float]:
    """Rectangle [lat_min, lat_max, lon_min, lon_max] que chaque fichier doit couvrir."""
    c = charger_config()
    if dossier_donnees().name == "donnees_synthetiques":
        return c["boite_synthetique"]
    g = c["grille"]
    return [g["lat_min"], g["lat_max"], g["lon_min"], g["lon_max"]]

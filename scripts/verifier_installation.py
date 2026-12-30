"""Contrôle l'installation et l'état des données. Lancer : python scripts/verifier_installation.py"""
from __future__ import annotations

import importlib
import os
import shutil
import subprocess
import sys

import _commun  # noqa: F401

from src.config import RACINE, charger_config, chemin_era5, chemin_gcm
from src.llm.fournisseur import cles_par_nom

MODULES = ["xarray", "netCDF4", "cftime", "xsdba", "xclim", "regionmask", "matplotlib", "ee", "langgraph",
           "langgraph.checkpoint.sqlite", "pydantic", "openai", "mcp", "streamlit", "reportlab", "yaml", "dotenv"]


def main() -> int:
    erreurs = 0

    def ligne(ok: bool | None, texte: str) -> None:
        nonlocal erreurs
        erreurs += ok is False
        print({True: "[OK]    ", False: "[ERREUR]", None: "[À FAIRE]"}[ok], texte)

    v = sys.version_info
    ligne(v[:2] == (3, 12), f"Python {v.major}.{v.minor} (attendu : 3.12)")
    ligne(sys.prefix != sys.base_prefix, "Environnement virtuel .venv activé")
    ligne(shutil.which("git") is not None, "Git installé")
    for m in MODULES:
        try:
            importlib.import_module(m)
        except Exception as e:
            ligne(False, f"Bibliothèque {m} : {type(e).__name__} {str(e)[:80]}")
    ligne(True if not erreurs else None, "Bibliothèques contrôlées")

    env = RACINE / ".env"
    if env.exists():
        from dotenv import dotenv_values
        valeurs = dotenv_values(env)
        nombre = len(cles_par_nom())
        ligne(True if nombre else None, f"{nombre} clé(s) Gemini" if nombre else "Aucune clé Gemini : python scripts/cle.py ajouter")
        ligne(True if valeurs.get("EARTHENGINE_PROJET") else None, f"EARTHENGINE_PROJET {'rempli' if valeurs.get('EARTHENGINE_PROJET') else 'vide'} dans .env")
        if (RACINE / ".git").exists() and shutil.which("git"):
            ignore = subprocess.run(["git", "check-ignore", "-q", ".env"], cwd=RACINE).returncode == 0
            ligne(ignore, "Le fichier .env est ignoré par Git")
    else:
        ligne(None, "Fichier .env absent : copie .env.example")

    c = charger_config()
    a, b = c["periodes"]["passe"]
    for var in c["variables"]:
        n = sum(chemin_era5(var, y).exists() for y in range(a, b + 1))
        ligne(True if n == b - a + 1 else None, f"ERA5 {var} : {n} années sur {b - a + 1}")
    attendus = len(c["variables"]) * len(c["scenarios"]) * len(c["periodes"]["futurs"])
    for modele in c["modeles_candidats"]:
        n = sum(chemin_gcm(modele, var, "historical", a, b).exists() for var in c["variables"])
        f = sum(chemin_gcm(modele, var, s, x, y).exists() for var in c["variables"]
                for s in c["scenarios"] for x, y in c["periodes"]["futurs"].values())
        ligne(True if n == 2 and f == attendus else None, f"CMIP6 {modele} : passé {n}/2, futurs {f}/{attendus}")
    mode = os.environ.get("MODE_DONNEES", "reelles")
    print(f"\nMode de données : {mode}. {'Aucune erreur.' if not erreurs else f'{erreurs} erreur(s) à corriger.'}")
    return int(erreurs > 0)


if __name__ == "__main__":
    raise SystemExit(main())

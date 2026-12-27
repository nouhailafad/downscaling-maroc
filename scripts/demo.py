"""La démonstration : de vrais résultats, sans clé, sans téléchargement et sans Internet.

python scripts/demo.py            ouvre l'application dans le navigateur
python scripts/demo.py --essai    joue les trois exemples dans le terminal, puis s'arrête
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time

import _commun  # noqa: F401

from src.agents import lancement
from src.config import RACINE, dossier_donnees
from src.interface.accueil import EXEMPLES


def essai() -> int:
    bons = 0
    for question in EXEMPLES:
        debut = time.monotonic()
        s = lancement.demarrer(question, hors_ligne=True)
        auteurs = [x["auteur"] for x in (s.etat.get("brouillon") or {}).values()]
        bons += s.attend_humain
        print(f"[{'OK' if s.attend_humain else 'ÉCHEC'}] {question}\n     {len(s.etat.get('faits') or [])} résultats, {auteurs.count('agent')} section(s) écrite(s) par l'agent sur {len(auteurs)}, "
              f"{time.monotonic() - debut:.0f} s, dossier executions/{s.etat['id_execution']}", flush=True)
    print(f"DÉMONSTRATION : {bons} exemple(s) sur {len(EXEMPLES)}")
    return int(bons < len(EXEMPLES))


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="La démonstration, sans clé et sans données à télécharger.")
    p.add_argument("--essai", action="store_true", help="dans le terminal, sans ouvrir l'application")
    a = p.parse_args()
    os.environ["MODE_DONNEES"] = "demo"                   # pour ce programme, et pour l'application lancée d'ici
    os.environ.pop("COPIE_DONNEES", None)
    if not (dossier_donnees() / "prepare" / "manifeste.csv").exists():
        print("Le dossier donnees_demo/ est vide. Récupère le projet complet avec git clone.")
        return 1
    if a.essai:
        return essai()
    print("L'application s'ouvre dans le navigateur. Pour l'arrêter : Ctrl+C ici.", flush=True)
    try:
        return subprocess.call([sys.executable, "-m", "streamlit", "run", "app.py"], cwd=RACINE)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())

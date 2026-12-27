"""Provoque six pannes réelles sur une copie des données, et regarde comment le système réagit.

python scripts/pannes.py               les six, puis evaluation/resultats/pannes.json
python scripts/pannes.py 2 6           seulement celles-là
python scripts/pannes.py --garder      ne supprime pas la copie à la fin (environ 2,5 Go)

Aucun appel à Gemini. Les vraies données ne sont jamais touchées : leur empreinte est comparée avant et après.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime
import json
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

import _commun  # noqa: F401

from evaluation.pannes import DEMANDE, PANNES, copier_donnees, donnees_dans, empreinte, jouer, lancer, remettre, victime
from evaluation.scenarios import dossier_propre
from src.config import RACINE, dossier_donnees

DOSSIER, RESULTATS = RACINE / "executions" / "pannes", RACINE / "evaluation" / "resultats" / "pannes.json"
LIGNES_DE_TRACE = 6


def montrer(c) -> None:
    print(f"   attendu : {c.attendu}")
    for x in c.observe:
        print(f"   - {x}")
    print("   trace :")
    for x in c.trace[:LIGNES_DE_TRACE]:
        print(f"      {x}")
    if len(c.trace) > LIGNES_DE_TRACE:
        print(f"      ... et {len(c.trace) - LIGNES_DE_TRACE} autre(s) ligne(s)")
    for x in c.problemes:
        print(f"   [PROBLÈME] {x}")
    print(f"   [{c.verdict.upper()}] {c.duree_s:.0f} s", flush=True)


def ecrire_resultats(constats: list) -> None:
    contenu = {"date": f"{datetime.date.today():%Y-%m-%d}", "systeme": sys.platform, "question": DEMANDE, "pannes": [dataclasses.asdict(c) for c in constats]}
    RESULTATS.parent.mkdir(parents=True, exist_ok=True)
    RESULTATS.write_text(json.dumps(contenu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Six pannes provoquées sur une copie des données.")
    p.add_argument("numeros", nargs="*", metavar="NUMERO", help=f"parmi {', '.join(PANNES)}")
    p.add_argument("--garder", action="store_true", help="garder la copie à la fin")
    p.add_argument("--victime", metavar="DOSSIER", help=argparse.SUPPRESS)              # programme sacrifié de la panne 6
    a = p.parse_args()
    if a.victime:
        victime(Path(a.victime))
        return 0
    if inconnus := set(a.numeros) - set(PANNES):
        p.error(f"pannes inconnues : {', '.join(sorted(inconnus))}")
    vraies = dossier_donnees()
    if not (vraies / "prepare" / "manifeste.csv").exists():
        print("Données préparées absentes. Lance d'abord : python scripts/preparer_donnees.py")
        return 1

    dossier, debut, avant = dossier_propre(DOSSIER), time.monotonic(), empreinte(vraies)
    copie, constats = dossier / "donnees", []
    copie.mkdir()
    try:
        print("Copie des données...", flush=True)
        print(f"   {copier_donnees(vraies, copie):.1f} Go copiés en {time.monotonic() - debut:.0f} s", flush=True)
        with donnees_dans(copie):
            temoin = lancer("temoin", dossier)
            print(f"Témoin, sans panne : « {DEMANDE} »\n   {len(temoin.nombres())} résultats avec {', '.join(temoin.retenus)}", flush=True)
            for numero in a.numeros or PANNES:
                print(f"\n== {numero}. {PANNES[numero][0]}", flush=True)
                constats.append(jouer(numero, dossier, temoin))
                montrer(constats[-1])
                remettre(vraies, copie)
    except OSError as e:
        print(f"[ÉCHEC] {e}")
        return 1
    finally:
        if not a.garder:
            shutil.rmtree(copie, ignore_errors=True)

    print("\n===== BILAN =====")
    for c in constats:
        print(f"{c.numero}  {c.panne:<40} {c.verdict}")
    intactes = empreinte(vraies) == avant
    print(f"Vraies données : {'intactes' if intactes else 'MODIFIÉES'}")
    comptes = Counter(c.verdict for c in constats)
    if comptes["échec"] or not intactes:
        print(f"{comptes['échec']} panne(s) mal gérée(s)")
        return 1
    if len(constats) == len(PANNES):
        ecrire_resultats(constats)
        print(f"Résultats : {RESULTATS.relative_to(RACINE).as_posix()}")
    print(f"PANNES GÉRÉES : {len(constats)} sur {len(constats)}, {comptes['réparée']} réparée(s), {comptes['signalée']} signalée(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

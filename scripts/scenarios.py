"""Joue sept situations difficiles avec les vrais calculs. Aucun appel à Gemini, aucun fichier de données modifié.

python scripts/scenarios.py            les sept
python scripts/scenarios.py 2 5        seulement ceux-là
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import _commun  # noqa: F401

from evaluation.scenarios import SCENARIOS, dossier_propre, jouer, mourir
from src.config import RACINE, charger_config


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("numeros", nargs="*", metavar="NUMERO", help=f"parmi {', '.join(SCENARIOS)}")
    p.add_argument("--mourir", metavar="DOSSIER", help=argparse.SUPPRESS)          # programme sacrifié du scénario 7
    a = p.parse_args()
    if a.mourir:
        mourir(Path(a.mourir))
        return 0
    if inconnus := set(a.numeros) - set(SCENARIOS):
        p.error(f"scénarios inconnus : {', '.join(sorted(inconnus))}")
    dossier, echecs, limite = dossier_propre(RACINE / "executions" / "scenarios"), 0, charger_config()["limites"]["appels_llm"]
    for numero in a.numeros or SCENARIOS:
        titre, debut = SCENARIOS[numero][0], time.monotonic()
        print(f"\n== {numero}. {titre}", flush=True)
        try:
            r = jouer(numero, dossier)
        except Exception as e:                                                       # un plantage est justement un échec
            echecs += 1
            print(f"   [ÉCHEC] plantage, {type(e).__name__} : {e}")
            continue
        e = r.situation.etat
        methodes = ", ".join(f"{v} : {c['methode']}" for v, c in (e.get("choix_methodes") or {}).items())
        print(f"   statut {e['statut']} | {len(r.retenus)} modèle(s) : {', '.join(r.retenus)}\n   {methodes}")
        print(f"   nouveaux essais : {e.get('essais') or 'aucun'} | appels LLM : {e.get('appels_llm', 0)} sur {limite} | {time.monotonic() - debut:.0f} s")
        for x in e.get("alertes", []):
            if not x.startswith("PROVISOIRE"):
                print(f"   alerte : {x}")
        for x in r.problemes:
            print(f"   [PROBLÈME] {x}")
        echecs += bool(r.problemes)
        print(f"   {'[RÉUSSI]' if not r.problemes else '[ÉCHEC]'}", flush=True)
    print(f"\n{'SCÉNARIOS RÉUSSIS' if not echecs else f'{echecs} scénario(s) en échec'}")
    return int(echecs > 0)


if __name__ == "__main__":
    raise SystemExit(main())

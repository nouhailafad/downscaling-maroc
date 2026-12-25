"""Corrige un modèle avec EQM et QDM : durée, mémoire, valeurs plafonnées, changement futur.

python scripts/corriger.py                      modèle du socle, deux variables
python scripts/corriger.py --modele EC-Earth3
python scripts/corriger.py --neuf               refait les calculs sans lire le cache
"""
from __future__ import annotations

import argparse
import sys
import time

import _commun  # noqa: F401
import numpy as np
from sonder import _memoire_max

from src.config import charger_config, dossier_donnees
from src.science.execution import executer
from src.science.metriques import changement


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    c = charger_config()
    p = argparse.ArgumentParser()
    p.add_argument("--modele", default=c["modele_socle"], choices=c["modeles_candidats"])
    p.add_argument("--neuf", action="store_true")
    a = p.parse_args()
    if a.neuf:
        for f in (dossier_donnees() / "corrige").glob(f"{a.modele}_*.nc"):
            f.unlink()
    unites, limites = {"tasmax": "°C", "pr": "%"}, {v: c["qualite"][v]["max"] for v in c["variables"]}
    erreurs = 0
    print(f"Modèle : {a.modele}\n")
    for variable in c["variables"]:
        brut = executer(a.modele, variable, "interpolation", cache=False)
        futurs = list(brut.futurs)
        print(f"== {variable}, {brut.passe.sizes['point']} points. Changement moyen en {unites[variable]}")
        print(f"{'méthode':14} {'durée':>8} " + " ".join(f"{s} {q}".rjust(17) for s, q in futurs) + f" {'max passé':>10} {'max futur':>10} {'plafonnées':>11}")
        for methode in ("interpolation", "EQM", "QDM"):
            r = brut if methode == "interpolation" else executer(a.modele, variable, methode)
            signaux = [changement(r.futurs[f], r.passe, variable) for f in futurs]
            maxi = max(float(x.max()) for x in r.futurs.values())
            total = sum(s.get("rapports_plafonnes", 0) + s.get("valeurs_plafonnees", 0) for s in r.stats.values())
            pluies = sum(s.get("jours_de_pluie", 0) for s in r.stats.values())
            plafond = f"{100 * total / pluies:.1f} %" if pluies else "-"
            print(f"{methode:14} {'cache' if r.cache else f'{r.duree_s:.1f} s':>8} " + " ".join(f"{s:+17.2f}" for s in signaux)
                  + f" {float(r.passe.max()):10.1f} {maxi:10.1f} {plafond:>11}")
            if methode == "interpolation":
                continue
            valeurs = [r.passe, *r.futurs.values()]
            if any(not np.isfinite(x).all() for x in valeurs) or maxi > limites[variable] or (variable == "pr" and min(float(x.min()) for x in valeurs) < 0):
                erreurs += 1
                print("   [ERREUR] valeurs vides, négatives ou impossibles")
        print()
    t0 = time.monotonic()
    relus = [executer(a.modele, v, m).cache for v in c["variables"] for m in ("EQM", "QDM")]
    print(f"Relecture depuis le cache : {sum(relus)} sur {len(relus)} en {time.monotonic() - t0:.1f} s")
    print(f"Mémoire maximale du programme : {_memoire_max():.1f} Go")
    erreurs += not all(relus)
    print("Plafonnées : part des jours de pluie dont la valeur a été limitée.")
    print("CORRECTION TERMINÉE" if not erreurs else f"{erreurs} problème(s)")
    return int(erreurs > 0)


if __name__ == "__main__":
    raise SystemExit(main())

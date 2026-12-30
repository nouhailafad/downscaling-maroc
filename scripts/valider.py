"""Tableaux des scores : quelle méthode est bonne, laquelle est refusée, et pourquoi.

python scripts/valider.py                               modèle du socle
python scripts/valider.py --modeles EC-Earth3 GFDL-ESM4
Écrit docs/rendu/tableaux/scores_{modèle}.md ou scores_{n}_modeles.md
"""
from __future__ import annotations

import argparse
import os
import sys
import time

import _commun  # noqa: F401
import pandas as pd

from src.config import RACINE, charger_config
from src.science.choix import choisir_par_regle
from src.science.validation import EXTREMES, REFERENCE, decoupages, tableau_scores, valider

UNITES = {"tasmax": "°C", "pr": "points"}


def _fr(x: float, n: int = 2) -> str:
    return f"{round(x, n) + 0.0:.{n}f}".replace(".", ",").replace("-", "−")


def tableau_markdown(tableaux: dict[str, pd.DataFrame], choix: dict, modeles: list[str]) -> str:
    lignes = [f"# Scores de validation : {', '.join(modeles)}", "",
              "Mesurés sur des années jamais vues par la correction, en moyenne sur quatre découpages. Produit par `scripts/valider.py`.", ""]
    for variable, t in tableaux.items():
        lignes += [f"## `{variable}`", "", f"| Méthode | Biais | Distribution | Extrêmes ({', '.join(EXTREMES[variable])}) | **Global** | "
                   f"Signal déformé ({UNITES[variable]}) | Barrières |", "|---|:-:|:-:|:-:|:-:|:-:|---|"]
        lignes += [f"| {r['methode']} | {_fr(r['biais'])} | {_fr(r['distribution'])} | {_fr(r['extremes'])} | **{_fr(r['global'])}** | "
                   f"{_fr(r['ecart_signal'])} | {r['barrieres']} |" for r in t.to_dict("records")]
        lignes += ["", f"Règle par défaut : **{choix[variable].methode}**. {choix[variable].raison}", ""]
    lignes += ["Compétence : 1 = parfait, 0 = pas mieux que l'interpolation, négatif = pire. Signal déformé : pire cas de tous les futurs."]
    return "\n".join(lignes) + "\n"


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    c = charger_config()
    p = argparse.ArgumentParser()
    p.add_argument("--modeles", nargs="+", default=[c["modele_socle"]], choices=c["modeles_candidats"])
    modeles = p.parse_args().modeles
    debut = time.monotonic()
    print(f"Modèles : {', '.join(modeles)}")
    for d in decoupages():
        print(f"  découpage {d.nom:16} : {len(d.apprentissage)} années pour apprendre, {len(d.test)} pour tester")
    tableaux, choix = {}, {}
    for variable in c["variables"]:
        t = tableaux[variable] = tableau_scores(variable, modeles)
        choix[variable] = choisir_par_regle(t, variable)
        print(f"\n== {variable}")
        print(f"{'méthode':14} {'biais':>6} {'distrib.':>8} {'extrêmes':>8} {'GLOBAL':>7} {'signal':>7} {'max':>6}  barrières")
        for r in t.to_dict("records"):
            print(f"{r['methode']:14} {r['biais']:6.2f} {r['distribution']:8.2f} {r['extremes']:8.2f} {r['global']:7.2f} "
                  f"{r['ecart_signal']:7.2f} {r['maximum']:6.0f}  {r['barrieres']}")
        for alerte in t.attrs["alertes"]:
            print(f"[ALERTE] {alerte}")
        print(f"Règle par défaut : {choix[variable].methode}. {choix[variable].raison}")
        if len(modeles) == 1:
            autres = [m for m in t.methode if m != REFERENCE]
            print("Erreurs brutes, moyenne des quatre découpages :")
            for m in [REFERENCE, *autres]:
                d = pd.DataFrame(valider(modeles[0], variable, m)["decoupages"].values()).mean()
                noms = ["biais", "distribution", *EXTREMES[variable], *(["ecart_jours_humides"] if variable == "pr" else [])]
                print(f"  {m:14} " + "  ".join(f"{n} {d[n]:.2f}" for n in noms))
    if os.environ.get("MODE_DONNEES", "reelles") == "reelles":
        nom = modeles[0] if len(modeles) == 1 else f"{len(modeles)}_modeles"
        sortie = RACINE / "docs" / "rendu" / "tableaux" / f"scores_{nom}.md"
        sortie.parent.mkdir(parents=True, exist_ok=True)
        sortie.write_text(tableau_markdown(tableaux, choix, modeles), encoding="utf-8", newline="\n")
        print(f"\nTableau du rapport : {sortie.relative_to(RACINE).as_posix()}")
    print(f"VALIDATION TERMINÉE en {time.monotonic() - debut:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

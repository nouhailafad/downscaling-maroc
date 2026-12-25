"""Note les modèles mondiaux sur 1981-2014, face à ERA5.

Lancer : python scripts/noter_modeles.py
Écrit : donnees/prepare/notation.csv (lu par le Collecteur) et docs/rendu/tableaux/notation.md (pour le rapport)
"""
from __future__ import annotations

import os
import sys

import _commun  # noqa: F401
import pandas as pd

from src.config import RACINE, charger_config
from src.donnees.masques import points_utiles
from src.donnees.notation import noter_modeles, resumer, tendance
from src.donnees.preparation import ERA5


def _fr(x: float, chiffres: int = 2, signe: bool = False) -> str:
    if pd.isna(x):
        return "-"
    x = round(x, chiffres) + 0.0                                # jamais « −0,0 »
    return f"{x:{'+' if signe else ''}.{chiffres}f}".replace(".", ",").replace("-", "−")


def tableau_markdown(t: pd.DataFrame, pente: float) -> str:
    lignes = ["# Notation des modèles mondiaux sur 1981-2014", "",
              "Comparaison avec ERA5 sur les points de terre des six zones, avant toute correction. Produit par `scripts/noter_modeles.py`.", "",
              "| Modèle | Statut | Score | Rang `tasmax` | Rang `pr` | Cycle `tasmax` (°C) | Carte `tasmax` | Tendance (°C/décennie) | Cycle `pr` (mm/jour) | Carte `pr` | Biais `tasmax` (°C) | Biais `pr` (%) |",
              "|---|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|"]
    for r in t.itertuples():
        lignes.append(f"| {r.modele} | {r.statut} | {_fr(r.score_global)} | {r.rang_tasmax} | {r.rang_pr} | {_fr(r.erreur_cycle_tasmax)} | "
                      f"{_fr(r.correlation_tasmax)} | {_fr(r.tendance_tasmax)} | {_fr(r.erreur_cycle_pr)} | {_fr(r.correlation_pr)} | "
                      f"{_fr(r.biais_tasmax, 1, True)} | {_fr(r.biais_pr_pct, 0, True)} |")
    lignes += ["", f"Tendance d'ERA5 : {_fr(pente)} °C par décennie. Cycle : écart absolu moyen sur 12 mois. Carte : corrélation spatiale de la moyenne annuelle.",
               "", "Le score est relatif : 1 veut dire « le meilleur de ce groupe », pas « parfait ». Un bon score sur le passé ne garantit pas un bon futur."]
    return "\n".join(lignes) + "\n"


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    t = noter_modeles()
    pente = tendance(resumer(ERA5, "tasmax")[1], points_utiles())
    print("Lu par le Collecteur :")
    print(f"{'modele':14} {'statut':8} {'score':>6} {'rang tasmax':>11} {'rang pr':>8} {'sensibilité':>12}")
    for r in t.itertuples():
        print(f"{r.modele:14} {r.statut:8} {r.score_global:6.2f} {r.rang_tasmax!s:>11} {r.rang_pr!s:>8} {r.sensibilite:12.1f}")
    print("\nMesures brutes :")
    print(f"{'modele':14} {'cycle °C':>9} {'carte T':>8} {'tendance':>9} {'cycle mm/j':>11} {'carte P':>8} {'biais °C':>9} {'biais pluie':>12}")
    for r in t.itertuples():
        print(f"{r.modele:14} {r.erreur_cycle_tasmax:9.2f} {r.correlation_tasmax:8.2f} {r.tendance_tasmax:9.2f} {r.erreur_cycle_pr:11.2f} "
              f"{r.correlation_pr:8.2f} {round(r.biais_tasmax, 1) + 0.0:+9.1f} {r.biais_pr_pct:+11.0f}%")
    print(f"{'ERA5':14} {'':9} {'':8} {pente:9.2f}   (tendances en °C par décennie)")

    bons = t[t.statut.isin(["ok", "suspect"])]
    if os.environ.get("MODE_DONNEES", "reelles") == "reelles":
        sortie = RACINE / "docs" / "rendu" / "tableaux" / "notation.md"
        sortie.parent.mkdir(parents=True, exist_ok=True)
        sortie.write_text(tableau_markdown(t, pente), encoding="utf-8", newline="\n")
        print(f"\nTableau du rapport : {sortie.relative_to(RACINE).as_posix()}")
    print(f"Modèles utilisables : {len(bons)} sur {len(t)} ; il en faut {charger_config()['nombre_modeles_retenus']} "
          f"et {charger_config()['nombre_remplacants']} remplaçants")
    print(f"Sensibilité sous 2,7 : {', '.join(bons[bons.sensibilite < 2.7].modele)} | au-dessus de 4 : {', '.join(bons[bons.sensibilite > 4].modele)}")
    print("NOTATION TERMINÉE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

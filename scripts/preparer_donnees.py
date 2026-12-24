"""Contrôle toutes les données, puis écrit les versions préparées dans donnees/prepare/.

Relancer ne refait que ce qui a changé.
Lancer : python scripts/preparer_donnees.py
"""
from __future__ import annotations

import os
import sys
import time

import _commun  # noqa: F401

from src.config import charger_config, dossier_donnees
from src.donnees.manifeste import chemin_manifeste, construire_manifeste, statut_modele
from src.donnees.preparation import ERA5, ouvrir_prepare


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    debut = time.time()
    print(f"Mode de données : {os.environ.get('MODE_DONNEES', 'reelles')}")
    m = construire_manifeste(lambda texte: print(f"  {texte} ({time.time() - debut:.0f} s)", flush=True))
    print(f"\n{len(m)} fichiers attendus : " + ", ".join(f"{n} {s}" for s, n in m.statut.value_counts().items()))

    print(f"\n{'Source':14} {'Variable':8} {'ok':>3} {'suspect':>7} {'casse':>5} {'absent':>6} {'min':>7} {'max':>7} {'max zones':>9} {'moyenne':>8}")
    for (source, variable), g in m.groupby(["source", "variable"], sort=False):
        n = g.statut.value_counts()
        print(f"{source:14} {variable:8} {n.get('ok', 0):3} {n.get('suspect', 0):7} {n.get('casse', 0):5} {n.get('absent', 0):6} "
              f"{g['min'].min() + 0.0:7.1f} {g['max'].max():7.1f} {g.max_utile.max():9.1f} {g.moyenne_utile.mean():8.2f}")

    problemes = m[~m.statut.isin(["ok"])]
    if len(problemes):
        print("\nÀ savoir :")
        for r in problemes.head(40).itertuples():
            print(f"  [{r.statut}] {r.source} {r.variable} {r.experience} {r.debut}-{r.fin} : {r.raisons}")
    print("\nModèles :")
    for modele in charger_config()["modeles_candidats"]:
        print(f"  {modele:14} {statut_modele(m, modele)[0]}")

    era5 = m[m.source == ERA5]
    if not era5.exploitable.all():
        print("\n[ERREUR] ERA5 est incomplet ou cassé : rien ne peut être corrigé sans lui.")
        return 1
    t0 = time.time()
    taille = ouvrir_prepare(ERA5, "tasmax").sizes
    print(f"\nERA5 tasmax préparé : {dict(taille)}, ouvert en {time.time() - t0:.1f} s")
    volume = sum(f.stat().st_size for f in (dossier_donnees() / "prepare").glob("*.nc")) / 1e6
    print(f"Données préparées : {volume:.0f} Mo dans {chemin_manifeste().parent}")
    print(f"PRÉPARATION TERMINÉE : {m.attrs['refaits']} fichier(s) contrôlé(s) cette fois, {time.time() - debut:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

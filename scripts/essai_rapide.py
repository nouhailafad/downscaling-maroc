"""Premier essai complet de la partie scientifique, sur le modèle du socle.

Avec les fausses données : mets MODE_DONNEES=synthetiques avant de lancer.
Lancer : python scripts/essai_rapide.py
"""
from __future__ import annotations

import os

import _commun  # noqa: F401

from src.config import RACINE, charger_config
from src.donnees.chargement import charger_era5, charger_gcm
from src.donnees.grilles import interpoler
from src.rapport.figures import tracer_series
from src.science.methodes import corriger
from src.science.metriques import biais_saisonnier, changement, competence, ecart_signal, erreur_distribution


def main() -> None:
    c = charger_config()
    modele, (a0, a1), (t0, t1) = c["modele_socle"], c["validation"]["apprentissage"], c["validation"]["test"]
    debut, fin = c["periodes"]["passe"]
    f0, f1 = c["periodes"]["futurs"]["2081-2100"]
    mode = os.environ.get("MODE_DONNEES", "reelles")
    print(f"Données : {mode} | modèle : {modele} | tasmax | SSP5-8.5, {f0}-{f1}")

    ref = charger_era5("tasmax")
    passe = interpoler(charger_gcm(modele, "tasmax", "historical", debut, fin), ref)
    futur = interpoler(charger_gcm(modele, "tasmax", "ssp585", f0, f1), ref)

    def annees(da, x, y):
        return da.sel(time=slice(f"{x}-01-01", f"{y}-12-31"))

    # 1. Validation : on apprend sur 1981-2000, on teste sur 2001-2014
    ref_a, ref_t = annees(ref, a0, a1), annees(ref, t0, t1)
    mod_a, mod_t = annees(passe, a0, a1), annees(passe, t0, t1)
    base_b, base_d = biais_saisonnier(mod_t, ref_t), erreur_distribution(mod_t, ref_t)
    print(f"\n{'méthode':14s} {'biais °C':>9s} {'distrib °C':>11s} {'compétence':>11s} {'écart signal':>13s}")
    print(f"{'interpolation':14s} {base_b:9.2f} {base_d:11.2f} {0:11.2f} {0:13.2f}")
    for methode in ("EQM", "QDM"):
        _, test = corriger(methode, ref_a, mod_a, mod_t, "tasmax")
        b, d = biais_saisonnier(test, ref_t), erreur_distribution(test, ref_t)
        note = (competence(b, base_b) + competence(d, base_d)) / 2
        # 2. Application finale : on réapprend sur tout le passé, puis on corrige le futur
        p, f = corriger(methode, ref, passe, futur, "tasmax")
        print(f"{methode:14s} {b:9.2f} {d:11.2f} {note:11.2f} {ecart_signal(passe, futur, p, f, 'tasmax'):13.2f}")
    print(f"\nRéchauffement avec QDM : {changement(f, p, 'tasmax'):+.2f} °C ; modèle brut : {changement(futur, passe, 'tasmax'):+.2f} °C")

    serie = f.mean(["lat", "lon"]).groupby("time.year").mean().to_series().to_frame(modele)
    sortie = tracer_series({"ssp585": serie}, float(p.mean()), f"tasmax corrigée (QDM), {modele}" + (" - DONNÉES FICTIVES" if mode != "reelles" else ""),
                           "°C", RACINE / "executions" / "essai_rapide.png")
    print("Figure :", sortie.relative_to(RACINE))


if __name__ == "__main__":
    main()

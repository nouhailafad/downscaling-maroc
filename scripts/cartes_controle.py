"""Dessine cinq images de contrôle à partir des vraies données, et vérifie quelques valeurs repères.

Lancer : python scripts/cartes_controle.py
Images : docs/rendu/figures/
"""
from __future__ import annotations

import os
import sys

import _commun  # noqa: F401

from src.config import RACINE, charger_config
from src.donnees.climatologie import climatologies, moyenne_annuelle, sur_grille_fine
from src.donnees.manifeste import lire_manifeste
from src.donnees.masques import masque_terre, masque_zone, moyenne_masque, points_utiles
from src.donnees.preparation import ERA5
from src.rapport.cartes import carte, carte_zones, cycles_annuels


def taille_case(da) -> str:
    """Taille d'une case du modèle, en km, vers 30° N."""
    pas_lat, pas_lon = float(da.lat.diff("lat").mean()), float(da.lon.diff("lon").mean())
    return f"{round(pas_lat * 111, -1):.0f} × {round(pas_lon * 111 * 0.866, -1):.0f} km"


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    c = charger_config()
    fictif = os.environ.get("MODE_DONNEES", "reelles") != "reelles"
    dossier = RACINE / ("executions/cartes_fictives" if fictif else "docs/rendu/figures")
    marque = "DONNÉES FICTIVES. " if fictif else ""
    utiles = points_utiles()
    print(f"Points de terre : {int(masque_terre().sum())} | points dans les zones : {int(utiles.sum())}")

    clim = {v: climatologies(v) for v in c["variables"]}
    t, p = clim["tasmax"][ERA5], clim["pr"][ERA5]
    pluie = moyenne_annuelle(p)

    print(f"\n{'Zone':22} {'points':>6} {'janvier °C':>10} {'juillet °C':>10} {'pluie mm/an':>11}")
    valeurs = {}
    for nom, z in c["zones"].items():
        m = masque_zone(nom)
        if not bool(m.any()):
            print(f"{z['nom']:22} aucun point")
            continue
        valeurs[nom] = tuple(float(moyenne_masque(x, m)) for x in (t.sel(month=1), t.sel(month=7), pluie))
        print(f"{z['nom']:22} {int(m.sum()):6} {valeurs[nom][0]:10.1f} {valeurs[nom][1]:10.1f} {valeurs[nom][2]:11.0f}")

    images = [
        carte_zones(utiles, dossier / "1_zones.png"),
        carte({"Janvier": t.sel(month=1), "Juillet": t.sel(month=7)}, "tasmax", marque + "Température maximale moyenne, ERA5, 1981-2014",
              dossier / "2_tasmax_era5.png"),
        carte({"Total annuel": pluie}, "pr", marque + "Pluie moyenne, ERA5, 1981-2014", dossier / "3_pluie_era5.png"),
        carte({"ERA5, environ 25 km": t.sel(month=7), **{f"{s}{fin}, {taille_case(clim['tasmax'][s])}": clim["tasmax"][s].sel(month=7)
                                                              for s, fin in (("IPSL-CM6A-LR", ""), ("MIROC6", " refusé"))}}, "tasmax", marque + "Juillet : ERA5 et deux modèles mondiaux avant correction",
              dossier / "4_modeles_bruts.png", villes=False, note="Chaque carré est une case du modèle."),
    ]
    m = lire_manifeste()
    refuses = {(r.source, r.variable) for r in m.itertuples() if r.statut == "casse"}
    cycles = {v: {s: moyenne_masque(sur_grille_fine(x, clim[v][ERA5]), utiles) for s, x in clim[v].items()} for v in c["variables"]}
    images.append(cycles_annuels(cycles, refuses, dossier / "5_cycles_annuels.png"))
    print("\nImages :")
    for i in images:
        print(f"  {i.relative_to(RACINE).as_posix()} ({i.stat().st_size // 1024} Ko)")
    if fictif:
        print("CARTES TERMINÉES, données fictives : repères non vérifiés")
        return 0

    def case(champ, lat, lon):
        return float(champ.sel(lat=lat, lon=lon, method="nearest"))

    def point(champ, ville):
        lat, lon = c["villes"][ville]
        return case(champ, lat, lon)

    juillet = t.sel(month=7)
    reperes = [
        ("Côte près d'Agadir (30,25° N, 9,5° O) plus fraîche que Marrakech en juillet", case(juillet, 30.25, -9.5) < point(juillet, "Marrakech") - 3),
        ("Haut Atlas (31,25° N, 7,75° O) plus frais que Marrakech en juillet",
         case(juillet, 31.25, -7.75) < point(juillet, "Marrakech") - 3),
        ("Rif et Nord bien plus arrosé que le Sud saharien", valeurs["rif_nord"][2] > 5 * valeurs["sud_saharien"][2]),
        ("Hiver plus doux dans le Sud que dans l'Oriental", valeurs["sud_saharien"][0] > valeurs["oriental"][0]),
    ]
    print("\nRepères de géographie :")
    for texte, bon in reperes:
        print(f"  [{'OK' if bon else 'FAUX'}] {texte}")
    fautes = sum(not bon for _, bon in reperes)
    print("CARTES TERMINÉES" if not fautes else f"{fautes} repère(s) faux : ne pas continuer")
    return int(fautes > 0)


if __name__ == "__main__":
    raise SystemExit(main())

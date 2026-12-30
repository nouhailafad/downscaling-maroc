"""Les changements futurs : huit indicateurs, six zones, tous les futurs, et les premières cartes.

python scripts/calculer_changements.py                       modèle du socle, méthode choisie par la règle
python scripts/calculer_changements.py --modele EC-Earth3
"""
from __future__ import annotations

import argparse
import os
import sys
import time

import _commun  # noqa: F401
import numpy as np
from sonder import _memoire_max

from src.config import RACINE, charger_config
from src.donnees.masques import masque_zone, points_utiles
from src.rapport.cartes import carte
from src.science.choix import choisir_par_regle
from src.science.execution import points_de_calcul
from src.science.indices import NOMS, UNITES, calculer_indices, carte_changement, changement, cle_futur, indices_era5, moyenne_zone
from src.science.validation import tableau_scores


def _fr(x: float, unite: str) -> str:
    n = 1 if unite in ("°C", "jours", "mm") else 0
    return f"{round(x, n) + 0.0:+.{n}f}".replace(".", ",").replace("-", "−")


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    c = charger_config()
    p = argparse.ArgumentParser()
    p.add_argument("--modele", default=c["modele_socle"], choices=c["modeles_candidats"])
    modele = p.parse_args().modele
    debut = time.monotonic()
    fictif = os.environ.get("MODE_DONNEES", "reelles") != "reelles"
    calcul = points_de_calcul("terre")
    zones = {z: masque_zone(z) for z in c["zones"]}
    zones = {z: m for z, m in zones.items() if bool(m.any())}
    futurs = [(s, q) for s in c["scenarios"] for q in c["periodes"]["futurs"]]
    print(f"Modèle : {modele} | {int(calcul.sum())} points de terre")
    lignes = [f"# Changements futurs, {modele}", "",
              "Différence entre le futur corrigé et le passé corrigé (1981-2014), même modèle, même méthode. Produit par `scripts/calculer_changements.py`.",
              "Un seul modèle : ces nombres montrent la chaîne de calcul, pas l'incertitude.", ""]
    ecarts, indices = [], {}
    for variable in c["variables"]:
        choix = choisir_par_regle(tableau_scores(variable, [modele]), variable)
        i = indices[variable] = calculer_indices(modele, variable, choix.methode)
        era5 = indices_era5(variable)
        codes = c["indicateurs_par_variable"][variable]
        print(f"\n== {variable}, méthode {choix.methode} ({time.monotonic() - debut:.0f} s)")
        print("Passé 1981-2014, moyenne des six zones :")
        for code in codes:
            a, b = (moyenne_zone(x, code, points_utiles(), calcul) for x in (era5, i["passe"]))
            ecarts.append((code, a, b))
            print(f"  {code:6} ERA5 {a:7.1f} | corrigé {b:7.1f} {UNITES[code]}")
        lignes += [f"## `{variable}`, corrigée avec {choix.methode}", "",
                   "| Zone | Indicateur | Passé | " + " | ".join(f"{s} {q}" for s, q in futurs) + " |", "|---|---|:-:|" + ":-:|" * len(futurs)]
        print(f"{'zone':21} {'code':6} {'passé':>7}  " + " ".join(f"{s[3:]} {q}".rjust(15) for s, q in futurs))
        for zone, masque in zones.items():
            for code in codes:
                d = [changement(i["passe"], i[cle_futur(*f)], code, zone, masque, calcul) for f in futurs]
                textes = [f"{_fr(x.valeur, x.unite)} {x.unite}" for x in d]
                print(f"{zone:21} {code:6} {d[0].passe:7.1f}  " + " ".join(t.rjust(15) for t in textes) + ("  zone sèche" if d[0].zone_seche else ""))
                lignes.append(f"| {c['zones'][zone]['nom']} | `{code}` {NOMS[code].lower()} | {d[0].passe:.1f} {UNITES[code]} | ".replace(".", ",", 1) + " | ".join(textes) + " |")
        lignes.append("")

    dossier = RACINE / ("executions/cartes_fictives" if fictif else "docs/rendu/figures")
    marque = "DONNÉES FICTIVES. " if fictif else ""
    t, r = indices["tasmax"], indices["pr"]

    def planche(source, code, style, titre, nom, note=""):
        champs = {f"{s.upper().replace('SSP245', 'SSP2-4.5').replace('SSP585', 'SSP5-8.5')}": carte_changement(source["passe"], source[cle_futur(s, "2081-2100")], code, calcul)
                  for s in c["scenarios"]}
        return carte(champs, style, f"{marque}{titre}, 2081-2100, {modele}", dossier / nom, note=note)

    images = [
        planche(t, "TXmoy", "changement_tasmax", "Changement de la température maximale moyenne", "6_changement_tasmax.png"),
        planche(t, "TX35", "changement_jours_chauds", "Jours au-dessus de 35 °C en plus", "7_changement_jours_chauds.png"),
        planche(r, "PRtot", "changement_pr", "Changement de la pluie annuelle", "8_changement_pluie.png",
                f"Gris : moins de {c['pluie_seche_mm_an']:.0f} mm par an, un pourcentage n'a pas de sens."),
    ]
    print("\nImages :")
    for f in images:
        print(f"  {f.relative_to(RACINE).as_posix()} ({f.stat().st_size // 1024} Ko)")
    if not fictif:
        sortie = RACINE / "docs" / "rendu" / "tableaux" / f"changements_{modele}.md"
        sortie.write_text("\n".join(lignes) + "\n", encoding="utf-8", newline="\n")
        print(f"  {sortie.relative_to(RACINE).as_posix()}")
    vides = sum(int(np.isnan(x[k].values).sum()) for s in indices.values() for x in s.values() for k in x.data_vars)
    print(f"Mémoire maximale : {_memoire_max():.1f} Go")
    print(f"CHANGEMENTS TERMINÉS en {time.monotonic() - debut:.0f} s" if not vides else f"[ERREUR] {vides} valeurs vides")
    return int(vides > 0)


if __name__ == "__main__":
    raise SystemExit(main())

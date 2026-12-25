"""Le Downscaler choisit une méthode par variable, puis on simule un cas sans aucune bonne méthode.

python scripts/tester_downscaler.py                          avec Gemini, sur les cinq modèles
python scripts/tester_downscaler.py --modeles IPSL-CM6A-LR   un seul modèle, rapide
python scripts/tester_downscaler.py --sans-llm               règle par défaut
"""
from __future__ import annotations

import argparse
import datetime
import sys
import time

import _commun  # noqa: F401

from src.agents import collecteur, downscaler
from src.agents.lancement import preparer_services
from src.config import RACINE, charger_config
from src.llm.client import DOSSIER_CACHE, ClientLLM
from src.llm.enregistrement import EnregistrerFournisseur
from src.science.choix import choisir_par_regle
from src.science.validation import REFERENCE, tableau_scores


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    c = charger_config()
    a = argparse.ArgumentParser()
    a.add_argument("--modeles", nargs="+", choices=c["modeles_candidats"])
    a.add_argument("--sans-llm", action="store_true")
    a.add_argument("--neuf", action="store_true", help="n'utilise pas le cache des réponses")
    a.add_argument("--reponses", action="store_true", help="affiche aussi les réponses enregistrées")
    o = a.parse_args()
    modeles = o.modeles or [m.modele for m in collecteur.choisir_par_regle(collecteur.lire_candidats(), c["nombre_modeles_retenus"])[0].retenus]
    services, alertes = preparer_services(f"essai_downscaler_{datetime.datetime.now():%Y%m%d_%H%M%S}", o.sans_llm)
    enregistreur = None
    if services.client is not None:
        enregistreur = EnregistrerFournisseur(services.client.fournisseur, RACINE / "tests" / "enregistrements")
        services.client = ClientLLM(enregistreur, services.budget, None if o.neuf else DOSSIER_CACHE, services.journal)
    print(f"Modèles : {', '.join(modeles)}", flush=True)

    tableaux = {}
    for variable in c["variables"]:
        debut = time.monotonic()
        t = tableaux[variable] = tableau_scores(variable, modeles)
        print(f"\n== {variable} ({time.monotonic() - debut:.0f} s)\n{downscaler.tableau_pour_llm(t)}", flush=True)
        choix, _, nouvelles = downscaler.decider(services, t, variable, len(modeles), [])
        alertes += nouvelles
        if choix is None:
            print("Aucune méthode acceptée.")
            continue
        defaut = choisir_par_regle(t, variable)
        print(f"CHOIX : {choix.methode}. {choix.raison}")
        for m in choix.methodes_ecartees:
            print(f"  écartée, {m.methode} : {m.raison}")
        print(f"  réserve : {downscaler.point_faible(t, choix.methode)}")
        print(f"  règle par défaut : {defaut.methode} → {'même choix' if defaut.methode == choix.methode else 'choix différent'}")

    print("\nCAS SIMULÉ : barrières durcies, aucune méthode acceptée pour pr")
    t = tableaux["pr"].copy()
    t.loc[t.methode != REFERENCE, "barrieres"] = [f"compétence {x:.2f} < 0,90".replace(".", ",", 1) for x in t[t.methode != REFERENCE]["global"]]
    essayes: list[str] = []
    for n in range(c["limites"]["essais_methode"] + 1):
        _, reglage, nouvelles = downscaler.decider(services, t, "pr", len(modeles), essayes)
        alertes += nouvelles
        if reglage is None:
            print("  plus d'essai : le Superviseur prend la méthode de repli, avec une alerte")
            break
        essayes.append(reglage)
        print(f"  essai {n + 1} : {reglage}")

    for x in alertes:
        print(f"Alerte : {x}")
    if o.reponses and enregistreur is not None:
        for chemin in enregistreur.ecrits:
            print(f"--- {chemin.name} {' '.join(chemin.read_text(encoding='utf-8').split())}")
    secours = not o.sans_llm and any("modèle de langage" in x.lower() for x in alertes)
    print(f"\nOrigine : {'règle par défaut, au moins une fois' if o.sans_llm or secours else 'modèle de langage, accepté par le code'}"
          f" | requêtes : {services.budget.utilises}")
    print("ÉCHEC : une décision du modèle de langage manque." if secours else "DOWNSCALER VÉRIFIÉ")
    return int(secours)


if __name__ == "__main__":
    raise SystemExit(main())

"""Le Collecteur choisit ses modèles, puis on simule des pannes.

python scripts/tester_collecteur.py              avec Gemini. La réponse est gardée pour les tests
python scripts/tester_collecteur.py --sans-llm   avec la règle par défaut
python scripts/tester_collecteur.py --neuf       sans utiliser le cache

Aucun calcul climatique : ce programme ne fait que choisir.
"""
from __future__ import annotations

import argparse
import datetime
import sys

import _commun  # noqa: F401

from src.agents import collecteur
from src.agents.lancement import preparer_services
from src.config import RACINE, charger_config
from src.llm.client import DOSSIER_CACHE, ClientLLM
from src.llm.enregistrement import EnregistrerFournisseur


def _noms(selection: dict) -> str:
    return ", ".join(m["modele"] for m in selection["retenus"])


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser()
    a.add_argument("--sans-llm", action="store_true")
    a.add_argument("--neuf", action="store_true")
    a.add_argument("--reponses", action="store_true", help="affiche aussi les réponses enregistrées")
    o = a.parse_args()
    services, alertes = preparer_services(f"essai_collecteur_{datetime.datetime.now():%Y%m%d_%H%M%S}", o.sans_llm)
    enregistreur = None
    if services.client is not None:
        enregistreur = EnregistrerFournisseur(services.client.fournisseur, RACINE / "tests" / "enregistrements")
        services.client = ClientLLM(enregistreur, services.budget, None if o.neuf else DOSSIER_CACHE, services.journal)

    t = collecteur.lire_candidats()
    print("Candidats : modèle | institut | statut | score | rang tasmax | rang pr | sensibilité | problème")
    print(collecteur.tableau_pour_llm(t))
    maj = collecteur.collecter({"options": {"rechoisir": True}}, services)
    s, alertes = maj["selection"], [*alertes, *maj["alertes"]]
    for titre, liste in (("RETENUS", s["retenus"]), ("REMPLAÇANTS", s["remplacants"]), ("ÉCARTÉS", s["ecartes"])):
        print(f"\n{titre}")
        for m in liste:
            print(f"  {m['modele']:14} {m['raison']}")
    print(f"\nRéserve : {s['reserve']}")

    nombre = len(s["retenus"])
    defaut, _ = collecteur.choisir_par_regle(t, nombre)
    memes = {m["modele"] for m in s["retenus"]} == {m.modele for m in defaut.retenus}
    print(f"Règle par défaut : {', '.join(m.modele for m in defaut.retenus)}\n  → {'même choix' if memes else 'choix différent'}")
    fautes = collecteur.regles_non_respectees([m["modele"] for m in s["retenus"]], t)

    print("\nPANNES SIMULÉES")
    casses: list[str] = []
    for m in [s["retenus"][0]["modele"], *[x["modele"] for x in s["retenus"][1:3]]][:charger_config()["limites"]["essais_modele"] + 1]:
        casses.append(m)
        s, textes = collecteur.remplacer(s, collecteur.lire_candidats(casses), casses)
        print(f"  {m} casse → {_noms(s)}")
        for texte in textes:
            print(f"      {texte}")

    for x in alertes:
        print(f"\nAlerte : {x}")
    if o.reponses and enregistreur is not None:
        for chemin in enregistreur.ecrits:
            print(f"--- {chemin.name} {' '.join(chemin.read_text(encoding='utf-8').split())}")
    for f in fautes:
        print(f"[ERREUR] {f}")
    sans_reponse = not o.sans_llm and any("règle" in x for x in alertes)
    print(f"\nOrigine du choix : {'règle par défaut' if o.sans_llm or sans_reponse else 'modèle de langage, accepté par le code'}"
          f" | requêtes : {services.budget.utilises}")
    reussi = not fautes and not sans_reponse
    print("COLLECTEUR VÉRIFIÉ" if reussi else "ÉCHEC : le modèle de langage n'a pas donné de sélection acceptée.")
    return int(not reussi)


if __name__ == "__main__":
    raise SystemExit(main())

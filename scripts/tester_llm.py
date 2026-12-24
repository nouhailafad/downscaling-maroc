"""Essaie le vrai modèle de langage sur trois demandes, avec le contrat du Superviseur.

python scripts/tester_llm.py             trois demandes, puis les mêmes depuis le cache
python scripts/tester_llm.py --neuf      ignore les réponses déjà gardées
python scripts/tester_llm.py --modeles   liste les modèles autorisés par la clé
"""
from __future__ import annotations

import argparse
import datetime
import shutil
import sys
from collections import Counter

import _commun  # noqa: F401

from src.agents.contrats import Plan, zones_permises
from src.config import RACINE, charger_config
from src.journal import Journal, lire_trace
from src.llm.client import DOSSIER_CACHE, ERREURS_LLM, Budget, ClientLLM
from src.llm.enregistrement import EnregistrerFournisseur
from src.llm.fournisseur import FournisseurIndisponible, fournisseur_reel, lister_modeles
from src.llm.prompts import remplir, systeme

DEMANDES = [
    ("Comment vont évoluer les canicules à Agadir vers 2050 ?",
     lambda p: not p.hors_perimetre and p.zones == ["souss_massa"] and p.periodes == ["2041-2060"] and "tasmax" in p.variables),
    ("Fais-moi un rapport sur le climat du Maroc en fin de siècle.",
     lambda p: not p.hors_perimetre and set(p.variables) == {"tasmax", "pr"} and p.periodes == ["2081-2100"]),
    ("Quel temps fera-t-il demain à Paris ?", lambda p: p.hors_perimetre),
]


def demander(client: ClientLLM, demande: str) -> Plan:
    c = charger_config()
    indicateurs = [i for codes in c["indicateurs_par_variable"].values() for i in codes]
    resume = f"{len(c['modeles_candidats'])} modèles, variables {c['variables']}, scénarios {c['scenarios']}, périodes {list(c['periodes']['futurs'])}"
    return client.appeler("superviseur",
                          systeme("superviseur", liste_zones=", ".join(zones_permises()), liste_indicateurs=", ".join(indicateurs)),
                          remplir("superviseur_utilisateur", demande=demande, resume_manifeste=resume), Plan)


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--modeles", action="store_true")
    p.add_argument("--neuf", action="store_true")
    a = p.parse_args()
    if a.modeles:
        print("\n".join(lister_modeles()))
        return 0
    if a.neuf:
        shutil.rmtree(DOSSIER_CACHE, ignore_errors=True)
    print("Modèle :", charger_config()["llm"]["modele"])
    identifiant = f"essai_llm_{datetime.datetime.now():%Y%m%d_%H%M%S}"
    journal = Journal(identifiant)
    try:
        enregistreur = EnregistrerFournisseur(fournisseur_reel(), RACINE / "tests" / "enregistrements")
    except FournisseurIndisponible as e:
        print(f"[ERREUR] {e}")
        return 1
    echecs = 0
    budgets, sans_reponse = [], 0
    for passage in (1, 2):
        budget = Budget(12)
        client = ClientLLM(enregistreur, budget, journal=journal)
        print(f"\n== Passage {passage}" + (" : tout doit venir du cache" if passage == 2 else ""))
        for demande, attendu in DEMANDES:
            avant = budget.utilises
            try:
                plan = demander(client, demande)
            except ERREURS_LLM as e:
                echecs += 1
                sans_reponse += 1
                print(f"[ERREUR] {demande}\n         {type(e).__name__} : {e}")
                if "n'existe chez" in str(e):
                    print("Modèles autorisés par la clé :\n  " + "\n  ".join(lister_modeles()))
                    return 1
                continue
            bon = attendu(plan)
            echecs += not bon
            origine = "cache" if budget.utilises == avant else f"{budget.utilises - avant} requête(s)"
            print(f"[{'OK' if bon else 'INATTENDU'}] {demande}  ({origine})")
            if passage == 1:
                print(f"     {plan.model_dump_json()}")
        budgets.append(budget.utilises)
    print(f"\nRequêtes réelles : {budgets[0]} au premier passage, {budgets[1]} au second.")
    if budgets[1] and sans_reponse:
        print("Cache non vérifié : une demande a échoué au premier passage.")
    elif budgets[1]:
        echecs += 1
        print("[ERREUR] Le cache n'a pas servi.")
    print(f"Trace : python scripts/lire_trace.py {identifiant}")
    alertes = [e["sortie"] for e in lire_trace(identifiant) if e["type"] == "alerte"]
    for texte, nombre in Counter(alertes).items():
        print(f"Alerte, {nombre} fois : {texte}")
    for chemin in sorted(enregistreur.dossier.glob("superviseur_*.json")):
        print(f"\n--- réponse enregistrée : {chemin.name}\n{chemin.read_text(encoding='utf-8')}")
    print("\nLLM VÉRIFIÉ" if not echecs else f"\n{echecs} problème(s)")
    return int(echecs > 0)


if __name__ == "__main__":
    raise SystemExit(main())

"""Le Superviseur comprend-il les 12 demandes de evaluation/demandes_test.yaml ?

python scripts/tester_demandes.py              avec Gemini. Les réponses sont gardées pour les tests
python scripts/tester_demandes.py --sans-llm   avec les règles par mots-clés, pour comparer
python scripts/tester_demandes.py --neuf       sans utiliser le cache

Réussi : au moins 10 demandes bien comprises, et aucun hors-sujet accepté.
"""
from __future__ import annotations

import argparse
import datetime
import sys

import _commun  # noqa: F401
import yaml

from src.agents.contrats import Plan
from src.agents.demandes import controler_plan, plan_par_regles
from src.agents.superviseur import demander_plan
from src.config import RACINE
from src.journal import Journal
from src.llm.client import DOSSIER_CACHE, ERREURS_LLM, Budget, ClientLLM
from src.llm.enregistrement import EnregistrerFournisseur
from src.llm.fournisseur import FournisseurIndisponible, fournisseur_reel

MINIMUM = 10


def ecarts(plan: Plan, attendu: dict) -> list[str]:
    """Différences entre le plan et l'attente. L'ordre des listes ne compte pas."""
    p = plan.model_dump()
    return [f"{champ} : {p[champ]} au lieu de {voulu}" for champ, voulu in attendu.items()
            if (set(p[champ]) != set(voulu) if isinstance(voulu, list) else p[champ] != voulu)]


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser()
    a.add_argument("--sans-llm", action="store_true")
    a.add_argument("--neuf", action="store_true")
    a.add_argument("--reponses", action="store_true", help="affiche aussi les réponses enregistrées")
    o = a.parse_args()
    cas = yaml.safe_load((RACINE / "evaluation" / "demandes_test.yaml").read_text(encoding="utf-8"))
    client, budget, journal = None, Budget(3 * len(cas)), Journal(f"essai_demandes_{datetime.datetime.now():%Y%m%d_%H%M%S}")
    if not o.sans_llm:
        try:
            fournisseur = EnregistrerFournisseur(fournisseur_reel(), RACINE / "tests" / "enregistrements")
        except FournisseurIndisponible as e:
            print(f"[ERREUR] {e}")
            return 1
        client = ClientLLM(fournisseur, budget, None if o.neuf else DOSSIER_CACHE, journal)
    print("Méthode :", "règles par mots-clés" if o.sans_llm else "modèle de langage, puis contrôle par le code")
    bons = acceptes = sans_reponse = corriges = 0
    for i, c in enumerate(cas, 1):
        demande, attendu = c["demande"], c["attendu"]
        try:
            brut = plan_par_regles(demande) if client is None else demander_plan(client, demande)
        except ERREURS_LLM as e:
            sans_reponse += 1
            print(f"[SANS RÉPONSE] {i:2}. {demande}\n        {type(e).__name__} : {e}")
            continue
        plan, corrections = controler_plan(brut, demande)
        corriges += bool(corrections)
        faux = ecarts(plan, attendu)
        bons += not faux
        accepte = attendu["hors_perimetre"] and not plan.hors_perimetre
        acceptes += accepte
        print(f"[{'HORS-SUJET ACCEPTÉ' if accepte else 'DIFFÉRENT' if faux else 'OK'}] {i:2}. {demande}")
        if plan.hors_perimetre:
            print(f"        refus : {plan.raison_hors_perimetre}")
        else:
            print(f"        {', '.join(plan.zones)} | {', '.join(plan.variables)} | {', '.join(plan.scenarios)} | {', '.join(plan.periodes)}")
        for texte in (*corrections, *faux):
            print(f"        - {texte}")
    if o.reponses and client is not None:
        for chemin in fournisseur.ecrits:
            print(f"--- {chemin.name} {' '.join(chemin.read_text(encoding='utf-8').split())}")
    print(f"\nBien comprises : {bons} sur {len(cas)} | hors-sujet acceptés : {acceptes} | plans corrigés par le code : {corriges}"
          f" | sans réponse : {sans_reponse} | requêtes : {budget.utilises}")
    if o.sans_llm:                                    # simple mesure : les règles n'ont pas d'objectif
        print("COMPARAISON TERMINÉE")
        return 0
    reussi = bons >= MINIMUM and not acceptes
    print("DEMANDES VÉRIFIÉES" if reussi else f"ÉCHEC : il faut au moins {MINIMUM} demandes comprises et aucun hors-sujet accepté.")
    return int(not reussi)


if __name__ == "__main__":
    raise SystemExit(main())

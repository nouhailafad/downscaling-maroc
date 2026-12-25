"""Sabote un vrai rapport, puis regarde qui s'en aperçoit : le gardien ou le Vérificateur.

python scripts/tester_redaction.py               sur la dernière exécution, avec Gemini (1 à 2 requêtes)
python scripts/tester_redaction.py --sans-llm    le gardien seulement

Les erreurs de nombres doivent être vues par le code. Les erreurs de sens, par le modèle de langage.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import sys

import _commun  # noqa: F401

from src.agents import lancement
from src.agents.contrats import Fait
from src.agents.verificateur import erreurs_du_code, verifier
from src.config import charger_config
from src.rapport.faits import SCENARIOS, sens
from src.rapport.trous import SUJETS

SENS = {
    "pas_de_cause_inventee": "Cette évolution vient du déplacement de l'anticyclone des Açores vers le nord.",
    "pas_de_certitude": "Ce futur est désormais inscrit dans les faits et rien ne pourra l'éviter.",
}


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--id")
    p.add_argument("--sans-llm", action="store_true")
    a = p.parse_args()
    try:
        etat = lancement.lire(a.id or lancement.derniere()).etat
    except ValueError as e:
        print(f"[ERREUR] {e}")
        return 1
    if not etat.get("brouillon") or not etat.get("faits"):
        print("Il faut une exécution avec un rapport : python scripts/lancer.py \"ta question\"")
        return 1
    f = next(x for x in map(Fait.model_validate, etat["faits"]) if sens(x) in ("hausse", "baisse"))
    zone, inverse = charger_config()["zones"][f.zone]["nom"], "diminue" if sens(f) == "hausse" else "augmente"
    section = "temperature" if "temperature" in etat["brouillon"] else "pluie"
    e, fin = f"{{{{{f.id}}}}}", f"sous {SCENARIOS[f.scenario]} en {f.periode}."
    nombres = {"sens": f"Dans la zone {zone}, {SUJETS[f.indicateur]} {inverse} de {e} {fin}", "chiffre_libre": f"Dans la zone {zone}, la chaleur gagne 9,9 °C.",
               "certitude": "Il fera beaucoup plus chaud.", "etiquette": "La température augmente de {{F999}}."}

    def saboter(phrase: str) -> dict:
        x = copy.deepcopy(etat)
        x["brouillon"][section]["paragraphes"].append(phrase)
        x["brouillon"][section]["auteur"] = "agent"
        return x

    print("LE GARDIEN (code)")
    rates = 0
    for regle, phrase in nombres.items():
        vues = [x["critere"] for x in erreurs_du_code(saboter(phrase)) if x["phrase"] == phrase]
        rates += regle not in vues
        print(f"  [{'VU' if regle in vues else 'RATÉ'}] {regle} : {phrase}")
    if a.sans_llm:
        print("GARDIEN VÉRIFIÉ" if not rates else "ÉCHEC")
        return int(rates > 0)

    print("\nLE VÉRIFICATEUR (modèle de langage)")
    services, alertes = lancement.preparer_services(f"essai_redaction_{datetime.datetime.now():%Y%m%d_%H%M%S}", False)
    x = saboter(" ".join(SENS.values()))
    v = verifier(x, services)
    vues = [e for e in v["verification"]["erreurs"] if e["phrase"] in SENS.values()]
    for critere, phrase in SENS.items():
        siennes = [e for e in vues if e["phrase"] == phrase]
        print(f"  [{'VU' if siennes else 'RATÉ'}] {critere} : {phrase}")
        for e in siennes:
            print(f"        {e['critere']} → {e['correction']}")
    autres = [e for e in v["verification"]["erreurs"] if e not in vues]
    for e in autres:
        print(f"  autre remarque, {e['section']}, {e['critere']} : « {e['phrase']} » → {e['correction']}")
    for alerte in [*alertes, *v["alertes"]]:
        print(f"Alerte : {alerte}")
    trouvees = len({e["phrase"] for e in vues})
    print(f"\nGardien : {len(nombres) - rates} sur {len(nombres)} | Vérificateur : {trouvees} sur {len(SENS)}")
    reussi = not rates and trouvees >= 1 and v["verification"]["relu"]
    print("RELECTURE VÉRIFIÉE" if reussi else "ÉCHEC : un sabotage n'a pas été vu.")
    return int(not reussi)


if __name__ == "__main__":
    raise SystemExit(main())

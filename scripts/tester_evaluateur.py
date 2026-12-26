"""D'où vient l'incertitude, sur tout le périmètre, puis le bilan de l'agent Évaluateur (1 à 2 requêtes).

python scripts/tester_evaluateur.py               avec Gemini
python scripts/tester_evaluateur.py --sans-llm    les calculs et les règles par défaut
python scripts/tester_evaluateur.py --reponses    montre aussi les réponses brutes, à garder pour les tests
"""
from __future__ import annotations

import argparse
import copy
import datetime
import sys
from collections import Counter

import _commun  # noqa: F401

from src.agents import collecteur, evaluateur
from src.agents.contrats import ETAPES, BilanIncertitude, Fait, Plan
from src.agents.lancement import preparer_services
from src.config import RACINE, charger_config
from src.llm.client import DOSSIER_CACHE, ClientLLM
from src.llm.enregistrement import EnregistrerFournisseur
from src.rapport.assemblage import ENTETES_SOURCES, _sources
from src.rapport.faits import noeud_faits
from src.science.incertitude import SOURCES, en_pourcents

DEMANDE = "Comment vont évoluer la chaleur et la pluie dans les six zones du Maroc ?"


def saboter(bilan: dict, faits: list[Fait]) -> dict[str, dict]:
    """Quatre bilans faux. Le code doit tous les refuser."""
    fragile = next(f.id for f in faits if f.etiquette != "solide")
    cas = {nom: copy.deepcopy(bilan) for nom in ("source fausse", "fait incertain parmi les solides", "chiffre inventé", "probabilité")}
    s = cas["source fausse"]["sources"][0]
    s["source_dominante"] = next(x for x in SOURCES if x != s["source_dominante"])
    cas["fait incertain parmi les solides"]["messages_solides"][0]["faits"] = [fragile]
    cas["chiffre inventé"]["messages_solides"][0]["message"] += " Le changement atteint 7 °C."
    cas["probabilité"]["avertissements"] = ["Le scénario le plus fort est peu probable."]
    return cas


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--sans-llm", action="store_true")
    p.add_argument("--reponses", action="store_true")
    a = p.parse_args()
    c = charger_config()
    if (gelee := collecteur.selection_gelee()) is None:
        print("[ERREUR] Pas de sélection enregistrée. Lance : python scripts/calcul_complet.py")
        return 1
    plan = Plan(hors_perimetre=False, raison_hors_perimetre="", zones=list(c["zones"]), variables=c["variables"], scenarios=c["scenarios"], periodes=list(c["periodes"]["futurs"]),
                indicateurs=[i for v in c["indicateurs_par_variable"].values() for i in v], etapes=list(ETAPES), hypotheses=[], justification="Essai sur tout le périmètre.")
    services, alertes = preparer_services(f"essai_evaluateur_{datetime.datetime.now():%Y%m%d_%H%M%S}", a.sans_llm)
    enregistreur = None
    if services.client is not None:
        enregistreur = EnregistrerFournisseur(services.client.fournisseur, RACINE / "tests" / "enregistrements")
        services.client = ClientLLM(enregistreur, services.budget, DOSSIER_CACHE, services.journal)
    etat = {"demande": DEMANDE, "plan": plan.model_dump(), "selection": gelee["selection"], "choix_methodes": {v: {"methode": "QDM", "reglage": None} for v in c["variables"]}, "alertes": []}
    maj = noeud_faits(etat, services)
    etat |= maj
    alertes += maj["alertes"]
    if not etat.get("incertitude"):
        print("[ERREUR] Sources non mesurées. " + " ".join(maj["alertes"]))
        return 1
    faits = [Fait.model_validate(f) for f in etat["faits"]]
    print(f"{len(faits)} faits, intervalle sur {len(gelee['selection']['retenus'])} modèles × {len(etat['incertitude'][0]['methodes'])} méthodes : {dict(Counter(f.etiquette for f in faits))}")
    print("\nD'OÙ VIENNENT LES DIFFÉRENCES\n  " + " | ".join(ENTETES_SOURCES))
    lignes, note = _sources(etat["incertitude"])
    for x, ligne in zip(etat["incertitude"], lignes, strict=True):
        sans = en_pourcents(x["parts_sans_eqm"]) if x["parts_sans_eqm"] else {}
        print("  " + " | ".join(ligne) + "   sans EQM : " + " / ".join(f"{sans[s]}" for s in sans))
    print(f"  {note}")

    maj = evaluateur.evaluer(etat, services)
    bilan, alertes = maj["bilan"], [*alertes, *maj["alertes"]]
    print(f"\nBILAN, écrit par : {bilan['auteur']}")
    for s in bilan["sources"]:
        print(f"  source, {s['variable']} {s['periode']} : {s['source_dominante']}. {s['explication']}")
    for m in bilan["messages_solides"]:
        print(f"  SOLIDE  {', '.join(m['faits'])} : {m['message']}")
    for m in bilan["messages_fragiles"]:
        print(f"  FRAGILE {', '.join(m['faits'])} : {m['message']} {m['pourquoi']}")
    for x in bilan["avertissements"]:
        print(f"  attention : {x}")

    def erreurs(b: dict) -> list[str]:
        return evaluateur.controler_bilan(BilanIncertitude.model_validate(b), faits, etat["incertitude"], plan.zones)

    def refuse(b: dict) -> str:
        try:
            return (erreurs(b) or [""])[0]
        except ValueError as e:                              # refusé dès le contrat
            return str(e).splitlines()[2].strip()
    print("\nQUATRE BILANS FAUX")
    rates = 0
    for nom, faux in saboter(bilan, faits).items():
        raison = refuse(faux)
        rates += not raison
        print(f"  [{'REFUSÉ' if raison else 'RATÉ'}] {nom} : {raison[:170]}")
    for x in alertes:
        print(f"Alerte : {x}")
    if a.reponses and enregistreur is not None:
        for chemin in enregistreur.ecrits:
            print(f"--- {chemin.name} {' '.join(chemin.read_text(encoding='utf-8').split())}")
    bon = not rates and not erreurs(bilan) and (a.sans_llm or bilan["auteur"] != "code")
    print(f"\nRequêtes : {services.budget.utilises}\n{'ÉVALUATEUR VÉRIFIÉ' if bon else 'ÉCHEC : regarde les alertes et la trace.'}")
    return int(not bon)


if __name__ == "__main__":
    raise SystemExit(main())

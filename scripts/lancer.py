"""Lance les agents sur une demande, ou reprend une exécution.

python scripts/lancer.py "Comment vont évoluer les canicules à Agadir vers 2050 ?"
python scripts/lancer.py "..." --sans-llm                    règles par défaut seulement
python scripts/lancer.py "..." --hors-ligne                  réponses déjà gardées seulement
python scripts/lancer.py "..." --modeles IPSL-CM6A-LR        modèles imposés
python scripts/lancer.py --reprendre ID                      après un arrêt du programme
python scripts/lancer.py --reprendre ID --decision approuver     répond à la pause (ou corriger, refuser)

ID peut être « derniere ».
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter

import _commun  # noqa: F401

from src.agents import lancement
from src.agents.graphe import REPONSES
from src.config import charger_config


def _resume(nom: str, maj: dict) -> str:
    """Une ligne par nœud : ce qu'il a décidé."""
    if maj.get("erreur"):
        return f"ÉCHEC, {maj['erreur']['type']} : {maj['erreur']['message']}"
    if p := maj.get("plan"):
        if p["hors_perimetre"]:
            return "demande hors périmètre"
        return f"plan : zones {', '.join(p['zones'])} | {', '.join(p['variables'])} | {', '.join(p['scenarios'])} | {', '.join(p['periodes'])}"
    if nom == "collecteur" and (s := maj.get("selection")):
        return "retenus : " + ", ".join(f"{m['modele']} ({m['score_cite']:.2f})" for m in s["retenus"])
    if nom == "downscaler" and maj.get("modeles_casses"):
        return f"modèle cassé : {', '.join(maj['modeles_casses'])}"
    if nom == "downscaler" and (c := maj.get("choix_methodes")):
        return " | ".join(f"{v} : {x['methode']} (score {x['scores_cites']['global']:.2f}). {x['raison']}" for v, x in c.items())
    if nom == "downscaler" and any((maj.get("reglages_essayes") or {}).values()):
        return "aucune méthode acceptée, réglage à essayer : " + ", ".join(f"{v} {r[-1]}" for v, r in maj["reglages_essayes"].items())
    if nom == "faits" and maj.get("modeles_casses"):
        return f"modèle cassé : {', '.join(maj['modeles_casses'])}"
    if nom == "faits" and maj.get("faits"):
        compte = Counter(f["etiquette"] for f in maj["faits"])
        return f"{len(maj['faits'])} faits : " + ", ".join(f"{n} {e.replace('_', ' ')}" for e, n in compte.items())
    if nom == "evaluateur" and (b := maj.get("bilan")):
        sources = ", ".join(f"{x['variable']} {x['periode']} : {x['source_dominante']}" for x in b["sources"]) or "sources non mesurées"
        return f"source principale, {sources} | {len(b['messages_solides'])} solide(s), {len(b['messages_fragiles'])} fragile(s) ({b['auteur']})"
    if nom == "redacteur" and maj.get("brouillon"):
        return "sections : " + ", ".join(f"{s} ({x.get('auteur', '')})" for s, x in maj["brouillon"].items())
    if nom == "verificateur" and (v := maj.get("verification")):
        relu = f"relu par un second agent, critères {v['note']}" if v["relu"] else "contrôlé par le code seulement"
        return f"{len(v['erreurs'])} erreur(s), {relu}"
    if nom == "mise_en_page" and maj.get("pdf"):
        return f"{maj['pdf']['brouillon']}, {len(maj['pdf']['cartes'])} carte(s)"
    if nom == "superviseur" and maj.get("essais"):
        return f"nouvel essai {maj['essais']}"
    return maj.get("message", "") or "terminé"


def _suiveur():
    debut = time.monotonic()

    def suivre(nom: str, maj: dict) -> None:
        texte = _resume(nom, maj)
        if nom != "superviseur" or texte != "terminé":              # le routage ordinaire est dans la trace
            print(f"[{time.monotonic() - debut:6.1f} s] {nom:12} {texte}", flush=True)
    return suivre


def afficher(s: lancement.Situation) -> None:
    e, identifiant = s.etat, s.etat["id_execution"]
    limite = charger_config()["limites"]["appels_llm"]
    print(f"\nStatut : {e['statut']}" + (f". {e['message']}" if e.get("message") else ""))
    print(f"Appels au modèle de langage : {e.get('appels_llm', 0)} sur {limite}")
    for h in (e.get("plan") or {}).get("hypotheses", []):
        print(f"Hypothèse : {h}")
    for a in e.get("alertes", []):
        print(f"Alerte : {a}")
    print(f"Trace : python scripts/lire_trace.py {identifiant}")
    if s.attend_humain:
        print(f"Brouillon à lire : executions/{identifiant}/{e['chemins']['brouillon']}")
        print(f"\nEN PAUSE. Réponses possibles : {', '.join(s.reponses)}")
        print(f"python scripts/lancer.py --reprendre {identifiant} --decision approuver --par \"Ton nom\"")
    elif s.finie:
        if pdf := e.get("chemins", {}).get("rapport"):
            print(f"PDF validé : executions/{identifiant}/{pdf}")
        print("\nEXÉCUTION TERMINÉE")
    else:
        print(f"\nINTERROMPUE. python scripts/lancer.py --reprendre {identifiant}")


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Lance ou reprend les agents.")
    p.add_argument("demande", nargs="?")
    p.add_argument("--sans-llm", action="store_true")
    p.add_argument("--hors-ligne", action="store_true", help="réponses déjà gardées seulement, aucun appel réseau")
    p.add_argument("--modeles", nargs="+", metavar="MODELE")
    p.add_argument("--rechoisir", action="store_true", help="l'agent choisit de nouveau les modèles, au lieu du choix final enregistré")
    p.add_argument("--reprendre", metavar="ID")
    p.add_argument("--decision", choices=REPONSES)
    p.add_argument("--commentaire", default="", help="ce qu'il faut corriger")
    p.add_argument("--par", default="", help="nom de la personne qui valide, écrit dans le PDF")
    p.add_argument("--neuf", action="store_true", help="n'utilise pas les réponses déjà gardées")
    a = p.parse_args()
    if (a.demande is None) == (a.reprendre is None):
        p.error("donne une demande entre guillemets, ou --reprendre ID.")
    if a.decision and not a.reprendre:
        p.error("--decision va avec --reprendre ID.")
    if a.reprendre and (a.sans_llm or a.hors_ligne or a.modeles or a.neuf or a.rechoisir):
        p.error("--sans-llm et --modeles sont fixés au départ. Une reprise garde les mêmes options.")
    try:
        if a.reprendre:
            identifiant = lancement.derniere() if a.reprendre == "derniere" else a.reprendre
            print(f"Reprise de l'exécution {identifiant}\n")
            s = lancement.reprendre(identifiant, a.decision, a.commentaire, a.par, suivre=_suiveur())
        else:
            identifiant = lancement.nouvel_identifiant()
            print(f"Exécution {identifiant}\nDemande : {a.demande}\n")
            s = lancement.demarrer(a.demande, id_execution=identifiant, sans_llm=a.sans_llm, modeles=a.modeles, neuf=a.neuf, rechoisir=a.rechoisir, hors_ligne=a.hors_ligne, suivre=_suiveur())
    except ValueError as e:
        print(f"[ERREUR] {e}")
        return 1
    except KeyboardInterrupt:
        print(f"\nArrêté. Pour continuer : python scripts/lancer.py --reprendre {identifiant}")
        return 130
    afficher(s)
    return int(s.etat["statut"] == "arrete")


if __name__ == "__main__":
    raise SystemExit(main())

"""Affiche la trace d'une exécution sous forme de tableau.

python scripts/lire_trace.py                    dernière exécution
python scripts/lire_trace.py ID --type alerte   seulement les alertes
python scripts/lire_trace.py ID --complet       textes entiers
python scripts/lire_trace.py --essai            fabrique une petite trace d'exemple et l'affiche
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import warnings
from collections import Counter

import _commun  # noqa: F401

from src.config import RACINE
from src.journal import TYPES, Journal, lire_trace


def _texte(valeur) -> str:
    return valeur if isinstance(valeur, str) else json.dumps(valeur, ensure_ascii=False)


def _couper(texte: str, largeur: int) -> str:
    texte = " ".join(texte.split())
    return texte if len(texte) <= largeur else texte[:largeur - 1] + "…"


def derniere_execution() -> str | None:
    traces = sorted((RACINE / "executions").glob("*/trace.jsonl"), key=lambda p: p.stat().st_mtime)
    return traces[-1].parent.name if traces else None


def ecrire_essai() -> str:
    """Trace fabriquée, pour voir le format sans lancer les agents."""
    j = Journal("essai_journal")
    j.chemin.unlink(missing_ok=True)
    j.ecrire("superviseur", "llm", "Comment vont évoluer les canicules à Agadir vers 2050 ?",
             {"zones": ["souss_massa"], "periodes": ["2041-2060"]}, duree_s=1.84, tokens=912, cache=False)
    j.ecrire("collecteur", "outil", "noter_modeles()", "8 modèles notés", duree_s=0.4)
    j.ecrire("downscaler", "decision", "tasmax", "QDM retenue : écart de signal plus faible")
    j.ecrire("verificateur", "boucle", "essai 1 sur 2", "Une phrase présente le futur comme certain")
    j.ecrire("fournisseur", "alerte", "AIza" + "x" * 35 + " (fausse clé)", "Modèle surchargé, attente de 5 secondes")
    return j.id_execution


def afficher(id_execution: str, type_: str | None, complet: bool, agent: str | None = None) -> None:
    with warnings.catch_warnings(record=True) as avertissements:
        warnings.simplefilter("always")
        evenements = lire_trace(id_execution)
    for a in avertissements:
        print(f"[ATTENTION] {a.message}")
    choisis = [e for e in evenements if type_ in (None, e["type"]) and agent in (None, e["agent"])]
    print(f"Exécution {id_execution} : {len(evenements)} événement(s)\n")
    largeur = max(shutil.get_terminal_size((130, 30)).columns, 100)
    reste = (largeur - 58) // 2
    if not complet:
        print(f"{'Heure':8}  {'Agent':12}  {'Type':8}  {'Durée':>7}  {'Tokens':>6}  {'Cache':5}  {'Entrée':{reste}}  Sortie")
        print("-" * largeur)
    for e in choisis:
        duree = "" if e["duree_s"] is None else f"{e['duree_s']:.1f} s"
        tokens = "" if e["tokens"] is None else str(e["tokens"])
        cache = {True: "oui", False: "non", None: ""}[e["cache"]]
        if complet:
            print(f"=== {e['heure']} | {e['agent']} | {e['type']} | {duree} | {tokens}\nENTRÉE : {_texte(e['entree'])}\nSORTIE : {_texte(e['sortie'])}\n")
        else:
            print(f"{e['heure'][11:19]:8}  {_couper(e['agent'], 12):12}  {e['type']:8}  {duree:>7}  {tokens:>6}  {cache:5}  "
                  f"{_couper(_texte(e['entree']), reste):{reste}}  {_couper(_texte(e['sortie']), reste)}")
    compte = Counter(e["type"] for e in evenements)
    vrais = [e for e in evenements if e["type"] == "llm" and not e["cache"]]
    print("\nTotal : " + ", ".join(f"{t} {compte[t]}" for t in TYPES if compte[t])
          + f" | appels réels au LLM : {len(vrais)} | tokens : {sum(e['tokens'] or 0 for e in vrais)}")
    afficher_couts(evenements)


def afficher_couts(evenements: list[dict]) -> None:
    """Qui a coûté du temps, qui a coûté des appels. Le temps d'un nœud contient ses appels au LLM."""
    lignes = []
    for agent in dict.fromkeys(e["agent"] for e in evenements):
        siens = [e for e in evenements if e["agent"] == agent]
        llm = [e for e in siens if e["type"] == "llm"]
        noeuds = [e["duree_s"] or 0 for e in siens if e["entree"] in ("nœud terminé", "échec du nœud")]
        if llm or noeuds:
            reels = [e for e in llm if not e["cache"]]
            temps = sum(noeuds) if noeuds else sum(e["duree_s"] or 0 for e in llm)
            lignes.append(f"{agent:14} {len(noeuds):8} {len(reels):7} {len(llm) - len(reels):6} {sum(e['tokens'] or 0 for e in reels):7} {temps:8.1f} s")
    if lignes:
        print(f"\n{'Coût par agent':14} {'passages':>8} {'appels':>7} {'cache':>6} {'tokens':>7} {'temps':>10}\n" + "\n".join(lignes))


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Affiche la trace d'une exécution.")
    p.add_argument("id", nargs="?")
    p.add_argument("--type", choices=TYPES)
    p.add_argument("--agent", help="un seul agent, par exemple evaluateur")
    p.add_argument("--complet", action="store_true")
    p.add_argument("--essai", action="store_true")
    a = p.parse_args()
    identifiant = ecrire_essai() if a.essai else a.id or derniere_execution()
    if identifiant is None:
        print("Aucune exécution pour le moment. Essaie : python scripts/lire_trace.py --essai")
        return 1
    try:
        afficher(identifiant, a.type, a.complet, a.agent)
    except (FileNotFoundError, ValueError) as e:
        print(e)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

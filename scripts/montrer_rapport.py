"""Affiche le rapport d'une exécution, avant le PDF.

python scripts/montrer_rapport.py                 la dernière exécution
python scripts/montrer_rapport.py --id ID
python scripts/montrer_rapport.py --etiquettes    le texte de l'agent, avant le remplacement par les valeurs
"""
from __future__ import annotations

import argparse
import sys

import _commun  # noqa: F401

from src.agents import lancement
from src.rapport.assemblage import ORDRE, contenu, en_texte
from src.rapport.limites import LIMITES


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--id")
    p.add_argument("--etiquettes", action="store_true")
    a = p.parse_args()
    try:
        etat = lancement.lire(a.id or lancement.derniere()).etat
    except ValueError as e:
        print(f"[ERREUR] {e}")
        return 1
    if not etat.get("brouillon"):
        print("Cette exécution n'a pas de rapport.")
        return 1
    if a.etiquettes:
        for nom in (n for n in ORDRE if n in etat["brouillon"]):
            s = etat["brouillon"][nom]
            print(f"\n== {nom} (auteur : {s['auteur']})\n" + "\n\n".join(s["paragraphes"]))
        return 0
    texte = en_texte(contenu(etat))
    print(texte)
    v = etat.get("verification") or {}
    auteurs = [s["auteur"] for s in etat["brouillon"].values()]
    print(f"Sections écrites par l'agent : {auteurs.count('agent')} sur {len(auteurs)} | erreurs restantes : {len(v.get('erreurs', []))}"
          f" | relecture : {v.get('note') or 'code seulement'}")
    entier = all(x in texte for x in LIMITES) and "{{" not in texte
    print("RAPPORT COMPLET" if entier else "[ERREUR] Le rapport est incomplet.")
    return int(not entier)


if __name__ == "__main__":
    raise SystemExit(main())

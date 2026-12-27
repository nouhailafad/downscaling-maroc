"""Les agents servent-ils à quelque chose ? Cinq expériences, puis les tableaux de EVALUATION.md.

python scripts/experiences.py                trois séries avec Gemini, 15 à 30 minutes
python scripts/experiences.py --series 1     une seule série
python scripts/experiences.py --sans-llm     seulement ce qui ne demande rien à Gemini, 1 à 2 minutes

Si la limite du jour est atteinte, relancer la même commande plus tard : les réponses déjà reçues sont relues.
Résultats : evaluation/resultats/experiences.md (tableaux), experiences.json (détails), experiences_textes.md (tous les textes, à lire).
"""
from __future__ import annotations

import argparse
import shutil
import sys
import time

import _commun  # noqa: F401

from evaluation import experiences as x
from src.config import RACINE, charger_config
from src.llm.compteur import en_clair
from src.llm.fournisseur import FournisseurIndisponible, compteur_du_projet, fournisseur_reel

A_GARDER = ("reponses_*", "mesures.json")                # les réponses de Gemini : rien d'autre n'est réutilisé


def nettoyer() -> None:
    """Les études sont refaites à chaque lancement. Seules les réponses de Gemini sont gardées."""
    x.DOSSIER.mkdir(parents=True, exist_ok=True)
    gardes = {p for motif in A_GARDER for p in x.DOSSIER.glob(motif)}
    for p in x.DOSSIER.iterdir():
        if p not in gardes:
            shutil.rmtree(p) if p.is_dir() else p.unlink()


def dire(texte: str) -> None:
    print(texte, flush=True)


def connexion(series: int):
    """Le vrai fournisseur, après avoir annoncé le coût. None si Gemini n'est pas utilisable maintenant."""
    try:
        fournisseur = fournisseur_reel()
    except FournisseurIndisponible as e:
        dire(f"[ERREUR] {e}")
        return None
    if retour := compteur_du_projet().retour(charger_config()["llm"]["modele"]):
        dire(f"[ERREUR] La limite de requêtes du jour est atteinte. Relance la même commande après le {en_clair(retour)}.")
        return None
    deja = sum(1 for _ in x.DOSSIER.glob("reponses_*/*.json"))
    dire(f"Gemini : environ {x.REQUETES_PAR_SERIE * series} requêtes en tout, {deja} réponse(s) déjà gardée(s).")
    return fournisseur


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Cinq expériences sur trois demandes.")
    p.add_argument("--series", type=int, default=x.SERIES, choices=range(1, 6), help="nombre de séries avec Gemini")
    p.add_argument("--sans-llm", action="store_true", help="seulement ce qui ne demande rien à Gemini")
    a = p.parse_args()
    nettoyer()
    fournisseur = None if a.sans_llm else connexion(a.series)
    if fournisseur is None and not a.sans_llm:
        return 1

    debut, bilan, arret, requetes = time.monotonic(), x.nouveau_bilan(sys.platform), "", 0
    fixes = x.sans_modele_de_langage(bilan, x.DOSSIER, dire)
    for k in range(1, a.series + 1) if fournisseur else ():
        dire(f"Série {k} sur {a.series}")
        try:
            requetes += x.une_serie(bilan, k, fixes, x.DOSSIER, fournisseur, dire)
        except x.Arret as e:
            arret = str(e)
            break
    dire("Relecture de tous les rapports de cet ordinateur")
    bilan.contenu["exactitude"] = x.exactitude_des_rapports([RACINE / "executions", x.DOSSIER])
    chemins = x.ecrire(bilan)

    dire("\n" + x.en_markdown(bilan.contenu))
    dire(f"Durée : {(time.monotonic() - debut) / 60:.0f} min, {requetes} requête(s) à Gemini.")
    dire("Résultats : " + ", ".join(c.relative_to(RACINE).as_posix() for c in chemins))
    if bilan.contenu["pannes"] is None:
        dire("E3 manque : lance python scripts/pannes.py, puis relance cette commande.")
    faites = len(bilan.contenu.get("series") or [])
    if arret:
        dire(f"ARRÊT : {arret}\n{faites} série(s) finie(s) sur {a.series}. Relance la même commande plus tard : rien n'est perdu.")
        return 1
    dire("EXPÉRIENCES SANS GEMINI TERMINÉES" if a.sans_llm else f"EXPÉRIENCES TERMINÉES : {faites} série(s) sur {a.series}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

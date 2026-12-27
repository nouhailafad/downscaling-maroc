"""La clé Gemini et ses limites.

python scripts/cle.py ajouter      colle une clé : rien ne s'affiche, elle est essayée, puis gardée dans .env
python scripts/cle.py etat         demande à Google si la limite est atteinte (une demande), et donne l'heure de retour
python scripts/cle.py etat --sans-demande      seulement ce que cet ordinateur sait

La clé n'est jamais affichée. L'essai ne compte pas dans la limite du jour.
"""
from __future__ import annotations

import argparse
import getpass
import os
import shutil
import sys
from pathlib import Path

import _commun  # noqa: F401

from src.config import RACINE, charger_config
from src.llm.compteur import en_clair
from src.llm.fournisseur import FournisseurIndisponible, compteur_du_projet, demander_a_google, essayer_cle

ENV = RACINE / ".env"
PAGE_GOOGLE = "https://aistudio.google.com/rate-limit"
PAR_PROJET = "Google compte les limites par projet, pas par clé : une autre clé du même projet ne donne pas plus de demandes."


def nettoyer(texte: str) -> str:
    """Enlève les espaces, les guillemets, et « GEMINI_API_KEY= » si toute la ligne a été copiée."""
    return texte.strip().removeprefix(f"{charger_config()['llm']['variable_cle']}=").strip().strip("\"'").strip()


def forme_impossible(cle: str) -> str:
    if not cle:
        return "Rien n'a été collé."
    if any(ord(c) < 32 for c in cle):
        return "Le collage n'a pas marché. Dans PowerShell, colle avec un clic droit."
    if not cle.isascii() or any(c.isspace() for c in cle) or len(cle) < 20:
        return "Ce texte ne ressemble pas à une clé."
    return ""


def garder(cle: str, fichier: Path = ENV) -> None:
    """Change seulement cette ligne : les autres réglages de .env restent."""
    from dotenv import set_key

    if not fichier.exists():
        modele = RACINE / ".env.example"
        shutil.copyfile(modele, fichier) if modele.exists() else fichier.touch()
    set_key(fichier, charger_config()["llm"]["variable_cle"], cle, quote_mode="never")


def ajouter() -> int:
    from dotenv import dotenv_values

    nom = charger_config()["llm"]["variable_cle"]
    cle = nettoyer(getpass.getpass("Colle la clé Gemini (rien ne s'affiche) : "))
    if raison := forme_impossible(cle):
        print(f"[ERREUR] {raison} Rien n'est changé.")
        return 1
    ancienne = (dotenv_values(ENV).get(nom) or "").strip() if ENV.exists() else ""
    if cle == ancienne:
        print(f"Cette clé est déjà dans .env. {'Elle marche.' if not (raison := essayer_cle(cle)) else raison}")
        return int(bool(raison))
    if raison := essayer_cle(cle):
        print(f"[ERREUR] {raison} Rien n'est changé.")
        return 1
    if ancienne and input("Une clé existe déjà. La remplacer ? (o/n) ").strip().lower() not in ("o", "oui"):
        print("L'ancienne clé est gardée.")
        return 0
    garder(cle)
    print(f"Gardée dans .env sous le nom {nom} : elle marche.\n{PAR_PROJET}")
    if os.environ.get(nom) not in (None, "", cle):
        print(f"[ATTENTION] Windows a aussi une variable {nom}, et c'est elle qui sera utilisée. Supprime-la dans les variables d'environnement.")
    return 0


def etat(demander: bool = True) -> int:
    c = charger_config()["llm"]
    try:
        compteur = compteur_du_projet()
    except FournisseurIndisponible as e:
        print(f"[ERREUR] {e}")
        return 1
    for modele in (c["modele"], *c["modeles_secours"]):
        reponse = demander_a_google(modele) if demander else ""
        e = compteur.etat(modele)
        if reponse in ("", "jour", "disponible"):
            dit = "LIMITE DU JOUR ATTEINTE" if e["epuise"] else "disponible"
        else:
            dit = reponse
        quand = "à l'instant" if reponse else "à sa dernière réponse"
        print(f"{modele}\n   Google dit        : {dit}, {quand}")
        print(f"   limite du jour    : {e['limite'] or c['requetes_par_jour']}, pour le projet Google de cette clé, {'donnée par Google' if e['limite'] else 'notée dans config.yaml'}")
        print(f"   remise à zéro     : le {en_clair(e['remise'])}")
        print(f"   parties d'ici     : {e['demandes']} aujourd'hui, {e['derniere_minute']} dans la dernière minute")
    print(f"\nGoogle ne donne pas le nombre de demandes restantes. Si la clé sert aussi ailleurs, le total est ici : {PAGE_GOOGLE}")
    return 0


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="La clé Gemini et ses limites.")
    p.add_argument("action", choices=("ajouter", "etat"))
    p.add_argument("--sans-demande", action="store_true", help="etat : n'envoie rien à Google")
    a = p.parse_args()
    return ajouter() if a.action == "ajouter" else etat(not a.sans_demande)


if __name__ == "__main__":
    raise SystemExit(main())

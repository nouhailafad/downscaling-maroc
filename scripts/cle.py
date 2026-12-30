"""Les clés Gemini et leurs limites.

python scripts/cle.py ajouter      colle une clé : rien ne s'affiche, elle est essayée, puis gardée dans .env. À relancer pour chaque clé
python scripts/cle.py etat         demande à Google, pour chaque clé, si la limite est atteinte (une demande par clé), et donne l'heure de retour
python scripts/cle.py etat --sans-demande      seulement ce que cet ordinateur sait

Une clé n'est jamais affichée. L'essai ne compte pas dans la limite du jour.
"""
from __future__ import annotations

import argparse
import getpass
import os
import re
import shutil
import sys
from pathlib import Path

import _commun  # noqa: F401

from src.config import RACINE, charger_config
from src.llm.compteur import en_clair
from src.llm.fournisseur import FournisseurIndisponible, cles_par_nom, compteur_du_projet, demander_a_google, essayer_cle, lire_cles

ENV = RACINE / ".env"
PAGE_GOOGLE = "https://aistudio.google.com/rate-limit"
PAR_PROJET = "Google compte les limites par projet, pas par clé : une autre clé du même projet ne donne pas plus de demandes. Crée chaque clé dans un projet différent."


def nettoyer(texte: str) -> str:
    """Enlève les espaces, les guillemets, et « GEMINI_API_KEY_2= » si toute la ligne a été copiée."""
    return re.sub(rf"^{re.escape(charger_config()['llm']['variable_cle'])}(_\d+)?\s*=", "", texte.strip()).strip().strip("\"'").strip()


def forme_impossible(cle: str) -> str:
    if not cle:
        return "Rien n'a été collé."
    if any(ord(c) < 32 for c in cle):
        return "Le collage n'a pas marché. Dans PowerShell, colle avec un clic droit."
    if not cle.isascii() or any(c.isspace() for c in cle) or len(cle) < 20:
        return "Ce texte ne ressemble pas à une clé."
    return ""


def garder(nom: str, cle: str) -> None:
    """Change seulement cette ligne : les autres réglages de .env restent."""
    from dotenv import set_key

    if not ENV.exists():
        modele = RACINE / ".env.example"
        shutil.copyfile(modele, ENV) if modele.exists() else ENV.touch()
    set_key(ENV, nom, cle, quote_mode="never")


def nom_libre() -> str:
    """GEMINI_API_KEY, puis GEMINI_API_KEY_2, _3... : le premier nom sans valeur."""
    from dotenv import dotenv_values

    base, remplies = charger_config()["llm"]["variable_cle"], dotenv_values(ENV) if ENV.exists() else {}
    return next(n for n in (base, *(f"{base}_{k}" for k in range(2, 1000))) if not (remplies.get(n) or "").strip())


def ajouter() -> int:
    cle = nettoyer(getpass.getpass("Colle la clé Gemini (rien ne s'affiche) : "))
    if raison := forme_impossible(cle):
        print(f"[ERREUR] {raison} Rien n'est changé.")
        return 1
    if nom := next((n for n, c in cles_par_nom().items() if c == cle), ""):
        print(f"Cette clé est déjà là, sous le nom {nom}. {'Elle marche.' if not (raison := essayer_cle(cle)) else raison}")
        return int(bool(raison))
    if raison := essayer_cle(cle):
        print(f"[ERREUR] {raison} Rien n'est changé.")
        return 1
    garder(nom := nom_libre(), cle)
    if os.environ.get(nom) not in (None, cle):
        print(f"[ATTENTION] Windows a aussi une variable {nom}, et c'est elle qui sera utilisée. Supprime-la dans les variables d'environnement.")
    nombre = len(cles_par_nom())
    print(f"Gardée dans .env sous le nom {nom} : elle marche. {nombre} clé{'s' if nombre > 1 else ''} en tout.\n{PAR_PROJET}")
    return 0


def _dire(e: dict, reponse: str) -> str:
    """Ce que Google a dit de cette clé, en français."""
    if reponse not in ("", "jour", "disponible"):
        return reponse
    if e["epuise"]:
        return "LIMITE DU JOUR ATTEINTE"
    if e["motif"]:
        return f"{'clé refusée' if e['motif'] == 'refusee' else 'limite de la minute atteinte'}, laissée tranquille jusqu'au {en_clair(e['pause'])}"
    return "disponible"


def etat(demander: bool = True) -> int:
    c = charger_config()["llm"]
    try:
        lire_cles()
    except FournisseurIndisponible as e:
        print(f"[ERREUR] {e}")
        return 1
    for nom, cle in cles_par_nom().items():
        print(f"{nom} :")
        for modele in (c["modele"], *c["modeles_secours"]):
            reponse = demander_a_google(modele, cle) if demander else ""
            e = compteur_du_projet(cle).etat(modele)
            quand = "à l'instant" if reponse else "à sa dernière réponse"
            print(f"  {modele}\n   Google dit        : {_dire(e, reponse)}, {quand}")
            print(f"   limite du jour    : {e['limite'] or c['requetes_par_jour']}, pour le projet Google de cette clé, {'donnée par Google' if e['limite'] else 'notée dans config.yaml'}")
            print(f"   remise à zéro     : le {en_clair(e['remise'])}")
            print(f"   parties d'ici     : {e['demandes']} aujourd'hui, {e['derniere_minute']} dans la dernière minute")
    print(f"\nGoogle ne donne pas le nombre de demandes restantes. Si une clé sert aussi ailleurs, le total est ici : {PAGE_GOOGLE}")
    return 0


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Les clés Gemini et leurs limites.")
    p.add_argument("action", choices=("ajouter", "etat"))
    p.add_argument("--sans-demande", action="store_true", help="etat : n'envoie rien à Google")
    a = p.parse_args()
    return ajouter() if a.action == "ajouter" else etat(not a.sans_demande)


if __name__ == "__main__":
    raise SystemExit(main())

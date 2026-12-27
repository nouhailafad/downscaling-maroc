"""Fabrique la démonstration livrée avec le code : de vrais résultats, sans les 3 Go de données.

python scripts/preparer_demo.py             copie les résultats, puis garde les réponses de Gemini aux trois exemples
python scripts/preparer_demo.py --donnees   seulement les résultats, sans Gemini

À lancer sur l'ordinateur qui a les données complètes. Écrit dans donnees_demo/ et docs/exemple/.
Réussi seulement si les trois exemples se rejouent ensuite sans réseau et sans clé.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import shutil
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import _commun  # noqa: F401
import pandas as pd

from src.agents import collecteur
from src.agents.lancement import demarrer, preparer_services
from src.config import DOSSIERS, RACINE, charger_config
from src.donnees.manifeste import chemin_manifeste
from src.donnees.notation import chemin_notation
from src.interface.accueil import EXEMPLES
from src.llm.client import DOSSIER_CACHE, REPONSES_LIVREES, ClientLLM
from src.llm.fournisseur import FournisseurHorsLigne, FournisseurIndisponible, fournisseur_reel
from src.rapport.cartes_du_rapport import champs_medians, chemin_des_champs
from src.science.indices import changements_par_zone, chemin_des_changements
from src.science.validation import chemin_validation, valider

DEMO, EXEMPLE = RACINE / DOSSIERS["demo"], RACINE / "docs" / "exemple"
METHODES_COMPAREES = ("EQM", "QDM", "BCSD")
PASSAGES = 3


@contextlib.contextmanager
def mode(nom: str) -> Iterator[None]:
    avant = os.environ.get("MODE_DONNEES")
    os.environ["MODE_DONNEES"] = nom
    try:
        yield
    finally:
        os.environ.pop("MODE_DONNEES")
        if avant is not None:
            os.environ["MODE_DONNEES"] = avant


def _ecrire_json(chemin: Path, contenu: object) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(contenu), encoding="utf-8", newline="\n")


def copier_resultats() -> int:
    """Relit chaque résultat avec les vraies données, puis l'écrit sous le nom que la démonstration cherchera. Renvoie la taille en octets."""
    c = charger_config()
    for nom in ("prepare", "corrige", "indices"):
        shutil.rmtree(DEMO / nom, ignore_errors=True)
    with mode("reelles"):
        manifeste, notation = chemin_manifeste().read_bytes(), chemin_notation().read_bytes()
        t = collecteur.lire_candidats()
        modeles = list(t[t.statut.isin(["ok", "suspect"])].modele)
        retenus = [m["modele"] for m in collecteur.selection_gelee()["selection"]["retenus"]]
        changements = {(m, v, k): changements_par_zone(m, v, k) for m in modeles for v in c["variables"] for k in METHODES_COMPAREES}
        scores = {(m, v, k): valider(m, v, k) for m in modeles for v in c["variables"] for k in c["methodes"]}
        choix = {v: {"methode": c["methodes_du_calcul_complet"][v], "reglage": None} for v in c["variables"]}
        champs = {v: champs_medians(retenus, v, choix[v]) for v in c["variables"]}
    with mode("demo"):
        for chemin, contenu in ((chemin_manifeste(), manifeste), (chemin_notation(), notation)):
            chemin.parent.mkdir(parents=True, exist_ok=True)
            chemin.write_bytes(contenu)
        for (m, v, k), valeurs in changements.items():
            _ecrire_json(chemin_des_changements(m, v, k), {"|".join(cle): x for cle, x in valeurs.items()})
        for (m, v, k), x in scores.items():
            _ecrire_json(chemin_validation(m, v, k), x)
        for v, ds in champs.items():
            ds.to_netcdf(chemin_des_champs(retenus, v, choix[v]), engine="netcdf4", encoding={k: {"zlib": True, "complevel": 9} for k in ds.data_vars})
    return sum(p.stat().st_size for p in DEMO.rglob("*") if p.is_file())


class ClientQuiNote(ClientLLM):
    """Retient le nom de chaque réponse gardée qu'il a utilisée."""

    utilisees: set[str]

    def _chemin_cache(self, *a):
        chemin = super()._chemin_cache(*a)
        self.utilisees.add(chemin.name)
        return chemin


def jouer(question: str, nom: str, dossier: Path, client: type[ClientLLM], fournisseur, cache: Path, livre: Path | None) -> tuple[dict, ClientLLM]:
    services, _ = preparer_services(nom, True, dossier=dossier)
    services.client = client(fournisseur, services.budget, cache, services.journal, livre)
    if isinstance(services.client, ClientQuiNote):
        services.client.utilisees = set()
    s = demarrer(question, id_execution=nom, services=services, chemin_memoire=dossier / "memoire.sqlite")
    if not s.attend_humain:
        raise RuntimeError(f"« {question} » n'arrive pas au brouillon : {s.etat.get('message', '')}")
    return s.etat, services.client


def rejouer(question: str, nom: str, dossier: Path) -> list[str]:
    """Sans réseau, avec les seules réponses livrées. Vide : tout est rejoué. Sinon, ce qui manque."""
    etat, _ = jouer(question, nom, dossier, ClientLLM, FournisseurHorsLigne(), dossier / "cache_vide", REPONSES_LIVREES)
    return [a for a in etat["alertes"] if "hors ligne" in a]


def garder_les_reponses(dossier: Path) -> list[str]:
    """Les trois exemples avec Gemini. Une réponse illisible n'est jamais gardée : on recommence, seules les absentes sont redemandées."""
    fournisseur, problemes = fournisseur_reel(), []
    shutil.rmtree(REPONSES_LIVREES, ignore_errors=True)
    REPONSES_LIVREES.mkdir(parents=True)
    for i, question in enumerate(EXEMPLES, 1):
        for passage in range(1, PASSAGES + 1):
            _, client = jouer(question, f"exemple_{i}_{passage}", dossier, ClientQuiNote, fournisseur, DOSSIER_CACHE, None)
            for nom in sorted(client.utilisees):
                if (source := DOSSIER_CACHE / nom).exists():
                    shutil.copy2(source, REPONSES_LIVREES / nom)
            manque = rejouer(question, f"rejeu_{i}_{passage}", dossier)
            print(f"   {i}. {question} : {len(client.utilisees)} réponses, {client.budget.utilises} nouvelle(s) requête(s){'' if not manque else ', à refaire'}", flush=True)
            if not manque:
                break
        problemes += manque
    return problemes


def garder_un_exemple(dossier: Path) -> None:
    """Le brouillon et la trace du premier exemple, pour voir le résultat sans rien installer."""
    nom = max((p.name for p in dossier.glob("rejeu_1_*")), key=lambda n: int(n.split("_")[-1]))
    EXEMPLE.mkdir(parents=True, exist_ok=True)
    shutil.copy2(next((dossier / nom).glob("*.pdf")), EXEMPLE / "rapport_brouillon.pdf")
    shutil.copy2(dossier / nom / "trace.jsonl", EXEMPLE / "trace.jsonl")


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Fabrique la démonstration livrée avec le code.")
    p.add_argument("--donnees", action="store_true", help="seulement les résultats, sans Gemini")
    a = p.parse_args()
    try:
        print(f"Résultats copiés : {copier_resultats() / 1e6:.1f} Mo", flush=True)
    except (FileNotFoundError, pd.errors.EmptyDataError) as e:
        print(f"[ERREUR] {e}")
        return 1
    if a.donnees:
        print("DÉMONSTRATION : RÉSULTATS PRÊTS")
        return 0
    print("Trois exemples avec Gemini, puis sans réseau", flush=True)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temporaire, mode("demo"):
        try:
            problemes = garder_les_reponses(Path(temporaire))
        except FournisseurIndisponible as e:
            print(f"[ERREUR] {e}")
            return 1
        garder_un_exemple(Path(temporaire))
    if problemes:
        print("DÉMONSTRATION INCOMPLÈTE : relance cette commande plus tard.\n   " + "\n   ".join(problemes))
        return 1
    taille = sum(p.stat().st_size for p in DEMO.rglob("*") if p.is_file())
    print(f"DÉMONSTRATION PRÊTE : {taille / 1e6:.1f} Mo, 3 exemples rejoués sans réseau")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

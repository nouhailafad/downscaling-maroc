"""Le dépôt est-il prêt à être montré ? Contrôle le dernier commit et TOUT l'historique de Git.

python scripts/verifier_depot.py             1 à 3 minutes
python scripts/verifier_depot.py --complet   installe aussi le projet dans un environnement neuf et lance les tests, 20 à 40 minutes

1. aucune clé, aucun fichier interdit, dans aucun ancien commit ;
2. aucun gros fichier oublié, aucun lien cassé dans le README ;
3. une copie neuve, sans nos données ni notre fichier .env, joue la démonstration.
"""
from __future__ import annotations

import argparse
import contextlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import _commun  # noqa: F401
from verifier_etape import fichiers_interdits

from src.config import RACINE

MAX_KO = 700
# Formes de clés connues. Une clé inventée pour un test contient « Fausse » ou « Test ».
CLES = re.compile(r"AIza[0-9A-Za-z_-]{30,}|AQ\.[0-9A-Za-z_-]{30,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|\bgh[pousr]_[0-9A-Za-z]{30,}|\bsk-[0-9A-Za-z_-]{30,}")
CLE_REMPLIE = re.compile(r"(?:^\s*(?:GEMINI_API_KEY\w*|CDS_KEY)\s*=|^\s*key\s*:)\s*[\"']?([^\s\"'#]{12,})")
INVENTEE = re.compile(r"fausse|test|exemple|xxxx|ta_cle|colle", re.I)


def cles_de_cet_ordinateur(fichier: Path = RACINE / ".env") -> list[str]:
    """Les vraies clés, pour les chercher telles quelles. Elles ne sont jamais affichées."""
    if not fichier.exists():
        return []
    from dotenv import dotenv_values

    return [v for nom, v in dotenv_values(fichier).items() if "KEY" in nom and v and len(v) >= 8]


def git(*arguments: str, dans: Path = RACINE) -> str:
    r = subprocess.run(["git", "-c", "core.quotepath=off", *arguments], cwd=dans, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"git {arguments[0]} : {r.stderr.strip()[:300]}")
    return r.stdout


def lignes_ajoutees(dans: Path = RACINE) -> Iterator[tuple[str, str, str]]:
    """(commit, fichier, ligne) pour chaque ligne ajoutée un jour, même effacée depuis. Lu au fil de l'eau : l'historique peut être gros."""
    p = subprocess.Popen(["git", "-c", "core.quotepath=off", "log", "--all", "-p", "-m", "--no-color", "--no-ext-diff", "--unified=0", "--format=commit %h"], cwd=dans,
                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace")
    commit = fichier = ""
    with p.stdout:
        for li in p.stdout:
            if li.startswith("commit "):
                commit = li[7:].strip()
            elif li.startswith("+++ "):
                fichier = li[4:].strip().removeprefix("b/")
            elif li.startswith("+"):
                yield commit, fichier, li[1:].rstrip("\n")
    p.wait()


def cles_dans_l_historique(secrets: list[str], dans: Path = RACINE) -> list[str]:
    """Où est la clé, jamais la clé elle-même."""
    trouvees = []
    for commit, fichier, li in lignes_ajoutees(dans):
        suspects = [m[0] for m in CLES.finditer(li)] + [m[1] for m in CLE_REMPLIE.finditer(li)]
        if any(s in li for s in secrets) or any(not INVENTEE.search(s) for s in suspects):
            trouvees.append(f"commit {commit}, {fichier}")
    return list(dict.fromkeys(trouvees))


def fichiers_de_l_historique(dans: Path = RACINE) -> list[str]:
    return sorted({f for f in git("log", "--all", "-m", "--name-only", "--diff-filter=AR", "--format=", dans=dans).splitlines() if f})


def gros_fichiers(dans: Path = RACINE) -> list[str]:
    sortie = []
    for li in git("ls-tree", "-r", "-l", "HEAD", dans=dans).splitlines():
        infos, nom = li.split("\t", 1)
        ko = int(infos.split()[3]) // 1024 if infos.split()[3].isdigit() else 0
        if ko > MAX_KO:
            sortie.append(f"{nom} : {ko} Ko")
    return sortie


def liens_casses(dans: Path = RACINE) -> list[str]:
    """Les fichiers et les images cités par le README sont-ils dans le dernier commit ?"""
    presents = set(git("ls-tree", "-r", "--name-only", "HEAD", dans=dans).splitlines())
    texte = git("show", "HEAD:README.md", dans=dans)
    return [f"README.md cite {x}, absent du dépôt" for x in dict.fromkeys(re.findall(r"\]\((?!https?:)([^)#]+)\)", texte)) if x not in presents]


def _effacer(dossier: Path) -> None:
    """Sous Windows, les fichiers de .git sont en lecture seule : on les libère avant d'effacer."""
    def liberer(fonction, chemin, _):
        with contextlib.suppress(OSError):
            os.chmod(chemin, stat.S_IWRITE)
            fonction(chemin)
    shutil.rmtree(dossier, onexc=liberer)


def _lancer(commande: list[str], dossier: Path, limite_s: int) -> tuple[bool, str]:
    propre = {k: v for k, v in os.environ.items() if k not in ("MODE_DONNEES", "COPIE_DONNEES", "PYTHONPATH") and not k.startswith("GEMINI_API_KEY")}
    r = subprocess.run(commande, cwd=dossier, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=limite_s, env={**propre, "PYTHONUTF8": "1"})
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def copie_neuve(complet: bool) -> list[str]:
    """Clone le dernier commit, comme une personne qui découvre le projet. Le dossier a un espace et un accent, exprès."""
    temporaire = Path(tempfile.mkdtemp())
    try:
        clone = temporaire / "copie à essayer"
        git("clone", "--quiet", "--no-hardlinks", str(RACINE), str(clone), dans=temporaire)
        python = sys.executable
        etapes = [("la démonstration", ["scripts/demo.py", "--essai"], 900)]
        if complet:
            environnement = clone / ".venv"
            print("   installation dans un environnement neuf...", flush=True)
            subprocess.run([sys.executable, "-m", "venv", str(environnement)], check=True)
            python = str(environnement / ("Scripts/python.exe" if os.name == "nt" else "bin/python"))
            etapes = [("l'installation", ["-m", "pip", "install", "-q", "-r", "requirements.txt"], 3600), *etapes, ("les tests", ["-m", "pytest", "-q"], 3600)]
        problemes = []
        for nom, arguments, limite in etapes:
            bon, sortie = _lancer([python, *arguments], clone, limite)
            print("\n".join(f"      {li}" for li in sortie.splitlines()[-7:]), flush=True)
            if not bon:
                problemes.append(f"{nom} échoue dans une copie neuve")
                break
        return problemes
    finally:
        _effacer(temporaire)


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Le dépôt est-il prêt à être montré ?")
    p.add_argument("--complet", action="store_true", help="installer dans un environnement neuf et lancer tous les tests")
    a = p.parse_args()
    try:
        commits = len(git("rev-list", "--all").split())
    except (FileNotFoundError, RuntimeError) as e:
        print(f"[ERREUR] Git ne répond pas ici : {e}")
        return 1
    if en_attente := git("status", "--porcelain").splitlines():
        print(f"[ATTENTION] {len(en_attente)} fichier(s) non enregistré(s). Seul le dernier commit est contrôlé : fais d'abord git add, puis git commit.")
    problemes = []

    def dire(nom: str, liste: list[str]) -> None:
        print(f"[{'OK' if not liste else 'PROBLÈME'}] {nom}")
        for x in liste[:20]:
            print(f"      {x}")
        problemes.extend(liste)
    dire(f"Aucune clé dans l'historique, {commits} commits relus", cles_dans_l_historique(cles_de_cet_ordinateur()))
    dire("Aucun fichier interdit, même ancien", fichiers_interdits(fichiers_de_l_historique()))
    dire(f"Aucun fichier de plus de {MAX_KO} Ko", gros_fichiers())
    dire("Les fichiers cités par le README sont là", liens_casses())
    print("Copie neuve, sans données et sans clé", flush=True)
    dire("Une copie neuve fonctionne", copie_neuve(a.complet))
    if problemes:
        print(f"\nDÉPÔT À CORRIGER : {len(problemes)} problème(s). Une clé trouvée ? Supprime-la d'abord chez le fournisseur, puis demande de l'aide avant d'envoyer quoi que ce soit.")
        return 1
    print("\nDÉPÔT PRÊT")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

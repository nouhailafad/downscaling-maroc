"""Vérifie une étape du plan en une seule commande et écrit un compte rendu.

Lancer :  python scripts/verifier_etape.py 1.1
Résultat : executions/sorties/sortie_1.1.txt

La liste des contrôles de chaque étape est dans scripts/etapes.yaml.
"""
from __future__ import annotations

import argparse
import datetime
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path

import yaml

RACINE = Path(__file__).resolve().parents[1]
LIGNES_MAX = 400          # un compte rendu doit rester lisible
_CLE = re.compile(r"AIza[\w-]{20,}|AQ\.[\w-]{20,}|sk-[\w-]{20,}|gsk_\w{20,}|gh[pousr]_\w{20,}")
_INTERDITS = re.compile(r"(^|/)\.env$|\.nc$|\.sqlite$|\.cdsapirc$|(^|/)\.?venv/|^donnees(_synthetiques)?/(?!\.gitkeep$)")


def valeurs_secretes(fichier_env: Path) -> list[str]:
    """Valeurs du fichier .env, pour pouvoir les masquer. Elles ne sont jamais affichées."""
    if not fichier_env.exists():
        return []
    from dotenv import dotenv_values

    return [v for v in dotenv_values(fichier_env).values() if v and len(v) >= 8]


def masquer(texte: str, secrets: list[str]) -> str:
    """Remplace toute clé connue, ou qui ressemble à une clé."""
    for s in sorted(secrets, key=len, reverse=True):
        texte = texte.replace(s, "[MASQUÉ]")
    return _CLE.sub("[MASQUÉ]", texte)


def fichiers_interdits(suivis: list[str]) -> list[str]:
    """Fichiers que Git ne doit jamais suivre : clés, données, environnements."""
    return [f for f in suivis if _INTERDITS.search(f.replace("\\", "/"))]


def raccourcir(texte: str, maximum: int = LIGNES_MAX) -> str:
    """Garde le début et la fin d'une sortie trop longue."""
    lignes = texte.splitlines()
    if len(lignes) <= maximum:
        return "\n".join(lignes)
    moitie = maximum // 2
    coupees = len(lignes) - 2 * moitie
    return "\n".join([*lignes[:moitie], f"... ({coupees} lignes coupées) ...", *lignes[-moitie:]])


def _git(*arguments: str) -> str:
    try:
        r = subprocess.run(["git", *arguments], cwd=RACINE, capture_output=True, text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def lancer(controle: dict) -> tuple[bool, str, float]:
    """Lance un contrôle. Renvoie (réussi, sortie, durée en secondes)."""
    commande = [str(c) for c in controle["commande"]]
    if commande[0] == "python":
        commande[0] = sys.executable                    # le Python de .venv, pas un autre
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", **{k: str(v) for k, v in controle.get("env", {}).items()}}
    debut = time.time()
    try:
        r = subprocess.run(commande, cwd=RACINE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, timeout=controle.get("limite_s", 900))
        sortie, reussi = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n"), r.returncode == 0
    except subprocess.TimeoutExpired as e:
        sortie = (e.stdout or b"").decode("utf-8", "replace") + f"\nARRÊTÉ : plus de {controle.get('limite_s', 900)} secondes."
        reussi = False
    except FileNotFoundError:
        sortie, reussi = f"Commande introuvable : {commande[0]}", False
    attendu = controle.get("attendu")
    if reussi and attendu and not re.search(attendu, sortie):
        reussi = False
        sortie += f"\nATTENDU MAIS ABSENT : {attendu}"
    return reussi, sortie, time.time() - debut


def verifier(numero: str, etapes: dict, dossier: Path) -> int:
    """Lance tous les contrôles d'une étape et écrit le compte rendu. Renvoie le nombre d'échecs."""
    etape = etapes[numero]
    secrets = valeurs_secretes(RACINE / ".env")
    rapport: list[str] = []

    def dire(texte: str = "", ecran: bool = True) -> None:
        texte = masquer(texte, secrets)
        rapport.append(texte)
        if ecran:
            print(texte, flush=True)

    dire(f"ÉTAPE {numero} : {etape['titre']}")
    dire(f"Date : {datetime.datetime.now():%Y-%m-%d %H:%M}")
    dire(f"Système : {platform.system()} {platform.release()} | Python {platform.python_version()}")
    dire(f"Dernier commit : {_git('log', '-1', '--oneline') or 'aucun'}")
    modifies = _git("status", "--short").splitlines()
    dire(f"Fichiers modifiés depuis ce commit : {len(modifies)}")
    dire("\n".join(modifies[:80]), ecran=False)

    resultats = []
    interdits = fichiers_interdits(_git("ls-files").splitlines())
    resultats.append(("Aucun fichier interdit dans Git", not interdits, 0.0))
    if interdits:
        dire("ATTENTION, Git suit des fichiers interdits : " + ", ".join(interdits[:10]))

    for i, controle in enumerate(etape["controles"], 1):
        dire(f"\n--- {i}/{len(etape['controles'])} {controle['nom']} ---")
        dire("$ " + " ".join(str(c) for c in controle["commande"]), ecran=False)
        reussi, sortie, duree = lancer(controle)
        dire(raccourcir(sortie), ecran=False)
        print(masquer("\n".join(sortie.strip().splitlines()[-controle.get("montrer", 6):]), secrets), flush=True)
        resultats.append((controle["nom"], reussi, duree))

    dire("\n===== RÉSUMÉ =====")
    for nom, reussi, duree in resultats:
        dire(f"[{'RÉUSSI' if reussi else 'ÉCHEC '}] {nom} ({duree:.0f} s)")
    echecs = sum(not r for _, r, _ in resultats)
    dire("Tout est réussi." if not echecs else f"{echecs} contrôle(s) en échec.")
    for a in etape.get("a_regarder", []):
        dire(f"À regarder : {a}")

    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"sortie_{numero}.txt"
    chemin.write_text("\n".join(rapport) + "\n", encoding="utf-8")
    print(f"\nFichier à renvoyer : {chemin}")
    for a in etape.get("a_renvoyer", []):
        print(f"Et aussi : {a}")
    return echecs


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")      # accents dans PowerShell
    etapes = yaml.safe_load((RACINE / "scripts" / "etapes.yaml").read_text(encoding="utf-8"))
    p = argparse.ArgumentParser(description="Vérifie une étape du plan.")
    p.add_argument("etape", help="numéro, par exemple 1.1")
    numero = p.parse_args().etape
    if numero not in etapes:
        print(f"Étape inconnue : {numero}. Étapes disponibles : {', '.join(etapes)}")
        return 2
    return int(verifier(numero, etapes, RACINE / "executions" / "sorties") > 0)


if __name__ == "__main__":
    raise SystemExit(main())

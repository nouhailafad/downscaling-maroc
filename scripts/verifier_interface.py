"""Vérifie l'application comme un utilisateur : le serveur démarre, une question part, la page la suit jusqu'au brouillon.

python scripts/verifier_interface.py                avec le modèle de langage
python scripts/verifier_interface.py --sans-llm     avec les règles du programme
"""
from __future__ import annotations

import logging
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from html import unescape

import _commun  # noqa: F401
from streamlit.testing.v1 import AppTest

logging.disable(logging.WARNING)                          # sans serveur, Streamlit écrit des avertissements sans intérêt

from src.agents import lanceur
from src.config import RACINE
from src.interface.accueil import EXEMPLES
from src.interface.recit import duree

ATTENTE_MAX_S = 600


def _lire(adresse: str) -> tuple[int, int]:
    with urllib.request.urlopen(adresse, timeout=5) as r:
        return r.status, len(r.read())


def serveur() -> str:
    """Démarre la vraie application, demande sa page et sa police, puis l'arrête."""
    with socket.socket() as s:
        s.bind(("localhost", 0))
        port = s.getsockname()[1]
    p = subprocess.Popen([sys.executable, "-m", "streamlit", "run", "app.py", "--server.port", str(port), "--server.headless", "true"], cwd=RACINE,
                         env={**os.environ, "NO_PROXY": "localhost"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        debut = time.monotonic()
        while True:
            try:
                _lire(f"http://localhost:{port}/_stcore/health")
                break
            except OSError:
                if p.poll() is not None or time.monotonic() - debut > 90:
                    raise RuntimeError("Le serveur ne démarre pas. Essaie : python -m streamlit run app.py") from None
                time.sleep(0.3)
        attente = time.monotonic() - debut
        tailles = [_lire(f"http://localhost:{port}{x}")[1] for x in ("/", "/app/static/STIXGeneral.ttf")]
        assert min(tailles) > 500, "page ou police vide"
        return f"prêt en {duree(attente)}, page et police servies"
    finally:
        p.terminate()
        p.wait(20)


def _page(**parametres) -> AppTest:
    at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=60)
    for k, v in parametres.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, "la page affiche une erreur"
    return at


def _html(at: AppTest) -> str:
    return unescape(" ".join(x.proto.body for x in at.get("html")))


def _bouton(at: AppTest, libelle: str):
    return next(b for b in at.button if b.label == libelle)


def _nombre_d_executions() -> int:
    return len(list(lanceur.DOSSIER.glob("20*_*/trace.jsonl")))


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    sans_llm, bons, identifiant = "--sans-llm" in sys.argv, [], ""

    def dire(nom: str, detail: str) -> None:
        bons.append(nom)
        print(f"[OK] {nom} : {detail}", flush=True)

    dire("Serveur", serveur())

    avant = _nombre_d_executions()
    at = _page()
    _bouton(at, EXEMPLES[0]).click().run()
    assert at.text_input[0].value == EXEMPLES[0]
    dire("Exemple", "un clic remplit la question sans rien lancer")

    if sans_llm:
        at.checkbox[0].check()
    _bouton(at, "Lancer l'étude").click()
    at.run()
    identifiant = at.query_params["execution"]
    identifiant = identifiant[0] if isinstance(identifiant, list) else identifiant
    assert lanceur.demarrer(EXEMPLES[0], {"sans_llm": sans_llm}) == identifiant, "un second clic a lancé une autre exécution"
    vus, debut = [], time.monotonic()
    while (e := lanceur.etat(identifiant))["en_cours"]:
        if e["actuelle"] and e["actuelle"]["agent"] not in vus[-1:]:
            vus.append(e["actuelle"]["agent"])
        assert time.monotonic() - debut < ATTENTE_MAX_S, "les agents n'ont pas fini à temps"
        time.sleep(0.2)
    assert e["situation"] == "attente", f"{e['situation']} : {e['message']}"
    dire("Étude", f"{len(e['etapes'])} étapes en {duree(e['duree_s'])}, {e['appels_llm']} requête(s) au modèle de langage")
    dire("Suivi en direct", "vu au travail : " + ", ".join(vus))

    page = _html(_page(execution=identifiant))
    for attendu in ("Brouillon prêt", "Modèles climatiques", "Méthode de correction", "Validation humaine", "Souss-Massa"):
        assert attendu in page, f"absent de la page : {attendu}"
    assert not re.search(r"Traceback|Error\b|\bNone\b|\bnan\b", page), "un mot technique est visible"
    dire("Page de l'étude", "plan, modèles, méthodes et déroulement affichés")

    _page(execution=identifiant)
    assert _nombre_d_executions() == avant + 1, "recharger la page a lancé une exécution"
    dire("Recharger et double clic", "une seule exécution")

    at = _page()
    at.text_input[0].set_value("Quel temps fera-t-il à Agadir en 2030 ?")
    _bouton(at, "Lancer l'étude").click().run()
    i = at.query_params["execution"]
    i = i[0] if isinstance(i, list) else i
    while lanceur.etat(i)["en_cours"]:
        time.sleep(0.1)
    refus = _html(_page(execution=i))
    assert "hors du cadre" in refus and "2041-2060" in refus
    dire("Question impossible", "expliquée en français, avec les périodes possibles")

    print(f"\nÉtude à regarder : {identifiant}")
    print(f"INTERFACE PRÊTE : {len(bons)} contrôles sur 7")
    return int(len(bons) != 7)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, RuntimeError) as erreur:
        print(f"[ÉCHEC] {erreur}")
        raise SystemExit(1) from None

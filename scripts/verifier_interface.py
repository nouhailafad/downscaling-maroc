"""Vérifie l'application comme un utilisateur : le serveur démarre, une question part, on explore, on corrige, on approuve.
Puis la même chose sans réseau, et l'historique.

python scripts/verifier_interface.py                avec le modèle de langage
python scripts/verifier_interface.py --sans-llm     avec les règles du programme
"""
from __future__ import annotations

import contextlib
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
from src.interface.accueil import EXEMPLES, MODES
from src.interface.recit import duree
from src.interface.resultats import faits_de
from src.rapport.assemblage import valeur_signee

ATTENTE_MAX_S = 600
SOI_MEME = ("127.0.0.1", "::1", "localhost")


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
        tailles = [_lire(f"http://localhost:{port}{x}")[1] for x in ("/", "/app/static/Geist-Regular.ttf")]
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


def _attendre(identifiant: str) -> dict:
    debut = time.monotonic()
    while (e := lanceur.etat(identifiant))["en_cours"]:
        assert time.monotonic() - debut < ATTENTE_MAX_S, "les agents n'ont pas fini à temps"
        time.sleep(0.2)
    return e


def _identifiant(at: AppTest) -> str:
    i = at.query_params["execution"]
    return i[0] if isinstance(i, list) else i


def _lancer(question: str, mode: str) -> str:
    at = _page()
    at.text_input[0].set_value(question)
    at.radio[0].set_value(mode)
    _bouton(at, "Lancer l'étude").click().run()
    return _identifiant(at)


def _remplir(at: AppTest, libelle: str, valeur: str) -> None:
    next(t for t in [*at.text_input, *at.text_area] if t.label == libelle).set_value(valeur)


@contextlib.contextmanager
def _reseau_coupe():
    """Comme si le Wi-Fi était éteint : toute connexion vers l'extérieur est refusée, et comptée.

    Les connexions de l'ordinateur vers lui-même restent permises : sous Windows, Python en ouvre une pour chaque boucle asyncio.
    """
    essais, vraies = [], (socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo)

    def filtrer(vraie, rang: int):
        def essayer(*a, **k):
            adresse = a[rang] if len(a) > rang else k.get("host")
            hote = adresse[0] if isinstance(adresse, tuple) else adresse
            if hote in SOI_MEME:
                return vraie(*a, **k)
            essais.append(hote)
            raise OSError("réseau coupé pour l'essai")
        return essayer
    socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = filtrer(vraies[0], 1), filtrer(vraies[1], 1), filtrer(vraies[2], 0)
    try:
        yield essais
    finally:
        socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo = vraies


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    sans_llm, bons = "--sans-llm" in sys.argv, []
    mode = "sans_llm" if sans_llm else "en_ligne"

    def dire(nom: str, detail: str) -> None:
        bons.append(nom)
        print(f"[OK] {nom} : {detail}", flush=True)

    dire("Serveur", serveur())

    avant = _nombre_d_executions()
    at = _page()
    _bouton(at, EXEMPLES[0]).click().run()
    assert at.text_input[0].value == EXEMPLES[0]
    at.radio[0].set_value(mode)
    _bouton(at, "Lancer l'étude").click().run()
    identifiant = _identifiant(at)
    assert lanceur.demarrer(EXEMPLES[0], MODES[mode][1]) == identifiant, "un second clic a lancé une autre exécution"
    e = _attendre(identifiant)
    assert e["situation"] == "attente", f"{e['situation']} : {e['message']}"
    page = _html(_page(execution=identifiant))
    for attendu in ("Brouillon prêt", "Modèles climatiques", "Méthode de correction", "Validation humaine", "Souss-Massa"):
        assert attendu in page, f"absent de la page : {attendu}"
    assert not re.search(r"Traceback|Error\b|\bNone\b|\bnan\b", page), "un mot technique est visible"
    assert _nombre_d_executions() == avant + 1, "recharger la page a lancé une exécution"
    dire("Étude", f"{len(e['etapes'])} étapes en {duree(e['duree_s'])}, {e['appels_llm']} requête(s), une seule exécution malgré deux clics")

    at = _page(execution=identifiant)
    premier = at.selectbox[0].value
    at.selectbox[3].select_index(1).run()
    f = next(x for x in faits_de(e["etat"]) if (x.indicateur, x.scenario) == (premier, "ssp585"))
    assert not at.exception and valeur_signee(f) in _html(at), "la valeur affichée n'est pas celle du calcul"
    dire("Résultats", f"{valeur_signee(f)} affiché, comme dans le calcul ({f.id})")

    _bouton(at, "Approuver et publier").click().run()
    assert "Écris ton nom" in _html(at) and lanceur.etat(identifiant)["situation"] == "attente", "publié sans nom"
    _remplir(at, "Ce qu'il faut corriger", "Résumé plus court.")
    _bouton(at, "Demander une correction").click().run()
    e = _attendre(identifiant)
    assert e["situation"] == "attente" and e["reponses"] == ["approuver", "refuser"], f"{e['situation']} : {e['message']}"
    at = _page(execution=identifiant)
    _remplir(at, "Ton nom", "Vérification automatique")
    _bouton(at, "Approuver et publier").click().run()
    e = _attendre(identifiant)
    assert e["situation"] == "publie" and (lanceur.DOSSIER / identifiant / e["etat"]["chemins"]["rapport"]).exists(), f"{e['situation']} : {e['message']}"
    dire("Réponse", "refusée sans nom, corrigée une fois, puis approuvée et publiée")

    with _reseau_coupe() as essais:
        gardee = _attendre(_lancer(EXEMPLES[0], "hors_ligne"))
        nouvelle = _attendre(_lancer("Les jours de forte pluie vont-ils changer à Casablanca vers 2050 ?", "hors_ligne"))
    auteurs = {s: [x["auteur"] for x in e["etat"]["brouillon"].values()].count("agent") for s, e in (("gardee", gardee), ("nouvelle", nouvelle))}
    assert not essais and gardee["situation"] == nouvelle["situation"] == "attente", f"appels réseau : {essais}, {gardee['situation']}, {nouvelle['situation']}"
    page = _html(_page(execution=nouvelle["id"]))
    assert "Hors ligne" in page and "hors ligne, réponse jamais gardée" in page, "la page ne dit pas que la question est nouvelle"
    if not sans_llm:
        assert auteurs["gardee"], "aucune réponse gardée n'a servi : Gemini a-t-il répondu pendant la première étude ?"
    dire("Hors ligne", f"0 appel réseau ; question connue : {auteurs['gardee']} section(s) écrite(s) par l'agent, question nouvelle : {auteurs['nouvelle']}, et la page le dit")

    at = _page(execution=nouvelle["id"])
    _bouton(at, "Refuser le rapport").click().run()
    e = _attendre(nouvelle["id"])
    page = _html(_page(page="historique"))
    assert e["situation"] == "refuse" and not (lanceur.DOSSIER / nouvelle["id"] / "rapport.pdf").exists(), "un rapport refusé a été publié"
    assert all(x in page for x in (identifiant, nouvelle["id"], "publié", "refusé", "à valider")), "études absentes de l'historique"
    dire("Refus et historique", "rapport refusé gardé sans être publié, études retrouvées")

    e = _attendre(_lancer("Quelle était la chaleur à Agadir en 2015 ?", mode))
    page = _html(_page(execution=e["id"]))
    assert "hors du cadre" in page and "2041-2060" in page
    dire("Question impossible", "expliquée en français, avec les périodes possibles")

    print(f"\nÉtude à regarder : {gardee['id']}")
    print(f"INTERFACE PRÊTE : {len(bons)} contrôles sur 7")
    return int(len(bons) != 7)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (AssertionError, RuntimeError) as erreur:
        print(f"[ÉCHEC] {erreur}")
        raise SystemExit(1) from None

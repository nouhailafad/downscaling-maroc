"""Journal : écritures en parallèle, clés masquées, ligne coupée, affichage."""
import sys
from concurrent.futures import ThreadPoolExecutor

import lire_trace as script
import pytest

from src.journal import LONGUEUR_MAX, Journal, lire_trace


def test_200_ecritures_en_parallele(tmp_path):
    j = Journal("essai", tmp_path)
    with ThreadPoolExecutor(16) as fils:
        list(fils.map(lambda i: j.ecrire("agent", "outil", f"entrée {i}", "é" * 3000), range(200)))
    lignes = lire_trace("essai", tmp_path)
    assert {e["entree"] for e in lignes} == {f"entrée {i}" for i in range(200)}
    assert len(lignes) == 200 and all(e["sortie"] == "é" * 3000 for e in lignes)


def test_cle_masquee_partout(tmp_path):
    fausse = "AIza" + "x" * 35
    j = Journal("essai", tmp_path)
    j._secrets = ["motdepasse-perso"]
    j.ecrire("llm", "llm", {"messages": [f"clé {fausse}"]}, ["motdepasse-perso"])
    j.ecrire("llm", "llm", "x" * (LONGUEUR_MAX - 10) + fausse)          # clé à cheval sur la coupure
    brut = j.chemin.read_text(encoding="utf-8")
    assert "AIza" not in brut and "motdepasse" not in brut
    assert brut.count("[MASQUÉ") >= 2


def test_ligne_coupee_ignoree_et_reprise_propre(tmp_path):
    j = Journal("essai", tmp_path)
    j.ecrire("a", "decision", "un")
    with open(j.chemin, "ab") as f:
        f.write('{"heure": "2026", "entree": "coup\u00e9'.encode()[:-1])     # arrêt au milieu d'un accent
    with pytest.warns(UserWarning, match="ligne 2"):
        assert len(lire_trace("essai", tmp_path)) == 1
    Journal("essai", tmp_path).ecrire("a", "decision", "deux")           # reprise après l'arrêt
    with pytest.warns(UserWarning):
        assert [e["entree"] for e in lire_trace("essai", tmp_path)] == ["un", "deux"]


def test_types_et_identifiants_refuses(tmp_path):
    with pytest.raises(ValueError, match="Type d'événement inconnu"):
        Journal("essai", tmp_path).ecrire("a", "autre")
    for mauvais in ("../ailleurs", "", "a/b", "a b"):
        with pytest.raises(ValueError, match="Identifiant"):
            Journal(mauvais, tmp_path)
    with pytest.raises(FileNotFoundError):
        lire_trace("absent", tmp_path)


def test_tableau_affiche(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("src.journal.RACINE", tmp_path)
    monkeypatch.setattr(script, "RACINE", tmp_path)
    monkeypatch.setattr(sys, "argv", ["lire_trace.py"])
    assert script.main() == 1                                            # aucune exécution
    monkeypatch.setattr(sys, "argv", ["lire_trace.py", "--essai"])
    assert script.main() == 0
    texte = capsys.readouterr().out
    assert "[MASQUÉ]" in texte and "AIza" not in texte
    assert "appels réels au LLM : 1 | tokens : 912" in texte

"""Outils de vérification : secrets masqués, fichiers interdits, compte rendu."""
import re
import sys

import pytest
import verifier_etape as ve
import yaml

from src.config import RACINE

ETAPES = yaml.safe_load((RACINE / "scripts" / "etapes.yaml").read_text(encoding="utf-8"))


def test_les_cles_sont_masquees():
    fausse = "AIza" + "x" * 35
    texte = ve.masquer(f"clé {fausse} et motdepasse-perso-123", ["motdepasse-perso-123"])
    assert fausse not in texte and "motdepasse" not in texte
    assert texte.count("[MASQUÉ]") == 2


def test_fichiers_interdits_reperes():
    suivis = [".env", ".env.example", "src/config.py", "donnees/.gitkeep", "donnees/brut/a.nc", "bcsd_env/.venv/x.py", "etats.sqlite"]
    assert ve.fichiers_interdits(suivis) == [".env", "donnees/brut/a.nc", "bcsd_env/.venv/x.py", "etats.sqlite"]


def test_sortie_longue_raccourcie():
    court = ve.raccourcir("\n".join(str(i) for i in range(1000)), 10).splitlines()
    assert court[0] == "0" and court[-1] == "999" and len(court) == 11


def test_compte_rendu_ecrit_avec_accents_et_echec_visible(tmp_path, capsys):
    etapes = {"9.9": {"titre": "Essai", "controles": [
        {"nom": "bon", "commande": ["python", "-c", "print('été réussi')"], "attendu": "été"},
        {"nom": "absent", "commande": ["python", "-c", "print('rien')"], "attendu": "introuvable"},
        {"nom": "plante", "commande": ["python", "-c", "raise SystemExit(3)"]},
        {"nom": "trop long", "commande": ["python", "-c", "import time; time.sleep(30)"], "limite_s": 1},
    ]}}
    assert ve.verifier("9.9", etapes, tmp_path) >= 3
    texte = (tmp_path / "sortie_9.9.txt").read_text(encoding="utf-8")
    assert "[RÉUSSI] bon" in texte and "été réussi" in texte
    for nom in ("absent", "plante", "trop long"):
        assert f"[ÉCHEC ] {nom}" in texte
    assert "Fichier à renvoyer" in capsys.readouterr().out


def test_etape_inconnue(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["verifier_etape.py", "0.0"])
    assert ve.main() == 2
    assert "Étape inconnue" in capsys.readouterr().out


def test_les_etapes_existent_dans_le_plan_et_leurs_scripts_aussi():
    plan = re.findall(r"^## Étape (\d\.\d)", (RACINE / "PLAN.md").read_text(encoding="utf-8"), re.M)
    assert len(plan) == 28
    for numero, etape in ETAPES.items():
        assert numero in plan
        for c in etape["controles"]:
            for mot in c["commande"]:
                if str(mot).startswith("scripts/"):
                    assert (RACINE / mot).exists(), mot


@pytest.mark.parametrize("nom", ["README.md", "SETUP.md", "RULES.md", "DATASETS.md", "PROJECT_SPEC.md", "PROGRESS.md",
                                 "docs/GIT.md", "docs/DEPANNAGE.md", "docs/learn/README.md"])
def test_les_documents_cites_existent(nom):
    texte = (RACINE / nom).read_text(encoding="utf-8")
    for cible in re.findall(r"`([\w./-]+\.(?:md|yaml|ipynb|txt))`", texte):
        if "X" in cible or cible.startswith(("donnees", "executions", "sortie")):
            continue
        assert any((RACINE / d / cible).exists() for d in ("", "docs", "docs/learn", "notebooks", "scripts")), f"{nom} cite {cible}"

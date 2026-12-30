"""Étape 8.2. La démonstration livrée, et le contrôle du dépôt avant de le montrer."""
import json
import re
import subprocess
import sys

import demo
import pytest
import verifier_depot as vd
from preparer_demo import METHODES_COMPAREES, ClientQuiNote, jouer, rejouer
from verifier_etape import fichiers_interdits

from evaluation.exactitude import lire_reference
from src.agents import collecteur
from src.config import DOSSIERS, RACINE, charger_config, mode_demo
from src.donnees.preparation import ouvrir_prepare
from src.interface.accueil import EXEMPLES
from src.llm import client as module_client
from src.llm.client import Budget, ClientLLM
from src.llm.fournisseur import FournisseurHorsLigne, Reponse
from src.science.indices import changements_par_zone
from src.science.validation import tableau_scores

DEMO = RACINE / DOSSIERS["demo"]


@pytest.fixture
def en_demo(monkeypatch):
    monkeypatch.setenv("MODE_DONNEES", "demo")
    monkeypatch.delenv("COPIE_DONNEES", raising=False)


# --- les résultats livrés

def test_les_nombres_livres_sont_les_vrais(en_demo):
    """8 064 changements : ceux de la démonstration sont ceux du calcul de référence, sans aucun recalcul."""
    assert mode_demo()
    t, n = lire_reference(), 0
    vrais = {(r.modele, r.methode, r.indicateur, r.zone, r.periode, r.scenario): (r.changement, r.unite) for r in t.itertuples()}
    for m in sorted(set(t.modele)):
        for v in charger_config()["variables"]:
            for k in METHODES_COMPAREES:
                for (i, z, p, s), (x, u) in changements_par_zone(m, v, k).items():
                    vrai, unite = vrais[m, k, i, z, p, s]
                    assert abs(x - vrai) <= 0.0101 and u == unite
                    n += 1
    assert n == len(vrais) == 8064


def test_les_scores_sont_livres(en_demo):
    modeles = [m["modele"] for m in json.loads((RACINE / "evaluation" / "selection_finale.json").read_text(encoding="utf-8"))["selection"]["retenus"]]
    for v in charger_config()["variables"]:
        assert dict(zip(*(tableau_scores(v, modeles)[c] for c in ("methode", "barrieres")), strict=True))["QDM"] == "OK"
    assert collecteur.fichiers_absents("EC-Earth3") == []


def test_rien_n_est_recalcule_en_demo(en_demo):
    with pytest.raises(FileNotFoundError, match="Démonstration"):
        ouvrir_prepare("ERA5", "tasmax")


def test_la_demo_reste_petite_et_autorisee():
    fichiers = [p for p in DEMO.rglob("*") if p.is_file()]
    assert 90 < len(fichiers) and sum(p.stat().st_size for p in fichiers) < 3e6
    assert fichiers_interdits(["donnees_demo/indices/carte.nc", "donnees/prepare/a.nc", "a.nc", "donnees_demo/.env"]) == ["donnees/prepare/a.nc", "a.nc", "donnees_demo/.env"]


def test_la_page_annonce_la_demonstration(en_demo, monkeypatch, tmp_path):
    from streamlit.testing.v1 import AppTest

    from src.agents import lanceur
    monkeypatch.setattr(lanceur, "DOSSIER", tmp_path)
    at = AppTest.from_file(str(RACINE / "app.py"), default_timeout=30).run()
    assert not at.exception and at.radio[0].value == "hors_ligne" and any("Démonstration" in x.proto.body for x in at.get("html"))


# --- les réponses livrées

class Gemini:
    """Répond au Superviseur seulement. Les autres réponses sont illisibles, donc jamais gardées."""

    modeles = FournisseurHorsLigne().modeles

    def __init__(self):
        self.n = 0

    def completer(self, systeme, utilisateur, temperature=0.2, *, agent="", avant_requete=lambda: None, **k):
        from src.agents.demandes import plan_par_regles
        avant_requete()
        self.n += 1
        return Reponse(json.dumps(plan_par_regles(EXEMPLES[0]).model_dump(), ensure_ascii=False) if agent == "superviseur" else "illisible", 1, self.modeles[0])


def test_une_reponse_livree_sert_sans_reseau_et_n_est_jamais_modifiee(en_demo, tmp_path, monkeypatch):
    import preparer_demo
    livrees, cache = tmp_path / "livrees", tmp_path / "cache"
    monkeypatch.setattr(preparer_demo, "REPONSES_LIVREES", livrees)
    _, c = jouer(EXEMPLES[0], "avec", tmp_path, ClientQuiNote, Gemini(), cache, None)
    livrees.mkdir()
    presentes = [n for n in c.utilisees if (cache / n).exists()]
    for n in presentes:
        (livrees / n).write_bytes((cache / n).read_bytes())
    assert len(presentes) == 1 and len(c.utilisees) > 3
    manque = rejouer(EXEMPLES[0], "sans", tmp_path)
    assert manque and not any("Plan" in a for a in manque)                                      # le plan vient des réponses livrées, le reste manque et c'est dit
    assert not (tmp_path / "cache_vide").exists() and len(list(livrees.iterdir())) == 1


def test_les_reponses_livrees_ne_cachent_pas_une_demande_neuve(tmp_path):
    client = ClientLLM(Gemini(), Budget(3), None, None, module_client.REPONSES_LIVREES)
    assert client._chemin_cache("a", "b", module_client.BaseModel, 0.2) is None                  # « neuf » : ni cache, ni réponse livrée


# --- le contrôle du dépôt

@pytest.fixture
def depot(tmp_path):
    def g(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q")
    return tmp_path, g


def test_une_cle_effacee_est_encore_dans_l_historique(depot):
    dossier, g = depot
    cle = "AIza" + "Sy9kQwErTyUiOpAsDfGhJkLzXcVbNm12345"
    (dossier / "notes.txt").write_text(f"ma clé : {cle}\n", encoding="utf-8")
    g("add", ".")
    g("commit", "-qm", "oups")
    (dossier / "notes.txt").write_text("rien\n", encoding="utf-8")
    g("commit", "-qam", "effacee")
    trouve = vd.cles_dans_l_historique([], dossier)
    assert len(trouve) == 1 and "notes.txt" in trouve[0] and cle not in trouve[0]                # on dit où, jamais la clé


def test_les_vraies_cles_et_les_fichiers_interdits_sont_cherches(depot):
    dossier, g = depot
    (dossier / ".env").write_text("GEMINI_API_KEY=motdepasse-tres-long\nEARTHENGINE_PROJET=mon-projet-123\n", encoding="utf-8")
    (dossier / "a.md").write_text("mon-projet-123\n", encoding="utf-8")
    assert vd.cles_de_cet_ordinateur(dossier / ".env") == ["motdepasse-tres-long"]                # un nom de projet n'est pas une clé
    g("add", ".")
    g("commit", "-qm", "tout")
    g("rm", "-q", ".env")
    g("commit", "-qm", "retire")
    assert vd.fichiers_interdits(vd.fichiers_de_l_historique(dossier)) == [".env"]
    assert len(vd.cles_dans_l_historique(["motdepasse-tres-long"], dossier)) == 1


def test_les_cles_inventees_des_tests_sont_acceptees(depot):
    dossier, g = depot
    (dossier / "t.py").write_text('CLE = "AIzaFausseCleDeTest0123456789abcdefghijk"\n', encoding="utf-8")
    (dossier / ".env.example").write_text("GEMINI_API_KEY=\nCDS_KEY=\n", encoding="utf-8")
    g("add", ".")
    g("commit", "-qm", "ok")
    assert vd.cles_dans_l_historique([], dossier) == [] and vd.fichiers_interdits(vd.fichiers_de_l_historique(dossier)) == []


# --- le README

def test_un_lien_casse_du_readme_est_vu(depot):
    dossier, g = depot
    (dossier / "README.md").write_text("[a](docs/a.pdf) [b](https://x.org) ![c](c.png)\n", encoding="utf-8")
    (dossier / "c.png").write_bytes(b"x")
    g("add", ".")
    g("commit", "-qm", "x")
    assert vd.liens_casses(dossier) == ["README.md cite docs/a.pdf, absent du dépôt"]


def test_chaque_commande_du_readme_existe():
    texte = (RACINE / "README.md").read_text(encoding="utf-8")
    cites = set(re.findall(r"scripts/\w+\.py", texte))
    assert "scripts/demo.py" in cites and all((RACINE / s).exists() for s in cites)
    for image in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", texte):
        assert (RACINE / image).exists(), image


def test_demo_dit_quoi_faire_si_le_dossier_manque(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("MODE_DONNEES", "reelles")                                                # remis comme avant à la fin du test
    monkeypatch.setattr(demo, "dossier_donnees", lambda: tmp_path)
    monkeypatch.setattr(sys, "argv", ["demo.py"])
    assert demo.main() == 1 and "git clone" in capsys.readouterr().out

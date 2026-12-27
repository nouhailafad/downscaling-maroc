"""La page : elle montre ce que les agents ont fait, elle ne relance rien, elle parle français."""
import re
from html import unescape

import pytest
from streamlit.testing.v1 import AppTest
from test_lanceur import DEMANDE, monde  # noqa: F401

from src.agents import lanceur
from src.config import RACINE, charger_config
from src.interface import accueil, recit, style, suivi

APP = str(RACINE / "app.py")


def html(at) -> str:
    return unescape(" ".join(x.proto.body for x in at.get("html")))


def page(**parametres):
    at = AppTest.from_file(APP, default_timeout=30)
    for k, v in parametres.items():
        at.query_params[k] = v
    return at.run()


def bouton(at, libelle):
    return next(b for b in at.button if b.label == libelle)


# --- la page entière

def test_accueil_question_et_trois_exemples(monde):  # noqa: F811
    at = page()
    assert not at.exception and at.text_input[0].label == "Question" and [b.label for b in at.button][-3:] == list(accueil.EXEMPLES)
    bouton(at, accueil.EXEMPLES[0]).click().run()
    assert at.text_input[0].value == accueil.EXEMPLES[0] and monde.departs == []          # un exemple remplit le champ, sans lancer


def test_lancer_puis_suivre_puis_recharger(monde):  # noqa: F811
    at = page()
    at.text_input[0].set_value(DEMANDE)
    at.checkbox[0].check()
    bouton(at, "Lancer l'étude").click().run()
    identifiant = at.query_params["execution"][0] if isinstance(at.query_params["execution"], list) else at.query_params["execution"]
    monde.attendre(identifiant)
    neuve = page(execution=identifiant)                                                   # une autre fenêtre, ou F5
    texte = html(neuve)
    assert "Brouillon prêt" in texte and "Agadir" in texte and "Collecteur" in texte and "5 modèles retenus sur 8" in texte
    page(execution=identifiant)
    assert len(monde.departs) == 1 and monde.departs[0][1] == {"sans_llm": True}


def test_question_vide_expliquee(monde):  # noqa: F811
    at = page()
    bouton(at, "Lancer l'étude").click().run()
    assert "Écris une question" in html(at) and monde.departs == [] and "execution" not in at.query_params


@pytest.mark.parametrize("identifiant", ["inconnue", "../../.env", "<script>alert(1)</script>"])
def test_adresse_inconnue_expliquee(monde, identifiant):  # noqa: F811
    at = page(execution=identifiant)
    assert not at.exception and "Étude introuvable" in html(at) and "<script>" not in "".join(x.proto.body for x in at.get("html"))


def test_une_panne_de_la_page_reste_lisible(monde, monkeypatch):  # noqa: F811
    monkeypatch.setattr(lanceur, "etat", lambda i: {}["absent"])
    at = page(execution="x")
    assert not at.exception and "n'a pas pu s'afficher" in html(at) and "KeyError" not in html(at)
    assert "KeyError" in (monde.dossier / "erreur_interface.txt").read_text(encoding="utf-8")


def test_etude_interrompue_propose_la_reprise(monde, monkeypatch):  # noqa: F811
    info = {"id": "x", "demande": DEMANDE, "situation": "interrompue", "en_cours": False, "reponses": [], "message": "", "etapes": [], "actuelle": None, "duree_s": 1.0,
            "appels_llm": 0, "limite_llm": 25, "etat": {}}
    reprises = []
    monkeypatch.setattr(lanceur, "etat", lambda i: info)
    monkeypatch.setattr(lanceur, "continuer", reprises.append)
    at = page(execution="x")
    bouton(at, "Reprendre l'étude").click().run()
    assert reprises == ["x"]


# --- les phrases

def test_chaque_agent_a_un_nom_et_une_activite():
    from src.agents.graphe import AGENTS
    for a in ("superviseur", *AGENTS, "publication"):
        assert a in recit.NOMS and a in recit.AU_TRAVAIL
    assert set(recit.ORDRE) == {"superviseur", *AGENTS, "approbation"}


@pytest.mark.parametrize("s, attendu", [(0.04, "0,0 s"), (3.27, "3,3 s"), (9.97, "10 s"), (42.4, "42 s"), (61, "1 min 01 s")])
def test_durees(s, attendu):
    assert recit.duree(s) == attendu


def test_raisons_sans_nom_de_fichier():
    assert recit.en_clair("Écarté car son statut est casse avec un problème critique sur tasmax historical.") == "Écarté car son statut est « cassé » avec un problème critique sur la température du passé."


def test_requetes_et_reponses_gardees():
    assert recit.appels({"requetes": 2, "gardees": 1, "refus": 1}) == "2 requêtes, 1 réponse gardée, 1 réponse refusée" and recit.appels({"requetes": 0, "gardees": 0, "refus": 0}) == ""


def test_les_agents_a_venir_suivent_l_ordre():
    faites = [{"agent": a, "type": "etape"} for a in ("superviseur", "collecteur")]
    assert recit.a_venir(faites, {"agent": "downscaler"}, "en_cours")[0] == "faits" and recit.a_venir(faites, None, "attente") == []


def test_methodes_scores_et_barrieres():
    c = {"methode": "QDM", "raison": "Meilleur <b>score</b>."}
    lignes = [{"methode": "EQM", "global": 0.69, "ecart_signal": 0.45, "barrieres": "signal déformé de 0,45 °C, limite 0,30"}, {"methode": "QDM", "global": 0.7, "ecart_signal": 0.0, "barrieres": "OK"}]
    t = suivi._methodes({"tasmax": c}, {"tasmax": lignes})
    assert re.search(r'class="choisi"><td>QDM', t) and "acceptée" in t and "limite 0,30" in t and "<b>" not in t
    assert "QDM" in suivi._methodes({"tasmax": c}, {})                                    # une exécution d'avant cette étape


# --- l'apparence

def _luminance(c):
    v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def test_contrastes_et_une_seule_couleur():
    """4,5 contre 1 au moins, sur fond blanc : lisible sur un vidéoprojecteur. Une seule couleur : l'accent du rapport."""
    couleurs = set(re.findall(r"#[0-9a-fA-F]{6}\b", style.CSS))
    vives = {c for c in couleurs if max(int(c[i:i + 2], 16) for i in (1, 3, 5)) - min(int(c[i:i + 2], 16) for i in (1, 3, 5)) > 12}
    assert vives == {style.ACCENT}
    for c in re.findall(r"(?<!-)color: (#[0-9a-fA-F]{6})", style.CSS):
        if not re.search(rf"border-color: {c}", style.CSS):
            assert 1.05 / (_luminance(c) + 0.05) >= 4.5, c


def test_reglages_de_la_page():
    import tomllib
    r = tomllib.loads((RACINE / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert r["theme"]["base"] == "light" and r["theme"]["primaryColor"] == style.ACCENT and r["client"]["showErrorDetails"] == "none" and r["server"]["address"] == "localhost"
    assert all((RACINE / f["url"].removeprefix("app/")).exists() for f in r["theme"]["fontFaces"])


def test_carte_nomme_les_six_regions():
    svg = style.carte_des_regions().decode("utf-8")
    assert all(f"<!-- {z['nom']} -->" in svg for z in charger_config()["zones"].values())

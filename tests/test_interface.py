"""La page : elle montre ce que les agents ont fait, elle ne relance rien, elle parle français."""
import re
import socket
import sys
import tempfile
from html import unescape
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from test_lanceur import DEMANDE, monde  # noqa: F401
from test_rapport_complet import LOIN, PRES, ecrire, vrai_etat

from src.agents import lanceur
from src.agents.superviseur import Services
from src.config import RACINE, charger_config
from src.interface import accueil, historique, rapport, recit, resultats, style, suivi
from src.journal import Journal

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
    assert not at.exception and at.text_input[0].label == "Question" and [b.label for b in at.button if b.label in accueil.EXEMPLES] == list(accueil.EXEMPLES)
    assert all(z["nom"] in html(at) for z in charger_config()["zones"].values())       # les six régions possibles sont dites avant de lancer
    bouton(at, accueil.EXEMPLES[0]).click().run()
    assert at.text_input[0].value == accueil.EXEMPLES[0] and monde.departs == []          # un exemple remplit le champ, sans lancer


def test_lancer_puis_suivre_puis_recharger(monde):  # noqa: F811
    at = page()
    at.text_input[0].set_value(DEMANDE)
    at.radio[0].set_value("sans_llm")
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
    """4,5 contre 1 au moins, sur le noir de la page ou le blanc de la feuille. Une couleur par fond : l'orange, et l'accent du rapport."""
    couleurs = set(re.findall(r"#[0-9a-fA-F]{6}\b", style.CSS))
    vives = {c for c in couleurs if max(int(c[i:i + 2], 16) for i in (1, 3, 5)) - min(int(c[i:i + 2], 16) for i in (1, 3, 5)) > 30}
    assert vives == {style.VIF, style.ACCENT}
    for c in re.findall(r"(?<!-)color: (#[0-9a-fA-F]{6})", style.CSS):
        if not re.search(rf"border-color: {c}", style.CSS):
            assert max((_luminance(c) + 0.05) / 0.05, 1.05 / (_luminance(c) + 0.05)) >= 4.5, c
    for sur_noir in (style.ENCRE, style.DOUX, style.VIF):
        assert (_luminance(sur_noir) + 0.05) / 0.05 >= 7, sur_noir
    for sur_blanc in (style.NOIR, style.GRIS, style.ACCENT):
        assert 1.05 / (_luminance(sur_blanc) + 0.05) >= 4.5, sur_blanc


def test_reglages_de_la_page():
    import tomllib
    r = tomllib.loads((RACINE / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert r["theme"]["base"] == "dark" and r["theme"]["backgroundColor"] == style.FOND and r["theme"]["primaryColor"] == style.VIF and r["client"]["showErrorDetails"] == "none" and r["server"]["address"] == "localhost"
    assert all((RACINE / f["url"].removeprefix("app/")).exists() for f in r["theme"]["fontFaces"])


def test_rien_ne_vient_d_internet():
    """L'image et les polices sont dans static/, et l'application les sert elle-même."""
    adresses = re.findall(r"url\([\"']?([^)\"']+)", style.CSS)
    assert adresses and all((RACINE / a.lstrip("/").removeprefix("app/")).exists() for a in adresses), adresses
    assert "http" not in style.CSS
    assert all((RACINE / "static" / f"LICENSE_{n}").exists() for n in ("GEIST", "STIX"))


def test_la_police_a_tous_les_signes_de_la_page():
    from matplotlib.ft2font import FT2Font
    for f in (RACINE / "static").glob("Geist-*.ttf"):
        signes = FT2Font(str(f)).get_charmap()
        assert [c for c in "éèêëàâçîïôùûœÉÈÀÇ°%+−«»'’–:;?!,.0123456789" if ord(c) not in signes] == [], f.name


def test_la_meme_barre_sur_chaque_page(monde):  # noqa: F811
    for at in (page(), page(page="historique"), page(execution="20260101-000000-inconnue")):
        assert not at.exception and {"Nouvelle question", "Études précédentes"} <= {b.label for b in at.button} and style.NOM in html(at)
    at = bouton(page(), "Études précédentes").click().run()
    assert "Études précédentes</h" in html(at)
    assert "Quel climat" not in html(at) and bouton(at, "Nouvelle question").click().run().text_input[0].label == "Question"


# --- étape 7.2 : résultats, réponse, historique, hors ligne

@pytest.fixture(scope="module")
def etude():
    """Une vraie étude, avec de vraies valeurs : l'état que la page reçoit."""
    e, _ = vrai_etat(("oriental", "souss_massa"), periodes=(PRES, LOIN), demande="Comment vont évoluer les canicules à Agadir et dans l'Oriental ?")
    return e


def info_de(etat, **suite):
    return {"id": "x", "demande": etat["demande"], "situation": "attente", "en_cours": False, "reponses": ["approuver", "corriger", "refuser"], "message": "", "etapes": [], "actuelle": None,
            "duree_s": 1.0, "appels_llm": 0, "limite_llm": 25, "etat": etat, **suite}


def test_la_valeur_affichee_est_celle_du_fait(etude):
    faits = resultats.faits_de(etude)
    f = next(x for x in faits if x.etiquette == "solide" and x.accord)
    fiche = unescape(resultats.fiche(f))
    from src.rapport.assemblage import valeur_signee
    assert valeur_signee(f) in fiche and f.id in fiche and "modèles sur" in fiche
    t = unescape(resultats.tableau_des_regions(faits, f.indicateur, f.zone, f.scenario))
    assert t.count("<tr") == 3 and re.search(r'class="choisi"><td>' + resultats.nom_zone(f.zone), t)


def test_parts_d_incertitude_font_cent():
    x = {"variable": "pr", "periode": "2041-2060", "parts": {"modele": 0.661, "scenario": 0.052, "methode": 0.021, "combinaisons": 0.266}, "dominante": "modele"}
    h = resultats.parts([x], "pr", "2041-2060")
    assert sum(int(n) for n in re.findall(r"width:(\d+)%", h)) == 100 and h.count(style.VIF) == 2 and resultats.parts([x], "pr", "2081-2100") == ""


@pytest.mark.parametrize("bas, haut, attendu", [(14, 46, [0, 10, 20, 30, 40, 50]), (1.4, 3.5, [0, 1, 2, 3, 4]), (-31, 6, [-40, -30, -20, -10, 0, 10]), (0, 0, None)])
def test_graduations_rondes_avec_zero(bas, haut, attendu):
    g = resultats._graduations(bas, haut)
    assert 0 in g and g[0] <= bas and g[-1] >= haut and len(g) <= 8 and (attendu is None or g == pytest.approx(attendu))


def test_les_deux_scenarios_sur_le_meme_axe(etude):
    """La position de chaque point, relue dans la page, redonne la valeur du fait."""
    faits = resultats.faits_de(etude)
    for f in (x for x in faits if x.borne_basse is not None):
        siens = sorted((x for x in faits if (x.indicateur, x.zone, x.periode) == (f.indicateur, f.zone, f.periode)), key=lambda x: x.scenario)
        g = resultats._graduations(min(x.borne_basse for x in siens), max(x.borne_haute for x in siens))
        h = resultats.intervalles(faits, f)
        lues = [g[0] + float(p) / 100 * (g[-1] - g[0]) for p in re.findall(r'<em style="left:([\d.]+)%', h)]
        assert lues == pytest.approx([x.valeur for x in siens], abs=(g[-1] - g[0]) / 900), f.id
        assert h.count("barre-s choisie") == 1 and "<svg" not in h                       # Streamlit retire les dessins SVG d'une page


def test_un_exemple_de_l_accueil_ouvre_toujours_une_carte():
    """Vu sous Windows : « pluie et sécheresse » s'ouvrait sur un indicateur sans carte, avec un grand vide au milieu."""
    from src.rapport.cartes_du_rapport import UNITES
    pluie, chaleur = ["CDD", "PRtot", "R1", "RX1"], ["TX35", "TXmoy", "TXx", "VCJ"]
    assert resultats.premiers(accueil.EXEMPLES[2], pluie) == ["PRtot", "CDD"] and resultats.premiers(accueil.EXEMPLES[0], chaleur) == ["VCJ", "TX35"]
    assert resultats.premiers("Les fortes pluies à Casablanca ?", pluie) == ["RX1"] and "RX1" not in UNITES      # la question passe avant la carte


def test_la_page_ne_calcule_jamais_une_carte(monkeypatch, tmp_path):
    from src.rapport import cartes_du_rapport as c
    monkeypatch.setattr(c, "chemin_des_champs", lambda *a: tmp_path / "absent.nc")
    monkeypatch.setattr(c, "calculer_indices", lambda *a, **k: pytest.fail("un calcul a été lancé"))
    assert c.champs_gardes(["IPSL-CM6A-LR"], "tasmax", {"methode": "QDM", "reglages": {}}) is None


def test_onglets_resultats_et_rapport(monde, monkeypatch, etude):  # noqa: F811
    monkeypatch.setattr(lanceur, "etat", lambda i: info_de({**etude, "brouillon": brouillon_de(etude)}))
    at = page(execution="x")
    assert not at.exception and [t.label for t in at.tabs] == ["Rapport", "Résultats", "Travail des agents"]
    assert at.selectbox[0].value == "VCJ" and [s.label for s in at.selectbox] == ["Indicateur", "Région", "Période", "Scénario"]
    at.selectbox[1].set_value("souss_massa").run()
    assert not at.exception and "Jours de vague de chaleur, Souss-Massa" in re.sub("<[^>]+>", "", html(at))
    at.selectbox[0].set_value("TXx").run()
    assert "Pas de carte pour cet indicateur" in html(at)


def brouillon_de(etat):
    """Les quatre sections, écrites par le programme."""
    with tempfile.TemporaryDirectory() as d:
        return ecrire(etat, Services(Journal("x", Path(d)), {}, None))["brouillon"]


def test_reponse_dans_la_page(monde, monkeypatch, etude):  # noqa: F811
    recues = []
    monkeypatch.setattr(lanceur, "etat", lambda i: info_de({**etude, "brouillon": brouillon_de(etude)}))
    monkeypatch.setattr(lanceur, "_relancer", lambda i, **r: recues.append(r))
    at = page(execution="x")
    bouton(at, "Approuver et publier").click().run()
    assert recues == [] and "Écris ton nom" in html(at)
    next(t for t in at.text_input if t.label == "Ton nom").set_value("Amina")
    bouton(at, "Approuver et publier").click().run()
    assert recues == [{"decision": "approuver", "commentaire": "", "par": "Amina"}] and "Écris ton nom" not in html(at)
    at.text_area[0].set_value("Résumé plus court")
    bouton(at, "Demander une correction").click().run()
    bouton(at, "Refuser le rapport").click().run()
    assert [r["decision"] for r in recues] == ["approuver", "corriger", "refuser"] and recues[1]["commentaire"] == "Résumé plus court"


def test_plus_de_correction_apres_la_premiere(monde, monkeypatch, etude):  # noqa: F811
    monkeypatch.setattr(lanceur, "etat", lambda i: info_de({**etude, "brouillon": brouillon_de(etude)}, reponses=["approuver", "refuser"]))
    at = page(execution="x")
    assert "Demander une correction" not in [b.label for b in at.button] and "déjà été utilisée" in html(at)


def test_apercu_et_pdf_ont_le_meme_contenu(monde, monkeypatch, etude):  # noqa: F811
    """La personne approuve ce qu'elle a lu : chaque paragraphe du PDF est dans la page."""
    from src.rapport.assemblage import contenu
    e = {**etude, "brouillon": brouillon_de(etude)}
    monkeypatch.setattr(lanceur, "etat", lambda i: info_de(e))
    lu, c = re.sub("<[^>]+>", "", html(page(execution="x"))), contenu(e)
    assert all(p in lu for _, x in c.sections for p in x) and all(ligne[5] in lu for ligne in c.annexe) and all(x in lu for x in c.limites)


def test_historique_liens_et_texte_sur(monde):  # noqa: F811
    monde.attendre(lanceur.demarrer("La chaleur à Agadir <b>en 2050</b>"))
    at = page(page="historique")
    brut = "".join(x.proto.body for x in at.get("html"))
    assert not at.exception and "à valider" in brut and "?execution=2" in brut and "<b>en 2050</b>" not in brut
    assert set(historique.SITUATIONS) == set(suivi.SITUATIONS)


def test_historique_vide(monde):  # noqa: F811
    assert "Aucune étude" in html(page(page="historique"))


def test_hors_ligne_dit_a_l_ecran(monde, etude):  # noqa: F811
    e = {**etude, "options": {"hors_ligne": True}}
    assert "Hors ligne : réponses déjà gardées seulement" in suivi._entete(info_de(e))
    alertes = [f"Section « {s} » écrite par le code, sans modèle de langage (hors ligne, réponse jamais gardée)." for s in "abc"]
    assert recit.regrouper_alertes(["Zone sèche.", *alertes]) == ["Zone sèche.", "Le modèle de langage n'a pas servi à 3 étapes (hors ligne, réponse jamais gardée). Les règles du programme les ont faites."]
    assert recit.regrouper_alertes(alertes[:1]) == alertes[:1]


def test_etude_ancienne_reste_ouvrable(monde, monkeypatch, etude):  # noqa: F811
    vieille = {k: v for k, v in etude.items() if k not in ("selection", "choix_methodes")} | {"brouillon": {"resume": {}}}
    monkeypatch.setattr(rapport, "contenu", lambda e: {}["methode"])
    monkeypatch.setattr(lanceur, "etat", lambda i: info_de(vieille))
    assert "trop ancienne" in html(page(execution="x"))


def test_l_essai_hors_ligne_marche_aussi_sous_windows():
    """Sous Windows, une boucle asyncio ouvre une connexion de l'ordinateur vers lui-même : elle ne doit pas compter comme du réseau."""
    sys.path.insert(0, str(RACINE / "scripts"))
    from verifier_interface import _reseau_coupe
    with _reseau_coupe() as essais:
        with socket.socket() as serveur, socket.socket() as client:                # ce que fait Python sous Windows
            serveur.bind(("127.0.0.1", 0))
            serveur.listen()
            client.connect(serveur.getsockname())
        assert essais == []
        with pytest.raises(OSError, match="réseau coupé"):
            socket.create_connection(("generativelanguage.googleapis.com", 443), timeout=2)
        with socket.socket() as s, pytest.raises(OSError, match="réseau coupé"):
            s.connect(("8.8.8.8", 443))
        assert essais == ["generativelanguage.googleapis.com", "8.8.8.8"]

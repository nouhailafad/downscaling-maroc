"""PDF, approbation et registre : ce que l'humain a lu est exactement ce qui est publié."""
import copy

import pytest
from PIL import Image
from test_redaction import etat, services  # noqa: F401
from test_superviseur import PLAN

from src.agents import lancement, publication, redacteur, verificateur
from src.agents.publication import mise_en_page, publier
from src.agents.registre import lire_registre, noter
from src.agents.superviseur import router
from src.rapport.assemblage import contenu, empreinte
from src.rapport.faits import faits_de_section, indicateurs_demandes
from src.rapport.pdf import creer_pdf, ecarts_du_pdf

pypdf = pytest.importorskip("pypdf", reason="python -m pip install pypdf==7.4.2")


@pytest.fixture
def pret(services, monkeypatch, tmp_path):  # noqa: F811
    """Un rapport écrit et vérifié, avec une fausse carte."""
    def dessiner(e, dossier):
        Image.new("RGB", (400, 200), "white").save(dossier / "carte_tasmax.png")
        return [{"fichier": "carte_tasmax.png", "legende": "Une carte d'essai."}]
    monkeypatch.setattr(publication, "dessiner", dessiner)
    s = services()
    e = etat()
    e |= redacteur.rediger(e, s)
    e |= verificateur.verifier(e, s)
    e["alertes"] = ["Une alerte : 5 % < 10 % & plus"]
    return {**e, **{k: v for k, v in mise_en_page(e, s).items() if k != "alertes"}}, s


def texte_du(chemin):
    return "\n".join(p.extract_text() for p in pypdf.PdfReader(chemin).pages)


def test_brouillon_relu_mot_pour_mot(pret):
    e, s = pret
    chemin = s.journal.chemin.parent / "brouillon.pdf"
    assert ecarts_du_pdf(chemin, contenu(e)) == []
    texte = texte_du(chemin)
    assert "Brouillon, non validé" in texte and "Copernicus" in texte and "Une carte d'essai." in texte and "Données et méthode" in texte and "Figure 1." in texte and "Hersbach" in texte
    assert "5 % < 10 % & plus" in texte and "■" not in texte and "Exécution t" in texte


def test_le_controle_du_pdf_voit_un_nombre_change(pret):
    e, s = pret
    c = contenu(e)
    c.annexe[0] = (*c.annexe[0][:5], "+99,9 °C", "5/5")
    c.limites.append("Une limite jamais écrite.")
    assert len(ecarts_du_pdf(s.journal.chemin.parent / "brouillon.pdf", c)) == 2


def test_publier_apres_accord(pret):
    e, s = pret
    e |= {"decision_humaine": "approuver", "valide_par": "Amina B."}
    maj = publier(e, s)
    texte = texte_du(s.journal.chemin.parent / "rapport.pdf")
    assert maj["statut"] == "publie" and "par Amina B." in texte and "Brouillon" not in texte
    assert ecarts_du_pdf(s.journal.chemin.parent / "rapport.pdf", contenu(e)) == []


@pytest.mark.parametrize("decision", [None, "refuser", "corriger", "oui"])
def test_aucune_publication_sans_accord(pret, decision):
    e, s = pret
    with pytest.raises(PermissionError, match="aucun humain"):
        publier({**e, "decision_humaine": decision}, s)
    assert not (s.journal.chemin.parent / "rapport.pdf").exists()


def test_contenu_change_apres_la_lecture_refuse(pret):
    e, s = pret
    e = copy.deepcopy(e) | {"decision_humaine": "approuver"}
    e["brouillon"]["resume"]["paragraphes"].append("Une phrase ajoutée en cachette.")
    with pytest.raises(RuntimeError, match="a changé"):
        publier(e, s)
    assert empreinte(contenu(e)) != e["pdf"]["empreinte"]


def test_sans_carte_le_rapport_existe_quand_meme(services, monkeypatch):  # noqa: F811
    def panne(*_):
        raise OSError("x")
    monkeypatch.setattr(publication, "dessiner", panne)
    s, e = services(), etat()
    e |= redacteur.rediger(e, s)
    maj = mise_en_page({**e, "verification": {"erreurs": []}}, s)
    assert "Figures absentes" in maj["alertes"][0] and (s.journal.chemin.parent / "brouillon.pdf").exists()


def test_six_zones_une_longue_demande_et_des_caracteres_speciaux(services, tmp_path):  # noqa: F811
    s, e = services(), etat(zones=("rif_nord", "casablanca_settat", "marrakech_haut_atlas", "souss_massa", "oriental", "sud_saharien"))
    e["demande"] = "Chaleur <b> & pluie à Laâyoune, œuvre « Fès » ? " * 15
    e |= redacteur.rediger(e, s)
    c = contenu({**e, "verification": None})
    chemin = creer_pdf(c, tmp_path / "long.pdf", "x")
    assert ecarts_du_pdf(chemin, c) == [] and [len(t.zones) for t in c.tableaux] == [6, 6] and len(c.annexe) == 192 and not list(tmp_path.glob("*.tmp"))


def test_apres_une_correction_humaine_le_pdf_est_refait():
    d = router({"plan": PLAN, "selection": {"retenus": [{"modele": "EC-Earth3"}]}, "choix_methodes": {"tasmax": 1, "pr": 1}, "bilan": {}, "faits": [], "brouillon": {},
                "verification": {"erreurs": []}, "pdf": {"brouillon": "brouillon.pdf"}, "decision_humaine": "corriger", "commentaire_humain": "Plus court."})
    assert d.maj["pdf"] is None and d.maj["a_corriger"][0]["correction"] == "Plus court."


# --- registre

def fini(numero, **champs):
    return {**etat(), "id_execution": f"x{numero}", "statut": "publie", "valide_par": "Amina ; \"B\"", "chemins": {"rapport": "rapport.pdf"}, "pdf": {"empreinte": "ab"}, **champs}


def test_registre_une_ligne_par_execution(tmp_path):
    r = tmp_path / "registre.csv"
    assert lire_registre(r) == [] and not noter(fini(0, statut="attente"), r)
    assert noter(fini(1, commentaire_humain="Très\nbien"), r) and noter(fini(2, statut="refuse"), r) and noter(fini(1), r)
    lignes = lire_registre(r)
    assert [x["id"] for x in lignes] == ["x2", "x1"] and lignes[1]["valide_par"] == "Amina ; \"B\"" and lignes[0]["statut"] == "refuse"
    assert r.read_bytes().startswith(b"\xef\xbb\xbf")                      # Excel lit bien les accents


def test_registre_ouvert_dans_excel(tmp_path, monkeypatch):
    def bloque(*_):
        raise PermissionError
    monkeypatch.setattr("src.agents.registre.os.replace", bloque)
    assert noter(fini(1), tmp_path / "registre.csv") is False and not list(tmp_path.glob("*.tmp"))


def test_une_demande_refusee_est_aussi_dans_le_registre(services, tmp_path):  # noqa: F811
    lancement.demarrer("La chaleur à Agadir en 2030", id_execution="t", sans_llm=True, services=services(), chemin_memoire=tmp_path / "m.sqlite")
    assert lire_registre(tmp_path / "registre.csv")[0]["statut"] == "hors_perimetre"


# --- le texte suit la demande

def test_le_resume_repond_a_la_question_et_garde_une_seule_periode():
    e = etat()
    e["demande"] = "Les canicules et la sécheresse dans le Souss ?"
    f = redacteur.faits_pour("resume", e, {})
    assert f[0].indicateur == "VCJ" and {x.periode for x in f} == {"2081-2100"} and "CDD" in {x.indicateur for x in f}
    assert indicateurs_demandes("Quelle chaleur à Agadir ?") == () and indicateurs_demandes("risque d'inondations") == ("RX1",)
    from src.agents.contrats import Fait
    assert faits_de_section([Fait.model_validate(x) for x in e["faits"]], "temperature", 4, ("VCJ",))[0].indicateur == "VCJ"

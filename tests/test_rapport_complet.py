"""Le rapport complet : il répond, il compare des choses comparables, et sa forme reste sobre."""
import re

import numpy as np
import pytest
import xarray as xr
from PIL import Image

from src.agents import evaluateur, redacteur
from src.agents.contrats import Fait
from src.rapport import cartes_du_rapport as figures
from src.rapport.assemblage import contenu, en_texte
from src.rapport.controle import controler_texte
from src.rapport.faits import SCENARIOS, fabriquer_faits, faits_par_theme, remplacer_etiquettes
from src.rapport.methode import references, texte_methode
from src.rapport.pdf import _table_des_valeurs, _polices, _styles, _TableauLegende, creer_pdf, ecarts_du_pdf
from src.rapport.style import ACCENT
from src.rapport.trous import resume_de_plusieurs_zones
from src.science.incertitude import bilan_des_parts
from test_faits import CHOIX, CINQ, plan, selection
from test_incertitude import valeurs_de_reference
from test_redaction import etat, services  # noqa: F401

LOIN, PRES = "2081-2100", "2041-2060"
SIX = ("rif_nord", "casablanca_settat", "marrakech_haut_atlas", "souss_massa", "oriental", "sud_saharien")


def vrai_etat(zones=SIX, variables=("tasmax", "pr"), periodes=(PRES, LOIN), demande="Le climat ?"):
    """Un état avec les vrais changements calculés, sans relire les données."""
    p = plan(list(zones), variables, periodes)
    v = {c: {k: x for k, x in d.items() if k[0] in CINQ} for c, d in valeurs_de_reference().items()}
    faits = fabriquer_faits(p, selection(CINQ), CHOIX, {c: x for c, x in v.items() if c[0] in p.indicateurs and c[1] in zones and c[2] in periodes})
    e = etat(faits, zones, variables) | {"plan": p.model_dump(), "demande": demande, "alertes": []}
    e["incertitude"] = bilan_des_parts(v, p.variables, p.indicateurs, p.zones, p.periodes, CINQ, p.scenarios)
    e["bilan"] = evaluateur.bilan_par_regles(faits, e["incertitude"], demande).model_dump()
    return e, faits


def ecrire(e, s):
    return {**e, **redacteur.rediger(e, s), "verification": None}


# --- le bon sens climatique

def test_bon_sens_climatique():
    _, faits = vrai_etat()
    v = {(f.indicateur, f.zone, f.periode, f.scenario): f for f in faits}
    for z in SIX:
        assert v["TXmoy", z, LOIN, "ssp585"].valeur > v["TXmoy", z, LOIN, "ssp245"].valeur > 0
        assert v["TXmoy", z, LOIN, "ssp585"].valeur > v["TXmoy", z, PRES, "ssp585"].valeur
    assert {f.unite for f in faits if f.zone == "sud_saharien" and f.indicateur == "PRtot"} == {"mm"}


# --- le contenu

@pytest.mark.parametrize("zones", [("souss_massa",), ("souss_massa", "oriental"), ("rif_nord", "souss_massa", "oriental")])
def test_les_zones_sont_comparees_a_la_meme_periode(zones):
    e, faits = vrai_etat(zones)
    for section in ("temperature", "pluie", "resume"):
        choisis = redacteur.faits_pour(section, e, {})
        themes = {(f.indicateur, f.periode) for f in choisis}
        assert len(choisis) == len(themes) * len(zones) * 2                      # chaque thème contient toutes les zones et les deux scénarios
        assert choisis[0].periode == LOIN and len(choisis) <= 12
    assert {f.indicateur for f in redacteur.faits_pour("resume", e, {})} >= {"TXmoy", "PRtot"}


def test_theme_demande_en_premier():
    _, faits = vrai_etat(("oriental",))
    f = faits_par_theme(faits, "temperature", 8, ("VCJ",))
    assert [(x.indicateur, x.periode) for x in f[::2]] == [("VCJ", LOIN), ("VCJ", PRES), ("TXmoy", LOIN), ("TXmoy", PRES)]


def test_resume_de_six_zones_recalcule():
    _, faits = vrai_etat()
    s = resume_de_plusieurs_zones(faits)
    texte = remplacer_etiquettes(" ".join(s.paragraphes), faits)
    txmoy = sorted((f.valeur, f.zone) for f in faits if (f.indicateur, f.periode, f.scenario) == ("TXmoy", LOIN, "ssp585"))
    assert f"de {txmoy[0][0]:.1f}".replace(".", ",") in texte and f"à {txmoy[-1][0]:.1f}".replace(".", ",") in texte
    assert "Sud saharien, trop sèche pour un pourcentage" in texte and "Souss-Massa (SSP5-8.5)" in texte and "{" not in texte
    # signes mélangés : on donne les valeurs avec leur signe, jamais « augmente »
    melange = [f.model_copy(update={"valeur": -1.0 if f.zone == "oriental" else 1.0, "etiquette": "fragile"}) if f.indicateur == "PRtot" and f.unite == "%" else f for f in faits]
    p = resume_de_plusieurs_zones(melange).paragraphes[1]
    assert "augmente" not in p and "|s}}" in p


def test_etiquette_courte_interdite_a_l_agent():
    from src.agents.contrats import Section
    _, faits = vrai_etat(("oriental",))
    s = Section(titre_section="t", paragraphes=["Dans la zone Oriental, en 2081-2100, sous SSP2-4.5, la température augmente de {{F003|v}}."], faits_utilises=[])
    assert any(x.regle == "etiquette" for x in controler_texte({"temperature": s}, faits, 5))


def test_methode_decrit_cette_execution():
    e, _ = vrai_etat(("oriental",), ("pr",))
    texte = " ".join(texte_methode(e))
    assert "cinq modèles" in texte and "IPSL-CM6A-LR (IPSL)" in texte and "15 combinaisons" in texte and "vague de chaleur" not in texte and "jour sec" in texte
    e["choix_methodes"]["pr"]["methode"] = "interpolation"
    assert "Aucune correction n'a été acceptée pour la pluie" in " ".join(texte_methode(e)) and not any("Cannon" in r for r in references(e))
    e["choix_methodes"]["pr"]["methode"] = "BCSD"
    assert any("Wood" in r for r in references(e))


def test_toute_citation_a_sa_reference():
    e, _ = vrai_etat()
    e["brouillon"] = {}
    c = contenu(e)
    corps = " ".join([*c.methode, c.note_sources])
    cites = set(re.findall(r"\(?([A-Z][\w']+) et (?:al\.|Sutton)", corps))
    assert cites == {"Eyring", "O'Neill", "Hersbach", "Hawkins"} and all(any(r.startswith(x) for r in c.references) for x in cites)


@pytest.mark.parametrize("avant, apres", [
    ("Par ailleurs, la pluie diminue de {{F001}}.", "La pluie diminue de {{F001}}."), ("Il est important de noter que la chaleur augmente.", "La chaleur augmente."),
    ("Enfin, les modèles divergent. L'accord des modèles n'est pas une preuve.", "Les modèles divergent."), ("Les scénarios sont des hypothèses : on ne sait pas lequel se réalisera. La pluie baisse.", "La pluie baisse."),
])
def test_formules_toutes_faites_retirees(avant, apres):
    from src.agents.contrats import Section
    assert redacteur._nettoyer(Section(titre_section="x", paragraphes=[avant], faits_utilises=[]), "pluie").paragraphes == [apres]


def test_hausse_annoncee_pour_un_signe_incertain_refusee():
    _, faits = vrai_etat(("souss_massa",))
    f = next(x for x in faits if (x.indicateur, x.periode, x.scenario) == ("RX1", LOIN, "ssp585"))
    faux, juste = "La plus forte pluie en un jour augmente dans le Souss-Massa.", "La hausse de la plus forte pluie en un jour n'est pas établie dans le Souss-Massa."
    assert any("n'est pas établi" in x for x in evaluateur._controler_message(faux, [f], ["souss_massa"], True))
    assert evaluateur._controler_message(juste, [f], ["souss_massa"], True) == []


# --- la forme

def test_six_zones_en_entier(services, tmp_path):  # noqa: F811
    e = ecrire(vrai_etat()[0], services())
    c = contenu(e)
    assert ecarts_du_pdf(creer_pdf(c, tmp_path / "six.pdf", "x"), c) == []
    assert c.titre == "Projections climatiques : six régions du Maroc" and "†" in en_texte(c) + str(c.tableaux)


def test_un_nombre_change_dans_un_tableau_est_vu(services, tmp_path):  # noqa: F811
    e = ecrire(vrai_etat(("oriental",), ("tasmax",))[0], services())
    c = contenu(e)
    chemin = creer_pdf(c, tmp_path / "a.pdf", "x")
    ligne = c.tableaux[0].zones[0][1][0]
    c.tableaux[0].zones[0][1][0] = (ligne[0], "+9,9 [+9,0 ; +9,9]", *ligne[2:])
    assert len(ecarts_du_pdf(chemin, c)) == 1


def test_un_long_tableau_se_coupe_entre_deux_zones(services):  # noqa: F811
    _polices()
    s = _styles()
    t = contenu({**vrai_etat()[0], "brouillon": {}}).tableaux[0]
    debut, fin = _TableauLegende(2, "Légende.", _table_des_valeurs(t, s), s).split(450, 260)
    assert debut.height == 0 and fin.suite and "suite" in fin.titre.text
    lignes = debut.tableau._cellvalues
    assert (len(lignes) - 2) % 5 == 0                                                # deux lignes de tête, puis des zones entières de cinq lignes


def _champs(accord=1.0):
    lat, lon = np.arange(21, 36.01, 0.25), np.arange(-17, -0.99, 0.25)
    vide = xr.DataArray(np.full((len(lat), len(lon)), np.nan), dims=("lat", "lon"), coords={"lat": lat, "lon": lon})
    carte = vide.copy()
    for a, b, c, d in ((29.5, 30.8, -9.8, -8.2), (32.5, 35.0, -3.5, -1.8)):
        carte = carte.where(~((carte.lat >= a) & (carte.lat <= b) & (carte.lon >= c) & (carte.lon <= d)), -30.0)
    noms = {f"{i}|{p}|{s}": carte * (-1 if i != "PRtot" else 1) for i in figures.UNITES for p in (PRES, LOIN) for s in SCENARIOS}
    return xr.Dataset({**noms, **{f"{k}|accord": xr.where(np.isfinite(v), accord, np.nan) for k, v in noms.items()}})


def test_figures_en_noir_blanc_et_une_couleur(monkeypatch, tmp_path):
    e, _ = vrai_etat(("souss_massa", "oriental"))
    monkeypatch.setattr(figures, "champs_medians", lambda *a: _champs())
    planches = figures.dessiner(e, tmp_path)
    assert [x["place"] for x in planches] == ["temperature", "pluie", "incertitude"] and not any("Hachures" in x["legende"] for x in planches)
    teinte = np.array([int(ACCENT[i:i + 2], 16) for i in (1, 3, 5)], float)
    for x in planches:
        rvb = np.asarray(Image.open(tmp_path / x["fichier"]).convert("RGB"), float).reshape(-1, 3)
        colores = rvb[rvb.max(1) - rvb.min(1) > 40]
        assert len(colores) and (colores[:, 0] >= colores[:, 1:].max(1)).all(), "une autre couleur que l'accent"      # rouge dominant, comme l'accent
        assert teinte[0] > teinte[1:].max()


def test_hachures_quand_les_modeles_ne_s_accordent_pas(monkeypatch, tmp_path):
    e, _ = vrai_etat(("souss_massa",), ("pr",))
    tailles = {}
    for accord in (1.0, 0.6):
        monkeypatch.setattr(figures, "champs_medians", lambda *a, accord=accord: _champs(accord))
        x = figures.dessiner(e, tmp_path)[0]
        assert ("Hachures" in x["legende"]) == (accord < 0.8)
        tailles[accord] = int((np.asarray(Image.open(tmp_path / x["fichier"]).convert("L")) < 90).sum())
    assert tailles[0.6] > tailles[1.0] * 1.05                                         # les traits sont vraiment dessinés


def test_un_seul_modele_pas_de_figure_d_intervalle(tmp_path):
    e, faits = vrai_etat(("oriental",))
    seul = [Fait(**{**f.model_dump(), "borne_basse": None, "borne_haute": None, "accord": None, "etiquette": "un_seul_modele"}) for f in faits]
    assert figures._intervalles({**e, "faits": [f.model_dump() for f in seul]}, tmp_path / "i.png") is None


def test_l_annexe_tient_sur_une_ligne_par_resultat():
    from reportlab.pdfbase.pdfmetrics import stringWidth

    from src.rapport.pdf import LARGEUR, LARGEURS_ANNEXE
    _polices()
    assert sum(LARGEURS_ANNEXE) == pytest.approx(1)
    for ligne in contenu({**vrai_etat()[0], "brouillon": {}}).annexe:
        for texte, part in zip(ligne, LARGEURS_ANNEXE, strict=True):
            assert stringWidth(texte, "Texte", 7.9) < part * LARGEUR - 3, texte


@pytest.mark.parametrize("validation", ["", "Validé le 26/12/2026 à 14:06 par Amina"])
def test_bas_de_page_execution_et_numero_seulement(services, tmp_path, validation):  # noqa: F811
    from pypdf import PdfReader
    c = contenu(ecrire(vrai_etat(("oriental", "souss_massa"))[0], services()))
    chemin = creer_pdf(c, tmp_path / "p.pdf", "2026_ab", validation)
    pages = [p.extract_text() for p in PdfReader(chemin).pages]
    assert len(pages) > 2 and all("Exécution 2026_ab" in t and f"Page {i}" in t for i, t in enumerate(pages, 1))
    assert (validation or "Brouillon, non validé") in pages[0]                       # le statut est écrit une fois, sous le titre
    assert not any("Validé le" in t or "Brouillon" in t for t in pages[1:])
    assert ecarts_du_pdf(chemin, c) == []

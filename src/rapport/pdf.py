"""Le PDF : une note scientifique sobre. Noir, blanc, une couleur d'accent. Aucun nombre n'est créé ici, tout vient de `assemblage.contenu`."""
from __future__ import annotations

import datetime
import io
import os
import re
from pathlib import Path
from xml.sax.saxutils import escape

from PIL import Image as Photo
from reportlab.graphics.shapes import Drawing, Rect
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Flowable, Frame, HRFlowable, Image, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle

from src.periodes import en_liste
from src.rapport.assemblage import ENTETES_CORRECTIONS, ENTETES_SOURCES, Contenu, Tableau
from src.rapport.style import ACCENT, GRIS, NOIR, POLICES, dossier_polices
from src.rapport.trous import TITRES

MARGE = 2.5 * cm
LARGEUR = A4[0] - 2 * MARGE
LARGEURS_ANNEXE = [0.054, 0.172, 0.244, 0.098, 0.096, 0.27, 0.066]
PIED = re.compile(r"Exécution \S+(?:\s+Page \d+)?|Page \d+")        # le bas de page, ignoré quand on relit le PDF
BROUILLON = "Brouillon, non validé"
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
DONNEES = ("Ce document contient des informations modifiées du service Copernicus Climate Change (2026). Ni la Commission européenne ni l'ECMWF ne sont responsables de l'usage qui en est fait. "
           "Simulations CMIP6 : Programme mondial de recherche sur le climat (WCRP), copie publique Pangeo. Trait de côte : Natural Earth.")
_ACCENT, _GRIS, _NOIR = colors.HexColor(ACCENT), colors.HexColor(GRIS), colors.HexColor(NOIR)
_GRIS_BARRE = [colors.HexColor(x) for x in ("#3a3a3a", "#787878", "#aeaeae", "#dcdcdc")]


# ---------------------------------------------------------------- texte et polices

def _polices() -> None:
    if "Texte" in pdfmetrics.getRegisteredFontNames():
        return
    for nom, fichier in POLICES.items():
        pdfmetrics.registerFont(TTFont(nom, str(dossier_polices() / fichier)))
    pdfmetrics.registerFontFamily("Texte", normal="Texte", bold="Texte-Gras", italic="Texte-Italique", boldItalic="Texte-GrasItalique")


def _texte(x: str, italiques: bool = False) -> str:
    """Protège les signes < et &. Un caractère absent de la police principale passe dans la police de secours."""
    propre = escape(x)
    if italiques:
        propre = propre.replace("&lt;i&gt;", "<i>").replace("&lt;/i&gt;", "</i>")
    connus = pdfmetrics.getFont("Texte").face.charToGlyph
    return re.sub(r"[^\x00-\x7f]+", lambda m: "".join(c if ord(c) in connus else f'<font name="Secours">{c}</font>' for c in m[0]), propre)


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("corps", fontName="Texte", fontSize=10.8, leading=14.6, textColor=_NOIR, alignment=TA_JUSTIFY, spaceAfter=6, allowWidows=0, allowOrphans=0)

    def style(nom: str, **autres) -> ParagraphStyle:
        return ParagraphStyle(nom, parent=base, **autres)
    return {
        "corps": base,
        "titre": style("titre", fontName="Texte-Gras", fontSize=17, leading=21, alignment=TA_LEFT, spaceAfter=3),
        "sous_titre": style("sous_titre", fontSize=11.5, leading=15, alignment=TA_LEFT, spaceAfter=7),
        "meta": style("meta", fontSize=9.4, leading=12.6, alignment=TA_LEFT, spaceAfter=2),
        "resume": style("resume", fontSize=10.2, leading=13.6, leftIndent=0.8 * cm, rightIndent=0.8 * cm, spaceAfter=4),
        "titre_resume": style("titre_resume", fontName="Texte-Gras", fontSize=10.2, alignment=TA_CENTER, spaceBefore=8, spaceAfter=4, keepWithNext=1),
        "h1": style("h1", fontName="Texte-Gras", fontSize=12.6, leading=16, alignment=TA_LEFT, spaceBefore=13, spaceAfter=5, keepWithNext=1),
        "liste": style("liste", leftIndent=0.55 * cm, bulletIndent=0.1 * cm, spaceAfter=3),
        "legende": style("legende", fontSize=9.2, leading=11.8, spaceBefore=3, spaceAfter=4),
        "note": style("note", fontSize=8.6, leading=11, spaceBefore=3, spaceAfter=10),
        "reference": style("reference", fontSize=9.6, leading=12.4, leftIndent=0.6 * cm, firstLineIndent=-0.6 * cm, spaceAfter=3),
        "case": style("case", fontSize=8.8, leading=11, alignment=TA_CENTER, spaceAfter=0),
        "case_g": style("case_g", fontSize=8.8, leading=11, alignment=TA_LEFT, spaceAfter=0),
        "zone": style("zone", fontName="Texte-Italique", fontSize=8.9, leading=11, alignment=TA_LEFT, spaceAfter=0),
        "petit": style("petit", fontSize=7.9, leading=9.3, alignment=TA_LEFT, spaceAfter=0),
    }


# ---------------------------------------------------------------- tableaux : trois filets horizontaux, aucun fond

_FILETS = [("LINEABOVE", (0, 0), (-1, 0), 0.9, _NOIR), ("LINEBELOW", (0, -1), (-1, -1), 0.9, _NOIR), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
           ("TOPPADDING", (0, 0), (-1, -1), 1.8), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4), ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)]


def _table(lignes: list[list], largeurs: list[float], tetes: int = 1, filets: list = ()) -> Table:
    t = Table(lignes, colWidths=[LARGEUR * x for x in largeurs], repeatRows=tetes, hAlign="LEFT")
    t.setStyle(TableStyle([*_FILETS, ("LINEBELOW", (0, tetes - 1), (-1, tetes - 1), 0.5, _NOIR), *filets]))
    return t


class _TableauLegende(Flowable):
    """Une légende et son tableau. Il peut passer d'une page à l'autre entre deux zones, avec « suite » sur la deuxième page."""

    def __init__(self, numero: int, legende: str, tableau: Table, s: dict, suite: bool = False) -> None:
        super().__init__()
        self.numero, self.legende, self.tableau, self.s, self.suite = numero, legende, tableau, s, suite
        self.titre = Paragraph(f"<b>Tableau {numero}{', suite' if suite else ''}.</b>" + ("" if suite else f" {_texte(legende)}"), s["legende"])

    def wrap(self, largeur: float, hauteur: float) -> tuple[float, float]:
        self.h_titre = self.titre.wrap(largeur, hauteur)[1] + 4
        l, h = self.tableau.wrap(largeur, hauteur)
        self.width, self.height = largeur, self.h_titre + h
        return self.width, self.height

    def split(self, largeur: float, hauteur: float) -> list[Flowable]:
        self.wrap(largeur, hauteur)
        morceaux = self.tableau.split(largeur, hauteur - self.h_titre)
        if len(morceaux) != 2:
            return []
        return [_TableauLegende(self.numero, self.legende, morceaux[0], self.s, self.suite), _TableauLegende(self.numero, self.legende, morceaux[1], self.s, True)]

    def draw(self) -> None:
        self.tableau.drawOn(self.canv, 0, 0)
        self.titre.drawOn(self.canv, 0, self.height - self.h_titre + 4)


def _table_des_valeurs(t: Tableau, s: dict) -> Table:
    """Une ligne par indicateur, les zones en italique, les périodes au-dessus des scénarios."""
    n = len(t.colonnes)
    haut, bas, filets = [""], [""], []
    for i, (periode, scenario) in enumerate(t.colonnes, 1):
        premiere = i == 1 or t.colonnes[i - 2][0] != periode
        haut.append(Paragraph(periode, s["case"]) if premiere else "")
        bas.append(Paragraph(scenario, s["case"]))
        if premiere:
            fin = max(j for j, (p, _) in enumerate(t.colonnes, 1) if p == periode)
            filets += [("SPAN", (i, 0), (fin, 0)), ("LINEBELOW", (i, 0), (fin, 0), 0.3, _NOIR)]
    lignes = [haut, bas]
    for zone, siennes in t.zones:
        if len(t.zones) > 1:
            filets += [("SPAN", (0, len(lignes)), (-1, len(lignes))), ("TOPPADDING", (0, len(lignes)), (-1, len(lignes)), 4 if len(lignes) > 2 else 2)]
            filets.append(("NOSPLIT", (0, len(lignes)), (-1, len(lignes) + len(siennes))))          # une zone n'est jamais coupée en deux
            lignes.append([Paragraph(_texte(zone), s["zone"]), *[""] * n])
        lignes += [[Paragraph(_texte(x[0]), s["case_g"]), *(Paragraph(_texte(v), s["case"]) for v in x[1:])] for x in siennes]
    premiere_colonne = 0.32 if n > 2 else 0.42
    colonne = min((1 - premiere_colonne) / n, 0.24)
    return _table(lignes, [premiere_colonne, *[colonne] * n], 2, filets)


def _barre(parts: tuple[str, ...], principale: int) -> Drawing:
    """Les quatre parts bout à bout, dans l'ordre des colonnes. La plus grande est en couleur."""
    largeur, hauteur = 0.2 * LARGEUR, 7
    d, x = Drawing(largeur, hauteur), 0.0
    for i, p in enumerate(parts):
        l = largeur * int(re.sub(r"\D", "", p)) / 100
        d.add(Rect(x, 0, l, hauteur, fillColor=_ACCENT if i == principale else _GRIS_BARRE[i], strokeColor=colors.white, strokeWidth=0.5))
        x += l
    return d


def _table_des_sources(c: Contenu, s: dict) -> Table:
    tetes = [Paragraph(_texte(x), s["case_g" if i == 0 else "case"]) for i, x in enumerate([*ENTETES_SOURCES[:-1], ""])]
    lignes = [tetes]
    for x in c.sources:
        parts = x[2:6]
        principale = max(range(4), key=lambda i: int(re.sub(r"\D", "", parts[i])))
        cases = [Paragraph(f'<font color="{ACCENT}"><b>{_texte(p)}</b></font>' if i == principale else _texte(p), s["case"]) for i, p in enumerate(parts)]
        lignes.append([Paragraph(_texte(x[0]), s["case_g"]), Paragraph(x[1], s["case"]), *cases, _barre(parts, principale)])
    return _table(lignes, [0.16, 0.14, 0.11, 0.12, 0.11, 0.15, 0.21])


# ---------------------------------------------------------------- le document

class _Compteur:
    """Numérote les sections, les figures et les tableaux dans l'ordre où ils apparaissent."""

    def __init__(self) -> None:
        self.valeurs = {"section": 0, "figure": 0, "tableau": 0}

    def __call__(self, quoi: str) -> int:
        self.valeurs[quoi] += 1
        return self.valeurs[quoi]


def _figure(chemin: Path, numero: int, legende: str, s: dict) -> Flowable:
    with Photo.open(chemin) as photo:
        l, h = photo.size
        resolution = photo.info.get("dpi", (220, 220))[0]
    largeur = min(LARGEUR, l / resolution * 72)
    image = Image(str(chemin), width=largeur, height=largeur * h / l)
    image.hAlign = "CENTER"
    return KeepTogether([Spacer(1, 4), image, Paragraph(f"<b>Figure {numero}.</b> {_texte(legende)}", s["legende"]), Spacer(1, 6)])


def _legende_tableau(numero: int, texte: str, s: dict) -> Paragraph:
    return Paragraph(f"<b>Tableau {numero}.</b> {_texte(texte)}", ParagraphStyle("lt", parent=s["legende"], keepWithNext=1, spaceBefore=6))


def _date() -> str:
    j = datetime.date.today()
    return f"{j.day}{'er' if j.day == 1 else ''} {MOIS[j.month - 1]} {j.year}"


def _corps(c: Contenu, statut: str, valide: bool, cartes: list[dict], tableau_d_abord: tuple[str, ...]) -> list:
    """Tout le contenu, dans l'ordre. `tableau_d_abord` : sections où le tableau passe avant la figure."""
    s, n = _styles(), _Compteur()

    def h1(titre: str) -> Paragraph:
        return Paragraph(f"{n('section')}&nbsp;&nbsp;&nbsp;{_texte(titre)}", s["h1"])

    def corps_de(paragraphes: list[str], style: str = "corps") -> list[Paragraph]:
        return [Paragraph(_texte(p), s[style]) for p in paragraphes]

    def liste(lignes: list[str]) -> list[Paragraph]:
        return [Paragraph(_texte(x), s["liste"], bulletText="–") for x in lignes]

    def figures(place: str) -> list[Flowable]:
        return [_figure(x["chemin"], n("figure"), x["legende"], s) for x in cartes if x["place"] == place]

    sections = dict(c.sections)
    couleur = NOIR if valide else ACCENT
    corps: list = [Paragraph(_texte(c.titre), s["titre"]), Paragraph(_texte(c.sous_titre), s["sous_titre"]), HRFlowable(width="100%", thickness=0.9, color=_NOIR, spaceBefore=0, spaceAfter=6),
                   Paragraph(f"<i>Question posée :</i> {_texte(c.demande)}", s["meta"]), Paragraph(f'{"" if valide else _date() + ". "}<font color="{couleur}">{_texte(statut)}.</font>', s["meta"])]
    if TITRES["resume"] in sections:
        corps += [Paragraph(TITRES["resume"], s["titre_resume"]), *corps_de(sections[TITRES["resume"]], "resume")]

    corps += [h1("Données et méthode"), *corps_de(c.methode)]
    corps += [KeepTogether([_legende_tableau(n("tableau"), "Méthode de correction retenue. Note : 1 = parfaite, 0 = pas mieux qu'une interpolation.", s),
                            _table([[Paragraph(_texte(x), s["case_g"]) for x in ENTETES_CORRECTIONS], *([Paragraph(_texte(x), s["case_g"]) for x in ligne] for ligne in c.corrections)],
                                   [0.2, 0.16, 0.18, 0.46])]), Spacer(1, 8)]
    if c.hypotheses:
        corps += corps_de([f"Choix faits pour répondre à la question. {' '.join(c.hypotheses)}"])

    def tableaux_de(variable: str | None) -> list[Flowable]:
        """Les tableaux d'une variable. S'il y en a plusieurs, chaque légende dit ses périodes."""
        siens, sortie = [t for t in c.tableaux if t.variable == variable], []
        for t in siens:
            quoi = "Température" if variable == "tasmax" else "Précipitations"
            if len(siens) > 1:
                quoi += f", {en_liste(list(dict.fromkeys(p for p, _ in t.colonnes)))}"
            crochets = f" Entre crochets : {c.intervalle}." if "[" in str(t.zones) else ""
            croix = " † Moins de 80 % des modèles ont le même signe." if "†" in str(t.zones) else ""
            sortie += [Spacer(1, 4), _TableauLegende(n("tableau"), f"{quoi}, changement par rapport à 1981-2014, médiane des modèles.{crochets}{croix}", _table_des_valeurs(t, s), s), Spacer(1, 10)]
        return sortie

    for place, variable in (("temperature", "tasmax"), ("pluie", "pr"), ("incertitude", None)):
        if TITRES[place] not in sections:
            continue
        corps += [h1(TITRES[place]), *corps_de(sections[TITRES[place]])]
        if variable is None and c.sources:
            corps.append(KeepTogether([_legende_tableau(n("tableau"), "Origine des différences entre les résultats, en % de la variance. En couleur : la source principale.", s), _table_des_sources(c, s), Paragraph(_texte(c.note_sources), s["note"])]))
        if table := tableaux_de(variable):
            corps += [*table, *figures(place)] if place in tableau_d_abord else [*figures(place), *table]
        else:
            corps += figures(place)

    corps += [h1("Limites"), *liste(c.limites)]
    for titre, lignes in (("Avertissements produits pendant l'exécution :", c.alertes), ("Défauts connus du texte :", c.erreurs)):
        if lignes:
            corps += [Spacer(1, 4), Paragraph(titre, ParagraphStyle("intro", parent=s["corps"], keepWithNext=1)), *liste(lignes)]
    corps += [Paragraph("Références", s["h1"]), *(Paragraph(_texte(x, italiques=True), s["reference"]) for x in c.references), Spacer(1, 4), Paragraph(_texte(DONNEES), s["note"])]
    tetes = ["Id", "Zone", "Indicateur", "Période", "Scénario", "Changement", "Accord"]
    corps += [CondPageBreak(6 * cm), Paragraph("Annexe. Tous les résultats", s["h1"]),
              Paragraph(_texte(f"Médiane des modèles ; entre parenthèses, {c.intervalle}. Accord : nombre de modèles de même signe que la médiane."), s["legende"]),
              _table([[Paragraph(x, s["petit"]) for x in tetes], *([Paragraph(_texte(x), s["petit"]) for x in ligne] for ligne in c.annexe)], LARGEURS_ANNEXE,
                     filets=[("LEFTPADDING", (0, 0), (-1, -1), 1.5), ("RIGHTPADDING", (0, 0), (-1, -1), 1.5), ("TOPPADDING", (0, 1), (-1, -1), 0.1), ("BOTTOMPADDING", (0, 1), (-1, -1), 0.6)])]

    return corps


def _composer(corps: list, cible, c: Contenu, pied) -> int:
    """Écrit le document et renvoie le nombre de pages."""
    cadre = Frame(MARGE, 2.1 * cm, LARGEUR, A4[1] - 4.3 * cm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)      # tableaux et texte ont la même largeur
    doc = BaseDocTemplate(cible, pagesize=A4, pageTemplates=[PageTemplate(frames=[cadre], onPage=pied)], title=c.titre,
                          author="Projections climatiques régionales, Maroc", subject=c.demande[:200], lang="fr-FR")
    doc.build(corps)
    return doc.page


def creer_pdf(c: Contenu, sortie: Path, identifiant: str, validation: str = "", cartes: list[dict] = ()) -> Path:
    """`validation` vide : brouillon. Sinon « Validé le … par … ». `cartes` : [{chemin, legende, place}].

    Quatre ordres sont essayés (figure ou tableau d'abord) : le plus court gagne, il laisse le moins de blanc.
    L'écriture est atomique : jamais un PDF à moitié écrit.
    """
    _polices()
    statut = validation or BROUILLON

    def pied(toile, doc) -> None:
        toile.saveState()
        toile.setFont("Texte", 8.2)
        toile.setFillColor(_GRIS)
        toile.drawString(MARGE, 1.35 * cm, f"Exécution {identifiant}")
        toile.drawRightString(A4[0] - MARGE, 1.35 * cm, f"Page {doc.page}")
        toile.restoreState()

    sortie.parent.mkdir(parents=True, exist_ok=True)
    provisoire = sortie.with_suffix(f".{os.getpid()}.tmp")
    try:
        ordres = [(), ("temperature",), ("pluie",), ("temperature", "pluie")] if cartes else [()]
        essais = [_composer(_corps(c, statut, bool(validation), cartes, o), io.BytesIO(), c, pied) for o in ordres] if len(ordres) > 1 else [0]
        meilleur = ordres[essais.index(min(essais))]
        _composer(_corps(c, statut, bool(validation), cartes, meilleur), str(provisoire), c, pied)
        os.replace(provisoire, sortie)
    finally:
        provisoire.unlink(missing_ok=True)
    return sortie


# ---------------------------------------------------------------- relire le PDF

def _plat(texte: str) -> str:
    """Sans aucun espace : les retours à la ligne du PDF ne comptent pas."""
    return "".join(texte.split())


def ecarts_du_pdf(chemin: Path, c: Contenu) -> list[str]:
    """Relit le PDF et cherche ce qui manque ou a changé. Liste vide : le PDF dit exactement ce que le système a produit."""
    from pypdf import PdfReader

    pages = [p.extract_text() for p in PdfReader(chemin).pages]
    texte = _plat("".join("\n".join(li for li in p.splitlines() if not PIED.fullmatch(li.strip())) for p in pages))
    attendus = [("titre", c.titre), ("demande", c.demande), *((f"section {t}", p) for t, ps in c.sections for p in ps), *(("méthode", x) for x in c.methode), *(("limite", x) for x in c.limites),
                *((f"correction {x[0]}", "".join(x)) for x in c.corrections), *((f"sources, {x[0]} {x[1]}", "".join(x[:6])) for x in c.sources), *([("note des sources", c.note_sources)] if c.sources else []),
                *((f"tableau, {zone}, {x[0]}", "".join(x)) for t in c.tableaux for zone, lignes in t.zones for x in lignes), *((f"fait {ligne[0]}", ligne[5]) for ligne in c.annexe)]
    return [f"{quoi} absent du PDF : {x[:80]}" for quoi, x in attendus if _plat(x) not in texte]

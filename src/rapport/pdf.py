"""Le PDF : mise en page seulement. Aucun nombre n'est créé ici, tout vient de `assemblage.contenu`."""
from __future__ import annotations

import os
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
from PIL import Image as Photo
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from src.rapport.assemblage import ENTETES_SOURCES, Contenu
from src.rapport.trous import TITRES

ENCRE, GRIS, FILET, ACCENT = colors.HexColor("#1d2733"), colors.HexColor("#5b6672"), colors.HexColor("#d3d9df"), colors.HexColor("#1f5f8b")
ORANGE, VERT = colors.HexColor("#b45309"), colors.HexColor("#1b7a4b")
LARGEUR = A4[0] - 4 * cm
SOURCES = ("Contient des informations modifiées du service Copernicus Climate Change (2026). Ni la Commission européenne ni l'ECMWF ne sont responsables "
           "de l'usage qui en est fait. Simulations CMIP6 : Programme mondial de recherche sur le climat (WCRP), copie publique Pangeo. "
           "Trait de côte : Natural Earth.")


def _polices() -> None:
    """DejaVu Sans, livrée avec matplotlib : tous les accents, et le vrai signe moins, sans rien installer."""
    if "Texte" in pdfmetrics.getRegisteredFontNames():
        return
    dossier = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    pdfmetrics.registerFont(TTFont("Texte", str(dossier / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("Texte-Gras", str(dossier / "DejaVuSans-Bold.ttf")))
    pdfmetrics.registerFontFamily("Texte", normal="Texte", bold="Texte-Gras", italic="Texte", boldItalic="Texte-Gras")


def _styles() -> dict[str, ParagraphStyle]:
    base = ParagraphStyle("corps", fontName="Texte", fontSize=9.6, leading=14.6, textColor=ENCRE, spaceAfter=6)
    return {
        "corps": base,
        "titre": ParagraphStyle("titre", parent=base, fontName="Texte-Gras", fontSize=19, leading=24, spaceAfter=4),
        "h2": ParagraphStyle("h2", parent=base, fontName="Texte-Gras", fontSize=12.5, leading=17, textColor=ACCENT, spaceBefore=12, spaceAfter=5, keepWithNext=1),
        "h3": ParagraphStyle("h3", parent=base, fontName="Texte-Gras", fontSize=9.6, leading=13, spaceBefore=6, spaceAfter=3, keepWithNext=1),
        "petit": ParagraphStyle("petit", parent=base, fontSize=7.6, leading=10.6, textColor=GRIS, spaceAfter=4),
        "case": ParagraphStyle("case", parent=base, fontSize=7.4, leading=9.6, spaceAfter=0),
        "tete": ParagraphStyle("tete", parent=base, fontName="Texte-Gras", fontSize=7.4, leading=9.6, spaceAfter=0),
        "bandeau": ParagraphStyle("bandeau", parent=base, fontName="Texte-Gras", fontSize=10, leading=14, textColor=colors.white, alignment=TA_CENTER, spaceAfter=0),
        "puce": ParagraphStyle("puce", parent=base, leftIndent=11, bulletIndent=1, spaceAfter=3),
    }


def _tableau(entetes: list[str], lignes: list[tuple[str, ...]], largeurs: list[float], s: dict) -> Table:
    donnees = [[Paragraph(escape(x), s["tete"]) for x in entetes], *([Paragraph(escape(x), s["case"]) for x in ligne] for ligne in lignes)]
    t = Table(donnees, colWidths=[LARGEUR * x for x in largeurs], repeatRows=1)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f5")), ("LINEBELOW", (0, 0), (-1, -1), 0.4, FILET), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3), ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]))
    return t


def _bandeau(texte: str, couleur, s: dict) -> Table:
    t = Table([[Paragraph(escape(texte), s["bandeau"])]], colWidths=[LARGEUR])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), couleur), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    return t


def creer_pdf(c: Contenu, sortie: Path, identifiant: str, validation: str = "", cartes: list[tuple[Path, str]] = ()) -> Path:
    """`validation` vide : brouillon. Sinon « Validé le … par … ». L'écriture est atomique : jamais un PDF à moitié écrit."""
    _polices()
    s = _styles()
    statut = validation or "BROUILLON, NON VALIDÉ"

    def puces(lignes: list[str]) -> list[Paragraph]:
        return [Paragraph(escape(x), s["puce"], bulletText="•") for x in lignes]

    corps = [_bandeau(statut, VERT if validation else ORANGE, s), Spacer(1, 12), Paragraph("Rapport climatique régional, Maroc", s["titre"]),
             Paragraph(f"<b>Demande :</b> {escape(c.demande)}", s["corps"]), Paragraph(f"<b>Zones :</b> {escape(', '.join(c.zones))}", s["corps"])]
    for i, (titre, paragraphes) in enumerate(c.sections):
        corps += [Paragraph(escape(titre), s["h2"]), *(Paragraph(escape(p), s["corps"]) for p in paragraphes)]
        if i == 0:                                       # après le résumé : les cartes, puis les nombres principaux
            for chemin, legende in cartes:
                with Photo.open(chemin) as photo:
                    l, h = photo.size
                corps.append(KeepTogether([Spacer(1, 4), Image(str(chemin), width=LARGEUR, height=LARGEUR * h / l), Paragraph(escape(legende), s["petit"])]))
            corps.append(Paragraph("Les changements par zone", s["h2"]))
            corps.append(Paragraph("Comparé à 1981-2014. Les intervalles et l'accord des modèles sont dans l'annexe.", s["petit"]))
            corps += [Paragraph(escape(x), s["petit"]) for x in c.definitions]
            n = len(c.entetes_tableaux) - 1
            for zone, lignes in c.tableaux:
                corps.append(KeepTogether([Paragraph(escape(zone), s["h3"]), _tableau(c.entetes_tableaux, lignes, [0.36, *[0.64 / n] * n], s)]))
        if titre == TITRES["incertitude"] and c.sources:
            corps.append(KeepTogether([Paragraph("D'où viennent les différences entre les résultats", s["h3"]),
                                       _tableau(ENTETES_SOURCES, c.sources, [0.15, 0.13, 0.11, 0.12, 0.11, 0.17, 0.21], s), Spacer(1, 4), Paragraph(escape(c.note_sources), s["petit"])]))
    corps += [Paragraph("Modèles et corrections", s["h2"]), Paragraph(f"Modèles mondiaux : {escape(', '.join(c.modeles))}.", s["corps"]), *puces(c.methodes)]
    corps += [Paragraph("Limites", s["h2"]), *puces(c.limites)]
    for titre, liste in (("Hypothèses faites pour répondre", c.hypotheses), ("Alertes", c.alertes), ("Défauts connus du texte", c.erreurs)):
        if liste:
            corps += [Paragraph(titre, s["h2"]), *puces(liste)]
    corps += [Paragraph("Sources", s["h2"]), Paragraph(escape(SOURCES), s["petit"]), PageBreak(), Paragraph("Annexe : tous les faits", s["h2"]),
              Paragraph(f"Valeur : médiane des modèles. Entre parenthèses : {escape(c.intervalle)}. Accord : nombre de modèles qui vont dans le même sens.", s["petit"]),
              _tableau(["Id", "Zone", "Indicateur", "Période", "Scénario", "Changement", "Accord"], c.annexe, [0.07, 0.17, 0.22, 0.11, 0.11, 0.24, 0.08], s)]

    def pied(toile, doc) -> None:
        toile.saveState()
        toile.setFont("Texte", 7)
        toile.setFillColor(GRIS)
        toile.drawString(2 * cm, 1.1 * cm, f"{statut} | Exécution {identifiant}")
        toile.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {doc.page}")
        toile.restoreState()

    sortie.parent.mkdir(parents=True, exist_ok=True)
    provisoire = sortie.with_suffix(f".{os.getpid()}.tmp")
    try:
        SimpleDocTemplate(str(provisoire), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.7 * cm, bottomMargin=1.9 * cm, title="Rapport climatique régional, Maroc",
                          author="Agent de modélisation climatique régionale", subject=c.demande[:200], lang="fr-FR").build(corps, onFirstPage=pied, onLaterPages=pied)
        os.replace(provisoire, sortie)
    finally:
        provisoire.unlink(missing_ok=True)
    return sortie


def _plat(texte: str) -> str:
    """Sans aucun espace : les retours à la ligne du PDF ne comptent pas."""
    return "".join(texte.split())


def ecarts_du_pdf(chemin: Path, c: Contenu) -> list[str]:
    """Relit le PDF et cherche ce qui manque ou a changé. Liste vide : le PDF dit exactement ce que le système a produit."""
    from pypdf import PdfReader

    pages = [p.extract_text() for p in PdfReader(chemin).pages]
    texte = _plat("".join("\n".join(li for li in p.splitlines() if "| Exécution " not in li and not li.startswith("Page ")) for p in pages))
    attendus = [("demande", c.demande), *((f"section {t}", p) for t, ps in c.sections for p in ps), *(("limite", x) for x in c.limites),
                *(("méthode", x) for x in c.methodes), *((f"sources, {x[0]} {x[1]}", "".join(x)) for x in c.sources), *([("note des sources", c.note_sources)] if c.sources else []),
                *((f"fait {ligne[0]}", ligne[5]) for ligne in c.annexe)]
    return [f"{quoi} absent du PDF : {x[:80]}" for quoi, x in attendus if _plat(x) not in texte]

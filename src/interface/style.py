"""L'apparence de la page : celle du rapport PDF. Noir, blanc, une couleur d'accent, police STIX.

Les couleurs de base et la police sont dans .streamlit/config.toml ; le reste est ici.
"""
from __future__ import annotations

import io
import re
from html import escape

import streamlit as st
from matplotlib.patches import PathPatch, Rectangle

from src.config import boite_attendue, charger_config
from src.rapport.cartes import trace_terre
from src.rapport.style import ACCENT, GRIS, GRIS_CLAIR, NOIR, nouvelle_figure, style_figure

CSS = f"""
<style>
.block-container {{ max-width: 76rem; padding: 2.4rem 2rem 4rem; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stHtml"] a {{ color: {ACCENT}; }}
.enseigne {{ font-size: 1rem; color: {GRIS}; margin: 0; }}
.question {{ font-size: 2.1rem; line-height: 1.2; font-weight: 700; margin: .1rem 0 .5rem; max-width: 24em; text-wrap: balance; }}
.chapeau {{ font-size: 1.15rem; line-height: 1.5; max-width: 34em; margin: 0; }}
.situation {{ font-size: 1.15rem; margin: 0; padding: .55rem 0; border-top: 1.5px solid {NOIR}; border-bottom: .5px solid {NOIR}; display: flex; flex-wrap: wrap; gap: .1rem 2.2rem; }}
.situation strong {{ color: {ACCENT}; }}
.situation span {{ color: {GRIS}; }}
h2.titre {{ font-size: 1.35rem; font-weight: 700; margin: 1.4rem 0 .35rem; padding: 0; }}
h3.titre {{ font-size: 1.1rem; font-weight: 700; margin: 1rem 0 .25rem; padding: 0; }}
table.t {{ border-collapse: collapse; width: 100%; font-size: 1rem; line-height: 1.35; border-top: 1.5px solid {NOIR}; border-bottom: 1.5px solid {NOIR}; }}
table.t th {{ font-weight: 400; color: {GRIS}; text-align: left; border: 0; border-bottom: .5px solid {NOIR}; padding: .3rem .8rem .3rem 0; vertical-align: bottom; }}
table.t td {{ border: 0; padding: .32rem .8rem .32rem 0; vertical-align: top; }}
table.t th:last-child, table.t td:last-child {{ padding-right: 0; }}
table.t .n {{ text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }}
table.t tr.choisi td {{ font-weight: 700; color: {ACCENT}; }}
table.suivi {{ border-bottom: 0; }}
table.suivi td {{ border-bottom: .5px solid {GRIS_CLAIR}; padding-top: .42rem; padding-bottom: .42rem; }}
table.suivi td.h {{ width: 4.2rem; color: {GRIS}; text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }}
table.suivi td.a {{ width: 11rem; font-weight: 700; }}
table.suivi small {{ display: block; font-size: .92rem; font-weight: 400; color: {GRIS}; }}
table.suivi tr.actuel td {{ border-top: 1.5px solid {ACCENT}; border-bottom: 1.5px solid {ACCENT}; color: {ACCENT}; }}
table.suivi tr.actuel small {{ color: {ACCENT}; }}
table.suivi tr.retour td.a, table.suivi tr.echec td.a {{ color: {ACCENT}; }}
table.suivi tr.futur td, table.suivi tr.futur td.a {{ color: #767676; font-weight: 400; }}
.valeur {{ font-size: 1.9rem; line-height: 1.25; font-weight: 700; color: {ACCENT}; margin: 0 0 .2rem; }}
.corps {{ font-size: 1.12rem; line-height: 1.5; max-width: 42em; margin: 0 0 .7rem; }}
h2.grand {{ font-size: 1.6rem; margin-top: 0; }}
table.t tr.groupe td {{ font-weight: 700; padding-top: .7rem; }}
.large {{ overflow-x: auto; }}
.large table.t {{ font-size: .9rem; }}
.large table.t th, .large table.t td {{ padding-right: .55rem; }}
table.t:not(.suivi) td:first-child {{ white-space: nowrap; }}
.large table.t td:first-child {{ white-space: normal; }}
.parts {{ display: flex; height: 1.5rem; gap: 2px; margin: .4rem 0; }}
.parts span {{ display: block; }}
ul.parts-legende {{ list-style: none; display: flex; flex-wrap: wrap; gap: .1rem 1.4rem; padding: 0; margin: 0; font-size: 1rem; }}
ul.parts-legende li {{ margin: 0; }}
ul.parts-legende i {{ display: inline-block; width: .8em; height: .8em; margin-right: .4em; border: .5px solid {NOIR}; }}
[data-testid="stTab"] p, [data-testid="stRadio"] label p, [data-testid="stExpander"] summary p {{ font-size: 1.1rem !important; }}
[data-testid="stSelectbox"] [data-baseweb="select"] *, [data-testid="stSelectbox"] input, .stTextArea textarea {{ font-size: 1.05rem !important; }}
table.etudes {{ table-layout: fixed; }}
table.etudes th:nth-child(1) {{ width: 11rem; }}
table.etudes th:nth-child(3) {{ width: 10rem; }}
table.etudes th:nth-child(4) {{ width: 12rem; }}
.nb {{ white-space: nowrap; }}
[data-testid="stWidgetLabel"] p, [data-testid="stCheckbox"] p, [data-testid="stBaseButton-primaryFormSubmit"] p, [data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-secondary"] p, [data-testid="stBaseButton-secondaryFormSubmit"] p, [data-testid="stBaseButton-tertiary"] p, .stTextInput input {{ font-size: 1.08rem !important; }}
[data-testid="stBaseButton-tertiary"] p {{ text-decoration: underline; text-decoration-color: {ACCENT}; text-underline-offset: .22em; text-align: left; }}
[data-testid="stBaseButton-tertiary"] {{ padding-top: .15rem; padding-bottom: .15rem; min-height: 0; }}
table.plan {{ border: 0; font-size: 1.05rem; line-height: 1.4; }}
table.plan td {{ padding: .12rem .8rem .12rem 0; }}
table.plan td:first-child {{ color: {GRIS}; width: 7.5rem; }}
.note {{ font-size: 1rem; line-height: 1.45; color: {GRIS}; margin: .35rem 0 0; }}
.avis {{ border-left: 3px solid {ACCENT}; padding: .15rem 0 .15rem .9rem; margin: .3rem 0; font-size: 1.1rem; line-height: 1.45; max-width: 44em; }}
@media (max-width: 640px) {{ .question {{ font-size: 1.6rem; }} table.suivi td.a {{ width: 8rem; }} .block-container {{ padding: 1.6rem 1rem 3rem; }} }}
</style>
"""


def appliquer() -> None:
    st.html(CSS)


def texte(brut: object) -> str:
    """Texte sûr pour la page. « 2081-2100 » et « MPI-ESM1-2-HR » ne se coupent pas en fin de ligne."""
    return re.sub(r"\b(\d{4}-\d{4}|[A-Z][\w]*(?:-\w+)*-\d[\w.-]*\w)", r'<span class="nb">\1</span>', escape(str(brut)))


def bloc(html: str) -> None:
    st.html(html)


def titre(libelle: str, niveau: int = 2) -> str:
    return f'<h{niveau} class="titre">{escape(libelle)}</h{niveau}>'


def avis(message: str) -> str:
    return f'<p class="avis">{texte(message)}</p>'


def tableau(entetes: list[str], lignes: list[tuple[str, ...]], nombres: tuple[int, ...] = (), choisie: int | None = None) -> str:
    """Un tableau à trois filets, comme dans le rapport. `nombres` : colonnes alignées à droite. Un retour à la ligne est gardé."""
    def rangee(balise: str, cellules: tuple[str, ...] | list[str]) -> str:
        return "".join(f"<{balise}{' class=' + chr(34) + 'n' + chr(34) if i in nombres else ''}>{texte(c).replace(chr(10), '<br>')}</{balise}>" for i, c in enumerate(cellules))
    corps = "".join(f"<tr{' class=' + chr(34) + 'choisi' + chr(34) if i == choisie else ''}>{rangee('td', x)}</tr>" for i, x in enumerate(lignes))
    return f'<table class="t"><thead><tr>{rangee("th", entetes)}</tr></thead><tbody>{corps}</tbody></table>'


@st.cache_data(show_spinner=False)
def carte_des_regions() -> bytes:
    """Les six régions étudiées, avec leur nom. En SVG : nette sur un vidéoprojecteur."""
    lat0, lat1, lon0, lon1 = boite_attendue()
    # nom posé à côté du rectangle : (longitude, latitude, alignement)
    places = {"rif_nord": (-6.4, 35.35, "right"), "casablanca_settat": (-8.8, 33.2, "right"), "marrakech_haut_atlas": (-10.05, 31.4, "right"),
              "souss_massa": (-10.1, 30.1, "right"), "oriental": (-2.65, 32.1, "center"), "sud_saharien": (-11.8, 25.5, "left")}
    with style_figure():
        fig, axes = nouvelle_figure(figsize=(4.6, 4.9))
        ax = axes[0][0]
        ax.add_patch(PathPatch(trace_terre(), facecolor="#f1f1f1", edgecolor=NOIR, lw=0.7, zorder=1))
        for z, d in charger_config()["zones"].items():
            a, b, o1, o2 = d["boite"]
            case = ax.add_patch(Rectangle((o1, a), o2 - o1, b - a, facecolor=ACCENT, alpha=0.85, edgecolor="none", zorder=2))
            case.set_clip_path(trace_terre(), ax.transData)
            x, y, cote = places.get(z, ((o1 + o2) / 2, b + 0.3, "center"))
            ax.text(x, y, d["nom"], ha=cote, va="center", fontsize=12, zorder=3)
        ax.set(xlim=(lon0, lon1), ylim=(lat0 + 1.5, lat1 + 0.2))
        ax.set_aspect(1.15)
        ax.axis("off")
        sortie = io.BytesIO()
        fig.savefig(sortie, format="svg", bbox_inches="tight", pad_inches=0.02, transparent=True)
    return sortie.getvalue()

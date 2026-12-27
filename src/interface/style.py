"""L'apparence de l'application : une page noire, la Terre à l'accueil, une seule couleur vive.

Le rapport, lui, est montré comme une feuille de papier, avec la police et les couleurs du PDF.
Les couleurs de base et les polices sont dans .streamlit/config.toml ; le reste est ici. Rien ne vient d'Internet.
"""
from __future__ import annotations

import re
from html import escape

import streamlit as st

from src.rapport.style import ACCENT, GRIS, NOIR

NOM = "Climat Maroc"
FOND, ENCRE, DOUX, FILET, VIF = "#000000", "#ffffff", "#a6abb3", "#2b2f36", "#ff9a5c"

CSS = f"""
<style>
:root {{ --encre: {ENCRE}; --doux: {DOUX}; --filet: {FILET}; --vif: {VIF}; }}
.stApp {{ background: {FOND}; }}
[data-testid="stHeader"] {{ background: transparent; }}
[data-testid="stMain"] {{ position: relative; z-index: 1; }}
.block-container {{ max-width: 84rem; padding: 1.5rem 3.4rem 4rem; position: relative; }}
.nb {{ white-space: nowrap; }}

/* la barre du haut */
.st-key-barre {{ margin-bottom: 1.6rem; align-items: center; }}
.enseigne {{ font-size: 1.15rem; font-weight: 500; letter-spacing: -.01em; color: var(--encre); margin: 0; }}

/* les textes */
h1.question {{ font-size: clamp(1.7rem, 2.7vw, 2.5rem); line-height: 1.12; font-weight: 400; letter-spacing: -.035em; color: var(--encre); margin: 0 0 .7rem; padding: 0; text-wrap: balance; }}
.chapeau {{ font-size: 1.08rem; line-height: 1.5; color: #c9cdd3; max-width: 34em; margin: 0; }}
.corps {{ font-size: 1.08rem; line-height: 1.55; max-width: 44em; margin: 0 0 .75rem; }}
.note {{ font-size: .95rem; line-height: 1.5; color: var(--doux); margin: .35rem 0 0; }}
.avis {{ border-left: 3px solid var(--vif); padding: .15rem 0 .15rem .9rem; margin: .4rem 0; font-size: 1.02rem; line-height: 1.5; max-width: 44em; color: var(--encre); }}
.situation {{ font-size: 1rem; margin: 0; display: flex; flex-wrap: wrap; gap: .15rem 1.8rem; color: var(--doux); }}
.situation strong {{ color: var(--vif); font-weight: 500; }}
h2.titre {{ font-size: 1.25rem; font-weight: 500; letter-spacing: -.015em; margin: 1.5rem 0 .4rem; padding: 0; color: var(--encre); }}
h3.titre {{ font-size: 1.05rem; font-weight: 500; margin: 1.1rem 0 .3rem; padding: 0; color: var(--encre); }}
h2.grand {{ font-size: 1.7rem; margin-top: 0; }}
[data-testid="stHtml"] a {{ color: var(--encre); text-decoration-color: var(--vif); text-underline-offset: .25em; }}

/* les tableaux */
table.t {{ border-collapse: collapse; width: 100%; font-size: .98rem; line-height: 1.4; }}
table.t th {{ font-weight: 400; color: var(--doux); text-align: left; border: 0; border-bottom: 1px solid var(--filet); padding: .4rem .8rem .4rem 0; vertical-align: bottom; }}
table.t td {{ border: 0; border-bottom: 1px solid var(--filet); padding: .45rem .8rem .45rem 0; vertical-align: top; color: var(--encre); }}
table.t th:last-child, table.t td:last-child {{ padding-right: 0; }}
table.t .n {{ text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }}
table.t tr.choisi td {{ color: var(--vif); }}
table.t tr.groupe td {{ font-weight: 500; padding-top: .8rem; }}
table.t:not(.suivi) td:first-child {{ white-space: nowrap; }}
.large {{ overflow-x: auto; }}
.large table.t {{ font-size: .92rem; }}
.large table.t th, .large table.t td {{ padding-right: .6rem; }}
.large table.t td:first-child {{ white-space: normal; }}
table.plan td:first-child {{ color: var(--doux); width: 7.5rem; }}
table.etudes {{ table-layout: fixed; }}
table.etudes td {{ padding-top: .75rem; padding-bottom: .75rem; }}
table.etudes th:nth-child(1) {{ width: 11rem; }}
table.etudes th:nth-child(3) {{ width: 11rem; }}
table.etudes th:nth-child(4) {{ width: 12rem; }}
table.etudes tr.a-finir td:nth-child(3) {{ color: var(--vif); }}

/* le travail des agents, pas à pas */
table.suivi td.h {{ width: 4.2rem; color: var(--doux); text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }}
table.suivi td.a {{ width: 11.5rem; font-weight: 500; }}
table.suivi small {{ display: block; font-size: .9rem; font-weight: 400; color: var(--doux); }}
table.suivi tr.actuel td, table.suivi tr.actuel small {{ color: var(--vif); }}
table.suivi tr.actuel td {{ border-bottom-color: var(--vif); }}
table.suivi tr.retour td.a, table.suivi tr.echec td.a {{ color: var(--vif); }}
table.suivi tr.futur td, table.suivi tr.futur td.a {{ color: #858b94; font-weight: 400; }}

/* un résultat */
.valeur {{ font-size: clamp(4.6rem, 9.5vw, 9rem); line-height: .9; font-weight: 300; letter-spacing: -.06em; color: var(--encre); margin: .2rem 0 1.1rem; white-space: nowrap; }}
.valeur small {{ font-size: .26em; font-weight: 300; letter-spacing: -.02em; margin-left: .35em; color: #c9cdd3; }}
.valeur.longue {{ font-size: clamp(3.4rem, 6.4vw, 6.2rem); }}
.intervalles {{ position: relative; margin: 1.6rem 1.4rem 2.4rem .3rem; font-size: .92rem; }}
.intervalles .repere {{ position: absolute; top: 0; bottom: 0; width: 1px; background: {FILET}; }}
.intervalles .zero {{ background: #858b94; }}
.intervalles .gradue {{ position: absolute; top: 100%; transform: translateX(-50%); padding-top: .4rem; color: var(--doux); font-variant-numeric: tabular-nums; }}
.barre-s {{ position: relative; height: 3.3rem; color: var(--encre); }}
.barre-s span {{ position: absolute; top: .55rem; white-space: nowrap; }}
.barre-s b {{ position: absolute; top: 2.3rem; height: 3px; border-radius: 2px; background: #c9cdd3; }}
.barre-s em {{ position: absolute; top: 2.3rem; width: .8rem; height: .8rem; margin: -.3rem 0 0 -.4rem; border-radius: 50%; background: #c9cdd3; }}
.barre-s.choisie b, .barre-s.choisie em {{ background: var(--vif); }}
.parts {{ display: flex; height: .7rem; gap: 2px; margin: .6rem 0; border-radius: .35rem; overflow: hidden; }}
.parts span {{ display: block; }}
ul.parts-legende {{ list-style: none; display: flex; flex-wrap: wrap; gap: .15rem 1.3rem; padding: 0; margin: 0; font-size: .95rem; color: var(--encre); }}
ul.parts-legende li {{ margin: 0; }}
ul.parts-legende i {{ display: inline-block; width: .65em; height: .65em; margin-right: .45em; border-radius: 50%; }}

/* la feuille de papier du rapport : les couleurs et la police du PDF */
.st-key-feuille {{ --encre: {NOIR}; --doux: {GRIS}; --filet: #c4c4c4; --vif: {ACCENT}; background: #ffffff; color: {NOIR}; border-radius: 6px; padding: 2.6rem 3rem 2.4rem; }}
.st-key-feuille * {{ font-family: STIX, 'Times New Roman', serif; }}
.st-key-feuille .corps {{ font-size: 1.18rem; color: {NOIR}; }}
.st-key-feuille h2.titre {{ font-weight: 700; font-size: 1.4rem; letter-spacing: 0; }}
.st-key-feuille h2.grand {{ font-size: 1.8rem; }}
.st-key-feuille h3.titre, .st-key-feuille table.t tr.groupe td {{ font-weight: 700; }}
.st-key-feuille .note {{ font-size: 1.04rem; }}
.st-key-feuille table.t {{ border-top: 1.5px solid {NOIR}; border-bottom: 1.5px solid {NOIR}; font-size: 1.05rem; }}
.st-key-feuille table.t th {{ border-bottom: .5px solid {NOIR}; }}
.st-key-feuille table.t td {{ border-bottom: 0; }}
.st-key-feuille [data-testid="stExpander"] details {{ border: 1px solid #8a8a8a; border-radius: 0; background: #ffffff; }}
.st-key-feuille [data-testid="stExpander"] summary, .st-key-feuille [data-testid="stExpander"] summary * {{ color: {NOIR}; }}
.st-key-feuille [data-testid="stExpander"] summary {{ background: #ffffff; }}
.st-key-feuille [data-testid="stIconMaterial"] {{ font-family: "Material Symbols Rounded"; }}
.st-key-feuille [data-testid="stImage"] img {{ border-radius: 0; }}

/* boutons, champs, onglets */
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{ background: {ENCRE}; border-color: {ENCRE}; padding: .55rem 1.5rem; }}
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p {{ color: {NOIR}; font-weight: 500; }}
[data-testid="stBaseButton-primary"]:hover, [data-testid="stBaseButton-primaryFormSubmit"]:hover {{ background: #dfe2e6; border-color: #dfe2e6; }}
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"] {{ background: transparent; padding: .5rem 1.4rem; }}
[data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {{ border-color: {ENCRE}; }}
[data-testid="stBaseButton-secondary"]:hover p, [data-testid="stBaseButton-secondaryFormSubmit"]:hover p {{ color: {ENCRE}; }}
[data-testid="stBaseButton-tertiary"] {{ min-height: 0; padding: .2rem 0; }}
[data-testid="stBaseButton-tertiary"] p {{ color: #c9cdd3; text-align: left; }}
[data-testid="stBaseButton-tertiary"]:hover p {{ color: {ENCRE}; }}
button:focus-visible, a:focus-visible, [role="tab"]:focus-visible {{ outline: 2px solid {VIF} !important; outline-offset: 3px; }}
[data-testid="stTab"] p {{ font-size: 1.05rem; }}
[data-testid="stTabs"] [role="tablist"] {{ gap: 1.7rem; }}
[data-testid="stWidgetLabel"] p {{ color: {DOUX}; }}

/* l'accueil */
.terre {{ position: fixed; z-index: 0; width: 80vw; aspect-ratio: 1; left: 35vw; top: 1vw; background: url("/app/static/terre.jpg") center / contain no-repeat; pointer-events: none; animation: poser 1.6s cubic-bezier(.22,1,.36,1) both; }}
.voile {{ position: fixed; inset: 0; z-index: 0; background: linear-gradient(rgba(0,0,0,.82), transparent 9.5rem), linear-gradient(90deg, {FOND} 22%, rgba(0,0,0,.66) 42%, transparent 62%); pointer-events: none; }}
.ici {{ position: absolute; left: 52.3%; top: 46.1%; width: 1.35rem; height: 1.35rem; margin: -.68rem 0 0 -.68rem; border: 2px solid {ENCRE}; border-radius: 50%; box-shadow: 0 0 0 .35rem rgba(255,255,255,.2); }}
.ici span {{ position: absolute; left: 2.1rem; top: -.2rem; font-size: 1rem; font-weight: 500; text-shadow: 0 1px 10px {NOIR}; }}
.st-key-accueil {{ position: relative; z-index: 1; max-width: 46rem; }}
h1.accroche {{ font-size: clamp(2.7rem, 6.1vw, 5.6rem); line-height: .99; font-weight: 400; letter-spacing: -.045em; color: {ENCRE}; margin: clamp(.4rem, 5vh, 3.6rem) 0 1.2rem; padding: 0; animation: monter .9s .1s cubic-bezier(.22,1,.36,1) both; }}
.st-key-accueil .chapeau {{ max-width: 27em; margin-bottom: 1.2rem; animation: monter .9s .22s cubic-bezier(.22,1,.36,1) both; }}
.st-key-champ {{ background: rgba(21,23,27,.86); border: 1px solid #5b616b; border-radius: 2.2rem; padding: .45rem .45rem .45rem 1.1rem; align-items: center; }}
.st-key-champ:focus-within {{ border-color: {ENCRE}; }}
.st-key-champ [data-testid="stTextInputRootElement"], .st-key-champ [data-testid="stTextInputRootElement"] * {{ background: transparent; border: 0; box-shadow: none; }}
.st-key-champ input {{ font-size: 1.08rem; }}
.st-key-champ [data-testid="InputInstructions"] {{ display: none; }}
.st-key-exemples {{ gap: .1rem; }}
.chiffres {{ display: flex; flex-wrap: wrap; gap: .6rem 3.4rem; margin: 1.6rem 0 0; padding: 0; }}
.chiffres div {{ color: {DOUX}; font-size: .95rem; }}
.chiffres b {{ display: block; color: {ENCRE}; font-weight: 300; font-size: 2.2rem; line-height: 1.1; letter-spacing: -.03em; }}
@keyframes monter {{ from {{ opacity: 0; transform: translateY(18px); }} }}
@keyframes poser {{ from {{ opacity: 0; transform: scale(1.05); }} }}
@media (prefers-reduced-motion: reduce) {{ .terre, h1.accroche, .st-key-accueil .chapeau {{ animation: none; }} }}
@media (max-width: 900px) {{ .block-container {{ padding: 1.2rem 1.2rem 3rem; }} .terre {{ width: 150vw; left: 5vw; top: -30vw; opacity: .45; }} .voile {{ background: linear-gradient(rgba(0,0,0,.25), {FOND} 75%); }} .ici {{ display: none; }}
  .st-key-feuille {{ padding: 1.4rem 1.1rem; }} .st-key-barre {{ gap: .8rem; flex-wrap: nowrap; }} .st-key-barre .enseigne {{ font-size: 1rem; white-space: nowrap; }} .st-key-barre button p {{ font-size: .82rem; white-space: nowrap; }} table.suivi td.a {{ width: 8rem; }} }}
</style>
"""


def appliquer() -> None:
    st.html(CSS)


def terre() -> None:
    """Le fond de l'accueil : la Terre vue de l'espace, et un repère sur le Maroc. Photo : NASA, Blue Marble, domaine public."""
    st.html('<div class="terre"><div class="ici"><span>Maroc</span></div></div><div class="voile"></div>')


def _aller(page: str | None) -> None:
    st.query_params.clear()
    for cle in ("question", "refus", "refus_reponse"):
        st.session_state.pop(cle, None)
    if page:
        st.query_params["page"] = page


def barre() -> None:
    """La même en haut de chaque page."""
    with st.container(horizontal=True, gap="medium", key="barre"):
        st.html(f'<p class="enseigne">{NOM}</p>', width="stretch")
        st.button("Nouvelle question", on_click=_aller, args=(None,), type="tertiary")
        st.button("Études précédentes", on_click=_aller, args=("historique",), type="tertiary")


def texte(brut: object) -> str:
    """Texte sûr pour la page. « 2081-2100 », « MPI-ESM1-2-HR » et les guillemets ne se coupent pas en fin de ligne."""
    return re.sub(r"\b(\d{4}-\d{4}|[A-Z][\w]*(?:-\w+)*-\d[\w.-]*\w)", r'<span class="nb">\1</span>', escape(str(brut)).replace("« ", "«\u00a0").replace(" »", "\u00a0»"))


def bloc(html: str) -> None:
    st.html(html)


def titre(libelle: str, niveau: int = 2) -> str:
    return f'<h{niveau} class="titre">{escape(libelle)}</h{niveau}>'


def avis(message: str) -> str:
    return f'<p class="avis">{texte(message)}</p>'


def tableau(entetes: list[str], lignes: list[tuple[str, ...]], nombres: tuple[int, ...] = (), choisie: int | None = None) -> str:
    """Un tableau simple. `nombres` : colonnes alignées à droite. Un retour à la ligne est gardé."""
    def rangee(balise: str, cellules: tuple[str, ...] | list[str]) -> str:
        return "".join(f"<{balise}{' class=' + chr(34) + 'n' + chr(34) if i in nombres else ''}>{texte(c).replace(chr(10), '<br>')}</{balise}>" for i, c in enumerate(cellules))
    corps = "".join(f"<tr{' class=' + chr(34) + 'choisi' + chr(34) if i == choisie else ''}>{rangee('td', x)}</tr>" for i, x in enumerate(lignes))
    return f'<table class="t"><thead><tr>{rangee("th", entetes)}</tr></thead><tbody>{corps}</tbody></table>'

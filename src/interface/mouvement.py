"""Le mouvement de la page : une seule échelle de durées, et des animations qui expliquent un changement.

Trois règles :
    une entrée joue une fois ; pendant une étude, la page est redessinée chaque seconde et rien ne doit rejouer
    quand un résultat change, il part de son ancienne valeur, pas de zéro
    rien ne bouge en boucle, sauf l'étape en cours ; tout s'arrête si l'ordinateur demande moins d'animations
Seulement du CSS : la page marche sans Internet, et aucune animation ne retarde un clic.
"""
from __future__ import annotations

import streamlit as st

PAS_MS = 60                              # entre deux blocs qui entrent l'un après l'autre
TOUR_S = 2.4                             # un passage de la lumière sous l'étape en cours

CSS = f"""
<style>
:root {{ --vite: 160ms; --normal: 260ms; --lent: 420ms; --scene: 1100ms; --pose: cubic-bezier(.22,1,.36,1); --glisse: cubic-bezier(.65,0,.35,1); }}
@keyframes monter {{ from {{ opacity: 0; transform: translateY(14px); }} }}
@keyframes fondre {{ from {{ opacity: 0; }} }}
@keyframes changer_0 {{ from {{ opacity: .25; }} }}
@keyframes changer_1 {{ from {{ opacity: .25; }} }}
@keyframes rouler {{ from {{ transform: translateY(calc((var(--a) - var(--de)) * 1em)); }} }}
@keyframes deplacer {{ from {{ transform: translateX(calc(var(--d) * 1cqw)) scaleX(var(--e, 1)); }} }}
@keyframes grandir {{ from {{ transform: scaleX(0); }} }}
@keyframes devoiler {{ from {{ clip-path: inset(0 100% 0 0); }} to {{ clip-path: inset(0); }} }}
@keyframes finir {{ from {{ color: var(--vif); }} }}
@keyframes parcourir {{ from {{ transform: translateX(-100%); }} to {{ transform: translateX(100%); }} }}

/* la Terre reste dans la page : elle recule quand une étude s'ouvre, et revient avec l'accueil */
[data-testid="stElementContainer"]:has(> [data-testid="stHtml"] > .terre) {{ position: absolute; }}
.stApp:has(.st-key-accueil) .st-key-barre {{ margin-top: 1rem; }}
.terre, .voile {{ transition: opacity var(--scene) var(--pose), transform var(--scene) var(--pose), visibility 0s; }}
.stApp:not(:has(.st-key-accueil)) .terre {{ opacity: 0; transform: translateX(5vw) scale(.94); }}
.stApp:not(:has(.st-key-accueil)) .voile {{ opacity: 0; }}
.stApp:not(:has(.st-key-accueil)) :is(.terre, .voile) {{ visibility: hidden; transition-duration: var(--lent), var(--lent), 0s; transition-delay: 0s, 0s, var(--lent); }}
.ici {{ transition: opacity var(--lent) .55s, transform var(--lent) var(--pose) .55s; }}
.stApp:not(:has(.st-key-accueil)) .ici {{ opacity: 0; transform: scale(2.2); transition-delay: 0s; }}

/* les entrées */
h1.accroche, .st-key-accueil .chapeau, .st-key-accueil [data-testid="stForm"], .st-key-exemples, .chiffres, .chiffres + .note {{ animation: monter var(--lent) var(--pose) both; }}
/* un refus ajoute une ligne : ce qui est dessous change de place, mais n'entre pas une deuxième fois */
.st-key-accueil:has(.st-key-refus) :is(.st-key-exemples, .chiffres, .note) {{ animation: none; }}
.st-key-accueil .chapeau {{ animation-delay: {PAS_MS}ms; }}
.st-key-accueil [data-testid="stForm"] {{ animation-delay: {2 * PAS_MS}ms; }}
.st-key-exemples {{ animation-delay: {3 * PAS_MS}ms; }}
.chiffres, .chiffres + .note {{ animation-delay: {4 * PAS_MS}ms; }}
.st-key-page {{ animation: monter var(--lent) var(--pose); }}
[role="tabpanel"], [data-testid="stExpander"] details[open] [data-testid="stExpanderDetails"] {{ animation: fondre var(--normal) ease-out; }}
.st-key-decisions_vives [data-testid="stHtml"] {{ animation: monter var(--lent) var(--pose); }}
.avis {{ animation: fondre var(--normal) ease-out; }}
.st-key-decisions_vives .avis {{ animation: none; }}

/* le travail des agents : la ligne qui arrive, et la lumière sous l'étape en cours */
table.suivi tr.neuf td {{ animation: monter var(--lent) var(--pose) both; animation-delay: calc(var(--i, 0) * {PAS_MS}ms); }}
table.suivi tr.neuf td.a, table.suivi tr.neuf td:last-child {{ animation-name: monter, finir; animation-duration: var(--lent), var(--scene); }}
table.suivi tr.actuel[style] {{ position: relative; }}
table.suivi tr.actuel[style] td {{ border-bottom-color: var(--filet); }}
table.suivi tr.actuel[style] td:last-child::after {{ content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 1px; overflow: hidden; background: linear-gradient(90deg, transparent, var(--vif) 45%, var(--vif) 55%, transparent) no-repeat; animation: parcourir {TOUR_S}s var(--glisse) var(--t, 0s) infinite; }}
table.suivi {{ overflow: clip; }}

/* un résultat qui change */
.roule {{ display: inline-block; position: relative; color: transparent; clip-path: inset(0 -.12em); }}
.roule::before {{ content: "0\\A 1\\A 2\\A 3\\A 4\\A 5\\A 6\\A 7\\A 8\\A 9"; white-space: pre; position: absolute; left: 0; top: calc(var(--a) * -1em); line-height: 1em; margin-top: -.05em; color: var(--encre); animation: rouler 620ms var(--pose) both; animation-delay: calc(var(--i) * 30ms); }}
.intervalles {{ container-type: inline-size; }}
.barre-s b {{ transform-origin: left; }}
.glisse :is(span, b, em) {{ animation: deplacer var(--lent) var(--pose) both; }}
.pousse b {{ animation: grandir 520ms var(--pose) both; }}
.pousse em, .pousse span {{ animation: fondre var(--normal) ease-out 180ms both; }}
.parts {{ animation: devoiler 520ms var(--pose) both; }}
.st-key-carte_0 img {{ animation: changer_0 var(--normal) ease-out; }}
.st-key-carte_1 img {{ animation: changer_1 var(--normal) ease-out; }}

/* sous la main */
button, a, .st-key-champ, [data-testid="stTab"] p, [data-baseweb="select"] > div {{ transition: color var(--vite) ease-out, background-color var(--vite) ease-out, border-color var(--vite) ease-out, text-decoration-color var(--vite) ease-out, transform var(--vite) var(--pose) !important; }}
button p {{ transition: color var(--vite) ease-out; }}
button[data-testid^="stBaseButton-"]:not([data-testid$="tertiary"]):active {{ transform: scale(.97); }}
.react-aria-SelectionIndicator {{ transition: translate var(--normal) var(--pose), width var(--normal) var(--pose) !important; }}
[data-testid="stSelectboxVirtualDropdown"] {{ animation: fondre var(--vite) ease-out; }}

@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  table.suivi tr.actuel[style] td {{ border-bottom-color: var(--vif); }}
  table.suivi tr.actuel[style] td:last-child::after {{ content: none; }}
}}
</style>
"""


def precedent(cle: str, present: object) -> object:
    """Ce qui était affiché juste avant ce choix. La réponse ne change pas si la page est rejouée sans nouveau choix."""
    avant, garde, tour = st.session_state.get(cle, (None, None, 0))
    if garde != present:
        avant, tour = garde, tour + 1
        st.session_state[cle] = (avant, present, tour)
    return avant


def tour(cle: str) -> int:
    """0 ou 1, un choix sur deux : le navigateur ne rejoue une animation que si son nom change."""
    return st.session_state.get(cle, (None, None, 0))[2] % 2


def rouler(nombre: str, avant: str = "") -> str:
    """Chaque chiffre roule depuis l'ancien. Le texte reste le vrai nombre : il se copie et se lit à voix haute."""
    anciens = [c for c in reversed(avant) if c.isdigit()]
    morceaux, i = [], 0
    for c in reversed(nombre):
        if c.isdigit():
            morceaux.append(f'<span class="roule" style="--a:{c};--de:{anciens[i] if i < len(anciens) else 0};--i:{i}">{c}</span>')
            i += 1
        else:
            morceaux.append(c)
    return "".join(reversed(morceaux))

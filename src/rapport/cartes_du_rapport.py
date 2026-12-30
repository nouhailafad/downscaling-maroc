"""Les figures du rapport : une planche de cartes par variable, puis les intervalles par zone.

Les cartes montrent la médiane des modèles retenus en chaque point des six zones. Des hachures signalent
les points où les modèles ne s'accordent pas sur le signe. Une seule couleur : l'accent du rapport.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import warnings
from pathlib import Path

import matplotlib
import numpy as np
import xarray as xr
from matplotlib import font_manager
from matplotlib.colors import BoundaryNorm, LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, PathPatch, Rectangle
from matplotlib.ticker import MaxNLocator

from src.agents.contrats import Fait, variable_de
from src.agents.etat import Etat
from src.config import RACINE, boite_attendue, charger_config, dossier_donnees
from src.rapport.cartes import trace_terre
from src.rapport.faits import ACCORD_FORT, SCENARIOS, _reglages, indicateurs_demandes
from src.rapport.style import ACCENT, GRIS, GRIS_CLAIR, NOIR, nouvelle_figure, style_figure
from src.science.execution import _cle, points_de_calcul
from src.science.indices import NOMS, calculer_indices, carte_changement, cle_futur

VERSION_CARTES = 2
UNITES = {"TXmoy": "°C", "TX35": "jours par an", "VCJ": "jours par an", "PRtot": "%"}         # les indicateurs qu'on sait dessiner
PAR_DEFAUT = {"tasmax": "TXmoy", "pr": "PRtot"}
ETENDUE_MINIMALE = 9.0                                   # degrés : une carte plus serrée montrerait un détail que les modèles n'ont pas
# Deux habillages pour les mêmes cartes : le papier du rapport, et la page noire de l'application
PAPIER = {"encre": NOIR, "terre": GRIS_CLAIR, "etiquette": "white", "taille": 7.2, "hausse": ["#fbf3f2", "#d9a5a4", ACCENT, "#3d0a12"], "centree": [ACCENT, "#c98b8f", "#ffffff", "#a8a8a8", "#3a3a3a"]}
ECRAN = {"encre": "#ffffff", "terre": "#1b1e23", "etiquette": "black", "taille": 8.4, "hausse": ["#4a2a1d", "#b4521f", "#ff9a5c", "#ffe3c2"], "centree": ["#ffe3c2", "#e0692f", "#33363c", "#5d86b8", "#cfe3ff"]}
COTIERES = ("Tanger", "Casablanca", "Agadir", "Laâyoune")      # leur nom est écrit dans la mer


def indicateur_de_la_carte(variable: str, etat: Etat) -> str:
    """Ce que l'utilisateur a demandé si on sait le dessiner, sinon l'indicateur principal."""
    possibles = [i for i in indicateurs_demandes(etat["demande"]) if i in UNITES and i in charger_config()["indicateurs_par_variable"][variable]]
    return next((i for i in possibles if i in etat["plan"]["indicateurs"]), PAR_DEFAUT[variable])


# ---------------------------------------------------------------- les champs à dessiner, avec un petit cache

def chemin_des_champs(modeles: list[str], variable: str, choix: dict) -> Path:
    c, calcul, reglages = charger_config(), points_de_calcul("zones"), _reglages(choix)
    cle = [VERSION_CARTES, c["pluie_seche_mm_an"], *(_cle(m, variable, choix["methode"], reglages or {}, calcul) for m in sorted(modeles))]
    return dossier_donnees() / "indices" / f"carte_{variable}_{choix['methode']}_{hashlib.sha256(json.dumps(cle, default=str).encode()).hexdigest()[:16]}.nc"


def champs_gardes(modeles: list[str], variable: str, choix: dict) -> xr.Dataset | None:
    """Les champs déjà calculés, ou rien. L'application passe par ici : elle lit, elle ne calcule jamais."""
    chemin = chemin_des_champs(modeles, variable, choix)
    if chemin.exists():
        try:
            with xr.open_dataset(chemin) as ds:
                return ds.load()
        except (OSError, ValueError):
            pass                                          # fichier abîmé : le rapport suivant le recalculera
    return None


def champs_medians(modeles: list[str], variable: str, choix: dict) -> xr.Dataset:
    """Médiane et accord des modèles en chaque point, pour tous les indicateurs dessinables, périodes et scénarios.

    Le calcul relit cinq gros fichiers : son résultat est gardé dans un petit fichier, valable pour toutes les questions.
    """
    if (gardes := champs_gardes(modeles, variable, choix)) is not None:
        return gardes
    c, calcul, reglages, chemin = charger_config(), points_de_calcul("zones"), _reglages(choix), chemin_des_champs(modeles, variable, choix)
    series, champs = [calculer_indices(m, variable, choix["methode"], reglages, etendue="zones") for m in modeles], {}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)   # points de mer : aucune valeur
        for code in (i for i in c["indicateurs_par_variable"][variable] if i in UNITES):
            for p in c["periodes"]["futurs"]:
                for s in c["scenarios"]:
                    pile = xr.concat([carte_changement(x["passe"], x[cle_futur(s, p)], code, calcul) for x in series], "modele")
                    mediane = pile.median("modele")
                    nom = f"{code}|{p}|{s}"
                    champs[nom] = mediane
                    champs[f"{nom}|accord"] = (np.sign(pile) == np.sign(mediane)).sum("modele") / np.isfinite(pile).sum("modele").where(np.isfinite(mediane))
    ds = xr.Dataset(champs)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(f".{os.getpid()}.tmp")
    try:
        ds.to_netcdf(provisoire, engine="netcdf4")
        os.replace(provisoire, chemin)
    finally:
        provisoire.unlink(missing_ok=True)
    return ds


# ---------------------------------------------------------------- les cartes

def _palette(centree: bool, habillage: dict = PAPIER) -> LinearSegmentedColormap:
    """Du fond vers l'accent. Pour la pluie : l'accent si elle diminue, une autre teinte si elle augmente."""
    return LinearSegmentedColormap.from_list("rapport", habillage["centree" if centree else "hausse"])


def _cadre(zones: list[str]) -> tuple[float, float, float, float]:
    """Le pays entier, ou un cadre autour des zones demandées."""
    lat0, lat1, lon0, lon1 = boite_attendue()
    boites = [charger_config()["zones"][z]["boite"] for z in zones]
    a, b, c, d = min(x[0] for x in boites) - 1.5, max(x[1] for x in boites) + 1.5, min(x[2] for x in boites) - 1.5, max(x[3] for x in boites) + 1.5
    cote = max(b - a, d - c, ETENDUE_MINIMALE)
    if cote >= 0.8 * (lat1 - lat0):
        return lat0, lat1, lon0, lon1

    def centrer(x: float, y: float, bas: float, haut: float) -> tuple[float, float]:
        debut = min(max((x + y - cote) / 2, bas), haut - cote)
        return debut, debut + cote
    return *centrer(a, b, lat0, lat1), *centrer(c, d, lon0, lon1)


def _carte(ax, champ: xr.DataArray, accord: xr.DataArray, palette, norme, cadre, zones: list[str], habillage: dict = PAPIER) -> object:
    lat0, lat1, lon0, lon1 = cadre
    c, encre = charger_config(), habillage["encre"]
    ax.add_patch(PathPatch(trace_terre(), facecolor=habillage["terre"], edgecolor="none", zorder=1))
    image = ax.pcolormesh(champ.lon, champ.lat, champ, cmap=palette, norm=norme, shading="nearest", zorder=2, rasterized=True)
    image.set_clip_path(trace_terre(), ax.transData)
    pas = float(abs(champ.lat[1] - champ.lat[0]))
    for i, j in zip(*np.nonzero(accord.values < ACCORD_FORT), strict=True):          # peu de points : une case hachurée pour chacun
        case = ax.add_patch(Rectangle((float(champ.lon[j]) - pas / 2, float(champ.lat[i]) - pas / 2), pas, pas, facecolor="none", edgecolor=encre, hatch="//////", lw=0, zorder=3))
        case.set_clip_path(trace_terre(), ax.transData)
    ax.add_patch(PathPatch(trace_terre(), facecolor="none", edgecolor=encre, lw=0.6, zorder=4))
    for z, d in c["zones"].items():
        a, b, o1, o2 = d["boite"]
        ax.add_patch(Rectangle((o1, a), o2 - o1, b - a, fill=False, edgecolor=encre, lw=1.1 if z in zones else 0.4, zorder=5))
    for nom, (lat, lon) in c["villes"].items():
        if lat0 + 0.2 < lat < lat1 - 0.2 and lon0 + 0.2 < lon < lon1 - 0.2:
            ax.plot(lon, lat, "o", ms=2.2, color=encre, zorder=6)
            place = "droite" if nom in COTIERES and lon < lon0 + 0.25 * (lon1 - lon0) else "gauche" if nom in COTIERES else "dessous" if nom == "Oujda" else "droite"
            decalage, cote = {"gauche": ((-4, 0), "right"), "droite": ((4, 0), "left"), "dessous": ((0, -8), "center")}[place]
            texte = ax.annotate(nom, (lon, lat), decalage, textcoords="offset points", ha=cote, va="center", fontsize=habillage["taille"], color=encre, zorder=7)
            texte.set_bbox({"facecolor": habillage["etiquette"], "alpha": 0.75 if habillage is PAPIER else 0.55, "edgecolor": "none", "pad": 0.4})
    ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1))
    ax.set_aspect(1 / np.cos(np.deg2rad((lat0 + lat1) / 2)))
    ax.xaxis.set_major_locator(MaxNLocator(4, integer=True))
    ax.yaxis.set_major_locator(MaxNLocator(5, integer=True))
    ax.xaxis.set_major_formatter(lambda x, _: f"{abs(x):.0f}° O")
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:.0f}° N")
    return image


def _echelle(champs: list[xr.DataArray], centree: bool) -> np.ndarray:
    """Les limites des couleurs, communes à toutes les cartes qu'on veut comparer."""
    valeurs = np.concatenate([x.values[np.isfinite(x.values)] for x in champs])
    if not valeurs.size:
        raise ValueError("carte vide")
    bas, haut = np.percentile(valeurs, [1, 99])
    if centree:
        haut = max(abs(bas), abs(haut), 1.0)
        bas = -haut
    return MaxNLocator(8, symmetric=centree).tick_values(bas, haut if haut > bas else bas + 1)


def _reperes(niveaux: np.ndarray, etroite: bool) -> np.ndarray:
    """Les nombres écrits sous la barre : un sur deux quand la figure n'a qu'une carte, sinon ils se touchent. Zéro reste toujours écrit."""
    if not etroite or len(niveaux) < 7:
        return niveaux
    zero = np.flatnonzero(np.isclose(niveaux, 0))
    return niveaux[zero[0] % 2 if zero.size else 0::2]


def _barre(fig, image, axes, code: str, niveaux: np.ndarray, etroite: bool = False, **place) -> None:
    barre = fig.colorbar(image, ax=axes, ticks=_reperes(niveaux, etroite), **place)
    barre.set_label(f"{NOMS[code]}, changement ({UNITES[code]})", fontsize=8.5)
    barre.formatter = lambda x, _: f"{x:g}".replace("-", "−").replace(".", ",")
    barre.update_ticks()
    barre.outline.set_linewidth(0.5)


def _police_de_l_ecran() -> str:
    """La police de l'application, livrée dans static/. matplotlib la charge une seule fois."""
    chemin = RACINE / "static" / "Geist-Regular.ttf"
    if not any(f.name == "Geist" for f in font_manager.fontManager.ttflist):
        font_manager.fontManager.addfont(chemin)
    return "Geist"


def carte_seule(ds: xr.Dataset, code: str, periode: str, scenario: str, zones: list[str], plusieurs_modeles: bool = True) -> bytes:
    """Une carte pour l'application, en PNG au fond transparent. Même échelle pour toutes les périodes et les deux scénarios : on peut comparer en changeant de choix."""
    centree, nom, blanc = code == "PRtot", f"{code}|{periode}|{scenario}", ECRAN["encre"]
    niveaux, palette = _echelle([ds[v] for v in ds.data_vars if v.startswith(f"{code}|") and not v.endswith("|accord")], centree), _palette(centree, ECRAN)
    accord, sortie = ds[f"{nom}|accord"] if plusieurs_modeles else xr.ones_like(ds[nom]), io.BytesIO()
    couleurs = {"font.family": _police_de_l_ecran(), "text.color": blanc, "axes.labelcolor": blanc, "axes.edgecolor": "#6b7078", "xtick.color": "#b9bdc4", "ytick.color": "#b9bdc4", "axes.facecolor": "none", "hatch.color": blanc}
    with style_figure(), matplotlib.rc_context(couleurs):
        fig, axes = nouvelle_figure(figsize=(4.3, 4.6), layout="compressed", facecolor="none")
        image = _carte(axes[0][0], ds[nom], accord, palette, BoundaryNorm(niveaux, palette.N, extend="both"), _cadre(list(charger_config()["zones"])), zones, ECRAN)
        _barre(fig, image, axes, code, niveaux, orientation="horizontal", shrink=0.8, aspect=30, pad=0.02)
        fig.savefig(sortie, format="png", transparent=True)
    return sortie.getvalue()


def _planche(etat: Etat, variable: str, sortie: Path) -> str:
    """Dessine et renvoie la légende. Les deux scénarios ont la même échelle."""
    plan, modeles, choix = etat["plan"], [m["modele"] for m in etat["selection"]["retenus"]], etat["choix_methodes"][variable]
    code, periode, zones = indicateur_de_la_carte(variable, etat), max(plan["periodes"]), plan["zones"]
    ds = champs_medians(modeles, variable, choix)
    champs = {s: ds[f"{code}|{periode}|{s}"] for s in plan["scenarios"]}
    accords = {s: ds[f"{code}|{periode}|{s}|accord"] if len(modeles) > 1 else xr.ones_like(champs[s]) for s in champs}
    centree = code == "PRtot"
    niveaux = _echelle(list(champs.values()), centree)
    palette = _palette(centree)
    norme = BoundaryNorm(niveaux, palette.N, extend="both")
    toutes = len(zones) == len(charger_config()["zones"])
    cadre = _cadre(list(zones))
    with style_figure():
        n = len(champs)
        fig, axes = nouvelle_figure(1, n, figsize=(6.3 if n > 1 else 3.6, 3.15), layout="compressed")
        for i, (ax, s) in enumerate(zip(axes[0], champs, strict=True)):
            image = _carte(ax, champs[s], accords[s], palette, norme, cadre, [] if toutes else list(zones))
            ax.set_title(f"({'abcd'[i]}) {SCENARIOS[s]}" if n > 1 else SCENARIOS[s], fontsize=9.5, loc="left")
        _barre(fig, image, axes, code, niveaux, n == 1, orientation="horizontal", shrink=0.62, aspect=34, pad=0.02)
        fig.savefig(sortie, facecolor="white")
    qui = f"médiane de {len(modeles)} modèles" if len(modeles) > 1 else modeles[0]
    vues = slice(cadre[0] + 0.3, cadre[1] - 0.3), slice(cadre[2] + 0.3, cadre[3] - 0.3)
    doute = any((x.sortby(["lat", "lon"]).sel(lat=vues[0], lon=vues[1]).values < ACCORD_FORT).any() for x in accords.values())
    a, b = charger_config()["periodes"]["passe"]
    return (f"{NOMS[code]}, changement entre {a}-{b} et {periode}, {qui}. " + ("Hachures : les modèles ne s'accordent pas sur le signe. " if doute else "")
            + ("" if toutes else "Trait épais : zone étudiée. ") + "En gris clair : hors des six zones" + (", ou trop sec pour un pourcentage" if centree else "")
            + ". Le détail à 25 km vient de la correction, pas des modèles.")


# ---------------------------------------------------------------- les intervalles

def _intervalles(etat: Etat, sortie: Path) -> str | None:
    """Médiane et intervalle par zone, période et scénario, pour l'indicateur principal de chaque variable."""
    faits = [Fait.model_validate(f) for f in etat["faits"]]
    if any(f.borne_basse is None for f in faits):
        return None                                       # un seul modèle : pas d'intervalle à montrer
    noms, panneaux = charger_config()["zones"], []
    for v in etat["plan"]["variables"]:
        siens = [f for f in faits if variable_de(f.indicateur) == v]
        code = indicateur_de_la_carte(v, etat)
        siens = [f for f in siens if f.indicateur == code] or [f for f in siens if f.indicateur == siens[0].indicateur]
        panneaux.append((siens[0].indicateur, siens))
    zones, periodes = list(dict.fromkeys(f.zone for f in faits)), sorted({f.periode for f in faits})
    lignes = [(z, p) for z in zones for p in periodes]
    y = {k: -(i + 0.6 * zones.index(k[0])) for i, k in enumerate(lignes)}
    couleurs, ecart = {"ssp245": NOIR, "ssp585": ACCENT}, {"ssp245": 0.16, "ssp585": -0.16}
    en_mm = False
    with style_figure():
        fig, axes = nouvelle_figure(1, len(panneaux), figsize=(6.3 if len(panneaux) > 1 else 4.8, 0.9 + (0.27 if len(lignes) <= 12 else 0.2) * (len(lignes) + 0.6 * len(zones))), layout="constrained")
        for i, (ax, (code, siens)) in enumerate(zip(axes[0], panneaux, strict=True)):
            unites = [f.unite for f in siens]
            unite = "%" if "%" in unites else unites[0]
            for f in siens:
                h = y[f.zone, f.periode] + ecart[f.scenario]
                if f.unite != unite:
                    en_mm = True
                    continue
                ax.plot([f.borne_basse, f.borne_haute], [h, h], color=couleurs[f.scenario], lw=1.1, solid_capstyle="butt")
                ax.plot(f.valeur, h, "o" if f.scenario == "ssp585" else "s", ms=3.8, color=couleurs[f.scenario], mfc=couleurs[f.scenario] if f.etiquette == "solide" else "white", mew=0.9)
            ax.axvline(0, color=NOIR, lw=0.6)
            ax.set_xlabel(f"{NOMS[code]}, changement ({unite})", fontsize=8.5)
            ax.xaxis.set_major_formatter(lambda x, _: f"{x:g}".replace("-", "−").replace(".", ","))
            ax.xaxis.set_major_locator(MaxNLocator(6))
            ax.grid(axis="x", color=GRIS_CLAIR, lw=0.5)
            ax.set_axisbelow(True)
            ax.spines[["top", "right", "left"]].set_visible(False)
            ax.tick_params(axis="y", length=0)
            if len(panneaux) > 1:
                ax.set_title(f"({'abcd'[i]})", fontsize=9.5, loc="left")
        axes[0][0].set_yticks([y[k] for k in lignes], [f"{noms[z]['nom']}, {p}" if len(zones) > 1 else p for z, p in lignes])
        axes[0][0].set_ylim(min(y.values()) - 0.55, 0.55)
        marques = [Line2D([], [], color=couleurs[s], marker="o" if s == "ssp585" else "s", ms=3.8, lw=1.1, label=SCENARIOS[s]) for s in etat["plan"]["scenarios"]]
        if any(f.etiquette != "solide" for _, siens in panneaux for f in siens):
            marques.append(Patch(facecolor="white", edgecolor=GRIS, lw=0.8, label="symbole vide : signe incertain"))
        fig.legend(handles=marques, loc="outside upper left", ncols=len(marques), frameon=False, fontsize=8.5, handlelength=2)
        fig.savefig(sortie, facecolor="white")
    n = max((len(x["methodes"]) for x in etat.get("incertitude") or []), default=1)
    quoi = "des modèles et des méthodes de correction" if n > 1 else "des modèles"
    return f"Médiane (symbole) et intervalle du 10e au 90e centile {quoi} (trait), par zone, période et scénario." + (" Le Sud saharien, mesuré en mm, n'est pas sur l'axe en %." if en_mm else "")


def dessiner(etat: Etat, dossier: Path) -> list[dict]:
    """[{fichier, legende, place}] : `place` est le nom de la section qui reçoit la figure."""
    planches = []
    for variable, place in (("tasmax", "temperature"), ("pr", "pluie")):
        if variable in etat["plan"]["variables"]:
            fichier = dossier / f"carte_{variable}.png"
            planches.append({"fichier": fichier.name, "legende": _planche(etat, variable, fichier), "place": place})
    fichier = dossier / "intervalles.png"
    if legende := _intervalles(etat, fichier):
        planches.append({"fichier": fichier.name, "legende": legende, "place": "incertitude"})
    return planches

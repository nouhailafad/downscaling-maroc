"""Cartes du projet. Toutes les cartes d'une planche partagent la même échelle.

Seul le trait de côte est dessiné : aucune frontière.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
from matplotlib.colors import BoundaryNorm
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path as Trace
from matplotlib.ticker import MaxNLocator

from src.config import boite_attendue, charger_config
from src.donnees.masques import terres

VIDE = "#d5d8db"             # terre sans valeur, par exemple trop sèche pour un pourcentage
ENCRE, ENCRE_2, MER = "#191919", "#666666", "#eef2f5"
# palette, unité, échelle centrée sur zéro
STYLES = {
    "tasmax": ("YlOrRd", "°C", False),
    "pr": ("Blues", "mm par an", False),
    "changement_tasmax": ("YlOrRd", "°C", False),
    "changement_pr": ("BrBG", "%", True),
    "changement_jours_chauds": ("YlOrRd", "jours par an", False),
    "changement_jours": ("BrBG_r", "jours par an", True),
    "biais_tasmax": ("RdBu_r", "°C", True),
    "biais_pr": ("BrBG", "mm par an", True),
}


def trace_terre() -> Trace:
    """Les terres sous forme d'un seul tracé matplotlib, trous compris."""
    morceaux = []
    for p in terres().geoms:
        morceaux += [Trace(np.asarray(anneau.coords)[:, :2], closed=True) for anneau in (p.exterior, *p.interiors)]
    return Trace.make_compound_path(*morceaux)


def preparer_axe(ax, titre: str = "", villes: bool = True) -> None:
    """Fond commun : mer, trait de côte, villes, proportions justes."""
    lat0, lat1, lon0, lon1 = boite_attendue()
    ax.set_facecolor(MER)
    ax.add_patch(PathPatch(trace_terre(), facecolor="none", edgecolor=ENCRE, lw=0.7, zorder=4))
    ax.set(xlim=(lon0, lon1), ylim=(lat0, lat1))
    ax.set_aspect(1 / np.cos(np.deg2rad((lat0 + lat1) / 2)))           # 1° de longitude est plus court que 1° de latitude
    if villes:
        for nom, (lat, lon) in charger_config()["villes"].items():
            if lat0 < lat < lat1 and lon0 < lon < lon1:
                ax.plot(lon, lat, "o", ms=2.6, color=ENCRE, zorder=6)
                gauche = lon > lon1 - 2
                ax.annotate(nom, (lon, lat), (-3 if gauche else 3, -8 if lat > lat1 - 0.5 else 2), textcoords="offset points", ha="right" if gauche else "left",
                            fontsize=6.5, color=ENCRE, zorder=6, path_effects=[_halo()])
    ax.xaxis.set_major_locator(MaxNLocator(4, integer=True))
    ax.yaxis.set_major_locator(MaxNLocator(5, integer=True))
    ax.xaxis.set_major_formatter(lambda x, _: f"{abs(x):.0f}° O" if x < 0 else f"{x:.0f}°")
    ax.yaxis.set_major_formatter(lambda y, _: f"{y:.0f}° N")
    ax.tick_params(labelsize=7, colors=ENCRE_2, length=2)
    for s in ax.spines.values():
        s.set(color="#c9ced3", lw=0.6)
    if titre:
        ax.set_title(titre, fontsize=9.5, color=ENCRE, loc="left")


def _halo():
    from matplotlib.patheffects import withStroke

    return withStroke(linewidth=1.8, foreground="white")


def _bornes(champs: list[xr.DataArray], variable: str, limites: tuple[float, float] | None) -> np.ndarray:
    """Une seule échelle pour toute la planche. Les 1 % extrêmes ne l'écrasent pas : une flèche les signale."""
    centre = STYLES[variable][2]
    if limites is None:
        lat0, lat1, lon0, lon1 = boite_attendue()
        v = np.concatenate([c.sel(lat=slice(lat0, lat1), lon=slice(lon0, lon1)).values.ravel() for c in champs])
        v = v[np.isfinite(v)]
        if v.size == 0:
            raise ValueError("Rien à dessiner : toutes les valeurs sont vides.")
        bas, haut = np.percentile(v, [1, 99])
        if centre:
            haut = max(abs(bas), abs(haut))
            bas = -haut
        limites = (bas, haut if haut > bas else bas + 1)
    niveaux = MaxNLocator(10, symmetric=centre).tick_values(*limites)
    if variable == "pr":
        niveaux = niveaux[niveaux >= 0]
    return niveaux


def carte(champs: dict[str, xr.DataArray], variable: str, titre: str, sortie: Path, limites: tuple[float, float] | None = None,
          villes: bool = True, note: str = "", zones: tuple[str, ...] = ()) -> Path:
    """Une carte par champ, côte à côte, avec la même échelle.

    champs   : titre de la carte → DataArray (lat, lon). La grille peut être différente pour chacun.
    variable : clé de STYLES, qui fixe les couleurs et l'unité
    zones    : zones à entourer, par exemple celles de la demande
    """
    if variable not in STYLES:
        raise ValueError(f"Style inconnu : « {variable} ». Styles : {', '.join(STYLES)}.")
    palette, unite, _ = STYLES[variable]
    champs = {t: c.transpose("lat", "lon") for t, c in champs.items()}
    niveaux = _bornes(list(champs.values()), variable, limites)
    couleurs = matplotlib.colormaps[palette].copy()
    norme = BoundaryNorm(niveaux, couleurs.N, extend="both" if variable != "pr" else "max")
    colonnes = min(3, len(champs))
    lignes = int(np.ceil(len(champs) / colonnes))
    fig, axes = plt.subplots(lignes, colonnes, figsize=(3.7 * colonnes + 0.6, 4.1 * lignes + 0.5), squeeze=False, layout="constrained")
    image = None
    for ax, (nom, champ) in zip(axes.flat, champs.items(), strict=False):
        preparer_axe(ax, nom, villes)
        ax.add_patch(PathPatch(trace_terre(), facecolor=VIDE, edgecolor="none", zorder=1))
        image = ax.pcolormesh(champ.lon, champ.lat, champ, cmap=couleurs, norm=norme, shading="nearest", zorder=2, rasterized=True)
        for z in zones:
            la, lb, oa, ob = charger_config()["zones"][z]["boite"]
            ax.add_patch(Rectangle((oa, la), ob - oa, lb - la, fill=False, edgecolor=ENCRE, lw=1.3, zorder=5))
        image.set_clip_path(trace_terre(), ax.transData)               # la mer reste vide, même avec de grosses cases
    for ax in axes.flat[len(champs):]:
        ax.set_visible(False)
    barre = fig.colorbar(image, ax=axes, shrink=0.8, pad=0.02, aspect=28)
    barre.set_label(unite, fontsize=9, color=ENCRE)
    barre.ax.tick_params(labelsize=8, colors=ENCRE_2)
    barre.outline.set_visible(False)
    fig.suptitle(titre, fontsize=12, color=ENCRE, x=0.01, ha="left", fontweight="bold")
    return _enregistrer(fig, sortie, note)


def _enregistrer(fig, sortie: Path, note: str = "", source: str = "Trait de côte : Natural Earth.") -> Path:
    fig.supxlabel(f"{note}  {source}".strip(), fontsize=7, color=ENCRE_2, x=0.01, ha="left")
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(sortie, dpi=180, facecolor="white")
    plt.close(fig)
    return sortie


def carte_zones(masque: xr.DataArray, sortie: Path) -> Path:
    """Les zones du projet et les points de terre utilisés dans chacune."""
    fig, ax = plt.subplots(figsize=(6.6, 6.4), layout="constrained")
    preparer_axe(ax)
    lat, lon = np.meshgrid(masque.lat, masque.lon, indexing="ij")
    ax.plot(lon[masque.values], lat[masque.values], ".", ms=2.2, color="#257de0", zorder=3)
    for z in charger_config()["zones"].values():
        lat0, lat1, lon0, lon1 = z["boite"]
        ax.add_patch(Rectangle((lon0, lat0), lon1 - lon0, lat1 - lat0, fill=False, edgecolor="#f47230", lw=1.4, zorder=5))
        ax.annotate(z["nom"], (lon0, lat1), (0, 3), textcoords="offset points", fontsize=7.5, fontweight="bold", color=ENCRE, zorder=7,
                    path_effects=[_halo()])
    ax.set_title("Les six zones du projet", fontsize=12, loc="left", fontweight="bold", color=ENCRE)
    return _enregistrer(fig, sortie, "Points bleus : cases de terre d'ERA5 utilisées dans les moyennes.")


COULEURS_MODELES = ("#257de0", "#f47230", "#ec4647", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2")


def cycles_annuels(cycles: dict[str, dict[str, xr.DataArray]], refuses: set[tuple[str, str]], sortie: Path) -> Path:
    """Climat moyen de janvier à décembre : ERA5 en noir épais, un modèle par couleur, pointillés si refusé."""
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6), layout="constrained")
    couleurs = dict(zip(charger_config()["modeles_candidats"], COULEURS_MODELES, strict=True))
    libelles = {"tasmax": "Température maximale moyenne, °C", "pr": "Pluie, mm par jour"}
    for ax, (variable, courbes) in zip(axes, cycles.items(), strict=True):
        for source, c in courbes.items():
            if source == "ERA5":
                ax.plot(c.month, c, color=ENCRE, lw=3, label="ERA5, référence", zorder=5)
            else:
                refuse = (source, variable) in refuses
                ax.plot(c.month, c, color=couleurs[source], lw=1.8, ls="--" if refuse else "-", label=source + (", refusé" if refuse else ""))
        ax.set_xticks(range(1, 13), list("JFMAMJJASOND"))
        ax.set_title(libelles[variable], fontsize=10.5, loc="left", color=ENCRE)
        ax.grid(axis="y", color="#e6e8ea", lw=0.7)
        ax.tick_params(labelsize=8.5, colors=ENCRE_2, length=0)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.legend(frameon=False, fontsize=7.5, ncols=2 if variable == "pr" else 1, loc="upper center" if variable == "pr" else "upper left")
    axes[1].set_ylim(bottom=0)
    fig.suptitle("Cycle annuel moyen 1981-2014, moyenne des six zones", fontsize=12, x=0.01, ha="left", fontweight="bold", color=ENCRE)
    return _enregistrer(fig, sortie, "Modèles avant toute correction.", source="")

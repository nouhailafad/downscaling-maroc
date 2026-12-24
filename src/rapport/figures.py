"""Figures du rapport. Première figure : les séries annuelles par scénario."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")      # aucune fenêtre : fonctionne aussi dans un fil séparé
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

COULEURS = {"ssp245": "#257de0", "ssp585": "#f47230"}
NOMS = {"ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5"}


def _nombre(n: int) -> str:
    return "1 modèle" if n == 1 else f"moyenne de {n} modèles"


def tracer_series(series: dict[str, pd.DataFrame], reference: float, titre: str, unite: str,
                  sortie: Path, lissage: int = 5) -> Path:
    """Moyenne de l'ensemble et étendue min-max entre modèles.

    series    : scénario -> tableau (lignes = années, colonnes = modèles), valeurs corrigées
    reference : moyenne du passé, tracée en pointillés
    Les périodes futures ne se touchent pas : chaque bloc d'années est lissé et tracé à part.
    """
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for scenario, tableau in series.items():
        tableau = tableau.sort_index()
        blocs = np.cumsum(np.diff(tableau.index, prepend=tableau.index[0] - 1) != 1)
        for i, (_, bloc) in enumerate(tableau.groupby(blocs)):
            lisse = bloc.rolling(lissage, center=True, min_periods=(lissage + 1) // 2).mean()
            etiquette = f"{NOMS[scenario]} ({_nombre(tableau.shape[1])})" if i == 0 else None
            ax.plot(lisse.index, lisse.mean(axis=1), color=COULEURS[scenario], lw=2, label=etiquette)
            ax.fill_between(lisse.index, lisse.min(axis=1), lisse.max(axis=1), color=COULEURS[scenario], alpha=0.18, lw=0)
    ax.axhline(reference, color="#475569", ls="--", lw=1, label="Moyenne du passé (1981-2014)")
    ax.set(xlabel="Année", ylabel=unite, title=titre)
    ax.xaxis.get_major_locator().set_params(integer=True)
    ax.grid(alpha=0.25)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(sortie, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return sortie

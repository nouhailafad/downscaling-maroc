"""Un seul style pour le PDF et ses figures : noir, gris, une couleur d'accent, une police à empattements.

La police STIX (proche de Times) est livrée avec matplotlib : rien à installer.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

NOIR, GRIS, GRIS_CLAIR, ACCENT = "#000000", "#555555", "#e4e4e4", "#7b1e2b"
POLICES = {"Texte": "STIXGeneral.ttf", "Texte-Gras": "STIXGeneralBol.ttf", "Texte-Italique": "STIXGeneralItalic.ttf", "Texte-GrasItalique": "STIXGeneralBolIta.ttf", "Secours": "DejaVuSans.ttf"}
RESOLUTION = 220


def dossier_polices() -> Path:
    return Path(matplotlib.get_data_path()) / "fonts" / "ttf"


@contextmanager
def style_figure():
    """Réglages valables seulement pour les figures du rapport."""
    with plt.rc_context({"font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 9, "axes.linewidth": 0.6, "axes.edgecolor": NOIR, "hatch.linewidth": 0.5,
                         "xtick.major.width": 0.5, "ytick.major.width": 0.5, "xtick.major.size": 2.5, "ytick.major.size": 2.5, "xtick.labelsize": 8, "ytick.labelsize": 8}):
        yield

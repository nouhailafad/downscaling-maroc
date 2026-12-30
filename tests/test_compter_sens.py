"""Étape 9.1. Compter les « augmente » et « diminue » écrits quand le signe est incertain."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compter_sens import compter, par_systeme  # noqa: E402


@pytest.mark.parametrize("texte, attendu", [
    ("La pluie diminue de −41 % (entre −55 et +3 %) sous SSP5-8.5.", (1, 1, 1)),
    ("La pluie diminue de 27 % (entre 9 et 38 %) sous SSP2-4.5 et de 37 % (entre 12 et 48 %) sous SSP5-8.5.", (2, 0, 0)),
    ("Les simulations montrent un changement de −9 % (entre −13 et +8 %).", (1, 1, 0)),
    ("Elle augmente de 6 jours (entre 2 et 9 jours). Les simulations montrent un changement de +7 jours (entre −1 et +16 jours).", (2, 1, 0)),
    ("Elle augmente de 6 jours (entre 2 et 9 jours) et de +7 jours (entre −1 et +16 jours).", (2, 1, 1)),
    ("Elle augmente de 1,2 °C (entre 0,8 et 1,9 °C). La série de jours secs augmente de +7 jours (entre 0 et +8 jours).", (2, 0, 0)),
    ("Aucun nombre ici.", (0, 0, 0)),
])
def test_compter(texte, attendu):
    c = compter(texte)
    assert (c["valeurs"], c["incertains"], c["affirmes"]) == attendu


def test_les_textes_d_un_systeme_sont_reunis():
    p = "La pluie diminue de −4 % (entre −9 et +1 %).\n\n"
    c = par_systeme(f"# Textes\n\n## Nombres à relire\n\n{p}## Agents, série 1, demande 1\n\n{p}## Agents, série 2, demande 3\n\n{p}## Pipeline fixe, demande 1\n\nRien.\n")
    assert list(c) == ["Agents", "Pipeline fixe"] and c["Agents"]["affirmes"] == 2 and c["Pipeline fixe"]["valeurs"] == 0

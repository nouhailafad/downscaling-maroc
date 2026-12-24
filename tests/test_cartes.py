"""Cartes : fichiers créés, échelle commune, erreurs claires. Une carte jolie mais fausse reste possible : on la regarde aussi."""
import matplotlib.image as image
import numpy as np
import pytest
import xarray as xr

from src.config import charger_config
from src.donnees.masques import points_utiles
from src.rapport import cartes


def _champ(valeur, pas=1.0):
    lat, lon = np.arange(20, 38, pas), np.arange(-18, 1, pas)
    return xr.DataArray(np.full((len(lat), len(lon)), float(valeur)), dims=("lat", "lon"), coords={"lat": lat, "lon": lon})


def test_carte_creee_avec_des_grilles_differentes(tmp_path):
    f = cartes.carte({"fine": _champ(20, 0.5), "grosse": _champ(40, 2.0)}, "tasmax", "Essai é", tmp_path / "d" / "a.png")
    pixels = image.imread(f)[..., :3]
    assert f.stat().st_size > 20_000
    h, l = pixels.shape[:2]
    gauche, droite = pixels[int(h * 0.7), int(l * 0.3)], pixels[int(h * 0.7), int(l * 0.72)]
    assert gauche[2] > droite[2] + 0.2                          # 20 °C est clair, 40 °C est rouge foncé : même échelle


def test_echelle_centree_et_pluie_positive():
    v = _champ(5)
    v[0, 0] = -1
    b = cartes._bornes([v], "changement_pr", None)
    assert b[0] == -b[-1]
    assert cartes._bornes([_champ(0.0)], "pr", None).min() >= 0


def test_erreurs_claires(tmp_path):
    with pytest.raises(ValueError, match="Style inconnu"):
        cartes.carte({"a": _champ(1)}, "vent", "x", tmp_path / "a.png")
    with pytest.raises(ValueError, match="Rien à dessiner"):
        cartes.carte({"a": _champ(np.nan)}, "tasmax", "x", tmp_path / "a.png")


def test_zones_et_cycles(tmp_path):
    assert cartes.carte_zones(points_utiles(), tmp_path / "z.png").stat().st_size > 30_000
    mois = xr.DataArray(np.arange(12.0), dims="month", coords={"month": range(1, 13)})
    courbes = {s: mois for s in ("ERA5", *charger_config()["modeles_candidats"])}
    f = cartes.cycles_annuels({"tasmax": courbes, "pr": courbes}, {("MIROC6", "tasmax")}, tmp_path / "c.png")
    assert f.stat().st_size > 30_000

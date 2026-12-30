"""Petites données fabriquées, partagées par les tests. Aucun réseau, aucun fichier volumineux."""
import os

import numpy as np
import pytest
import xarray as xr

from src.agents import collecteur
from src.llm import compteur, fournisseur

LAT = np.array([31.0, 31.25, 31.5])
LON = np.array([-8.0, -7.75, -7.5])


def dates(debut, fin):
    return xr.date_range(f"{debut}-01-01T12", f"{fin}-12-31T12", freq="D", calendar="noleap", use_cftime=True)


def cube(valeurs, temps, unite, nom):
    return xr.DataArray(np.asarray(valeurs, dtype="float32"), dims=("time", "lat", "lon"), name=nom,
                        coords={"time": temps, "lat": LAT, "lon": LON}, attrs={"units": unite})


def temperature(debut, fin, decalage=0.0, sd=2.0, graine=0):
    t = dates(debut, fin)
    saison = 8 * np.sin(2 * np.pi * (np.arange(len(t)) % 365 - 100) / 365)
    bruit = np.random.default_rng(graine).normal(0, sd, (len(t), 3, 3))
    return cube(22 + saison[:, None, None] + decalage + bruit, t, "degC", "tasmax")


def pluie(debut, fin, facteur=1.0, prob=0.15, echelle=7.0, graine=0):
    t = dates(debut, fin)
    rng = np.random.default_rng(graine)
    v = facteur * rng.gamma(0.7, echelle, (len(t), 3, 3)) * (rng.random((len(t), 3, 3)) < prob)
    return cube(v, t, "mm/d", "pr")


@pytest.fixture(autouse=True)
def _compteur_a_part(monkeypatch, tmp_path):
    """Les tests ne touchent pas au vrai compteur de demandes à Gemini."""
    monkeypatch.setattr(compteur, "FICHIER", tmp_path / "limites_gemini.json")


@pytest.fixture(autouse=True)
def _sans_les_vraies_cles(monkeypatch, tmp_path):
    """Les tests ne lisent jamais les clés de cet ordinateur : ni le fichier .env, ni les variables de Windows."""
    monkeypatch.setattr(fournisseur, "FICHIER_ENV", tmp_path / "env_absent")
    for nom in [n for n in os.environ if n.startswith("GEMINI_API_KEY")]:
        monkeypatch.delenv(nom)


@pytest.fixture(autouse=True)
def _sans_selection_gelee(monkeypatch, tmp_path):
    """Les tests ne dépendent pas du choix final enregistré sur cet ordinateur."""
    monkeypatch.setattr(collecteur, "SELECTION_FINALE", tmp_path / "selection_absente.json")


@pytest.fixture(scope="session")
def fabrique():
    class F:
        pass

    F.temperature, F.pluie, F.cube, F.dates = staticmethod(temperature), staticmethod(pluie), staticmethod(cube), staticmethod(dates)
    return F

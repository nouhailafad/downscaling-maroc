"""Préparation : écriture sûre, reprise, fichiers refusés, sur un petit projet fabriqué."""
import os
import shutil

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from test_qualite import modele

from src.config import charger_config
from src.donnees import manifeste as mf
from src.donnees.preparation import chemin_prepare, ecrire_netcdf, ouvrir_prepare


@pytest.fixture
def projet(tmp_path, monkeypatch):
    """Deux années d'ERA5, deux modèles, un futur. Mêmes noms de fichiers que le vrai projet."""
    c = charger_config()
    monkeypatch.setitem(c["periodes"], "passe", [2001, 2002])
    monkeypatch.setitem(c["periodes"], "futurs", {"2081-2082": [2081, 2082]})
    monkeypatch.setitem(c, "scenarios", ["ssp585"])
    monkeypatch.setitem(c, "variables", ["tasmax", "pr"])
    monkeypatch.setitem(c, "modeles_candidats", {"A": {}, "B": {}})
    for module in ("src.donnees.manifeste", "src.donnees.preparation", "src.config"):
        monkeypatch.setattr(f"{module}.dossier_donnees", lambda: tmp_path)
    brut = tmp_path / "brut"
    (brut / "era5").mkdir(parents=True)
    (brut / "cmip6").mkdir()
    for v in ("tasmax", "pr"):
        for y in (2001, 2002):
            modele(v, y, y).to_netcdf(brut / "era5" / f"era5_{v}_{y}.nc")
        for nom in ("A", "B"):
            modele(v).to_netcdf(brut / "cmip6" / f"{nom}_{v}_historical_2001_2002.nc")
            (modele(v, 2081, 2082) + (3 if v == "tasmax" else 0)).assign_attrs(modele(v).attrs).to_netcdf(
                brut / "cmip6" / f"{nom}_{v}_ssp585_2081_2082.nc")
    return brut


def test_tout_est_prepare_puis_rien_n_est_refait(projet):
    m = mf.construire_manifeste()
    assert len(m) == 12 and set(m.statut) == {"ok"} and m.attrs["refaits"] == 12
    era5 = ouvrir_prepare("ERA5", "tasmax")
    assert era5.sizes["time"] == 730 and era5.attrs["units"] == "degC" and era5.dtype == "float32"
    np.testing.assert_allclose(era5.values[365:], modele("tasmax", 2002, 2002).values)      # la 2e année est à sa place
    assert era5.indexes["time"].equals(modele().indexes["time"])
    assert ouvrir_prepare("ERA5", "pr", debut=2002, fin=2002).sizes["time"] == 365
    assert mf.construire_manifeste().attrs["refaits"] == 0


def test_seul_le_fichier_change_est_refait(projet):
    mf.construire_manifeste()
    chemin = projet / "cmip6" / "A_pr_ssp585_2081_2082.nc"
    os.utime(chemin, (1, 1))
    assert mf.construire_manifeste().attrs["refaits"] == 1
    chemin_prepare("B", "pr", "historical", 2001, 2002).unlink()                            # version préparée effacée
    assert mf.construire_manifeste().attrs["refaits"] == 1


def test_seuil_modifie_tout_est_recontrole(projet, monkeypatch):
    mf.construire_manifeste()
    monkeypatch.setitem(charger_config()["qualite"]["tasmax"], "max", 20.0)
    m = mf.construire_manifeste()
    assert m.attrs["refaits"] == 12 and (m[m.variable == "tasmax"].statut == "casse").all()


def test_fichier_casse_absent_et_froid(projet):
    (projet / "cmip6" / "A_tasmax_historical_2001_2002.nc").write_bytes(b"abime")
    (projet / "cmip6" / "A_pr_historical_2001_2002.nc").unlink()
    (modele("tasmax", 2081, 2082) - 4).assign_attrs(units="degC").to_netcdf(projet / "cmip6" / "B_tasmax_ssp585_2081_2082.nc")
    m = mf.construire_manifeste()
    assert mf.statut_modele(m, "A")[0] == "absent"
    assert mf.statut_modele(m, "B") == ("suspect", "tasmax ssp585 2081-2082 : SSP5-8.5 plus froid que le passé de 4,0 °C : fichiers peut-être échangés")
    with pytest.raises(ValueError, match="refusé par le contrôle qualité"):
        ouvrir_prepare("A", "tasmax")
    with pytest.raises(FileNotFoundError, match="preparer_donnees"):
        ouvrir_prepare("A", "pr")
    assert mf.construire_manifeste().attrs["refaits"] == 0                                  # un fichier cassé n'est pas repris sans fin


def test_valeurs_impossibles_visibles_seulement_sur_demande(projet):
    chaud = modele()
    chaud.values[200, 9, 8] = 70.0
    chaud.to_netcdf(projet / "cmip6" / "A_tasmax_historical_2001_2002.nc")
    mf.construire_manifeste()
    with pytest.raises(ValueError, match="70,0 °C"):
        ouvrir_prepare("A", "tasmax")
    assert float(ouvrir_prepare("A", "tasmax", accepter_casse=True).max()) == 70.0


def test_annee_era5_manquante_puis_ajoutee(projet):
    cible, reserve = projet / "era5" / "era5_pr_2002.nc", projet / "x.nc"
    shutil.move(cible, reserve)
    m = mf.construire_manifeste()
    assert list(m[(m.source == "ERA5") & (m.statut == "absent")].debut) == [2002]
    with pytest.raises(FileNotFoundError):
        ouvrir_prepare("ERA5", "pr")
    shutil.move(reserve, cible)
    mf.construire_manifeste()
    assert ouvrir_prepare("ERA5", "pr").sizes["time"] == 730


def test_copie_differente_de_l_extraction(projet):
    pd.DataFrame([dict(modele="A", variable="pr", experience="historical", debut=2001, fin=2002, empreinte="0" * 16)]).to_csv(
        projet / "cmip6" / "manifeste_extraction.csv", index=False)
    assert "copie abîmée" in mf.statut_modele(mf.construire_manifeste(), "A")[1]


def test_arret_pendant_l_ecriture(tmp_path, monkeypatch):
    cible = tmp_path / "x.nc"
    ecrire_netcdf(modele(), cible)
    avant = cible.read_bytes()

    def panne(*_, **__):
        raise OSError("disque plein")

    monkeypatch.setattr(xr.DataArray, "to_netcdf", panne)
    with pytest.raises(OSError, match="disque plein"):
        ecrire_netcdf(modele() + 1, cible)
    assert cible.read_bytes() == avant and list(tmp_path.iterdir()) == [cible]

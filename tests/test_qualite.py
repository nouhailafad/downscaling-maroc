"""Contrôle qualité : des fichiers abîmés exprès, tous détectés pour la bonne raison."""
import numpy as np
import pytest
import xarray as xr

from src.config import boite_attendue, charger_config
from src.donnees.qualite import controler, controler_fichier, nettoyer, verifier_rechauffement, zone_utile

LAT, LON = np.arange(18.0, 39.1, 1.5), np.arange(-20.0, 2.1, 1.5)


def modele(variable="tasmax", debut=2001, fin=2002):
    """Petit modèle mondial crédible : été chaud, sud chaud, un peu de pluie."""
    t = xr.date_range(f"{debut}-01-01T12", f"{fin}-12-31T12", freq="D", calendar="noleap", use_cftime=True)
    forme = (len(t), len(LAT), len(LON))
    rng = np.random.default_rng(0)
    if variable == "tasmax":
        saison = -9 * np.cos(2 * np.pi * (np.arange(len(t)) % 365 - 15) / 365)
        v = 26 + saison[:, None, None] - 0.5 * (LAT - 28)[None, :, None] + rng.normal(0, 1, forme)
    else:
        v = rng.gamma(0.5, 3, forme) * (rng.random(forme) < 0.3)
    return xr.DataArray(v.astype("float32"), dims=("time", "lat", "lon"), name=variable,
                        coords={"time": t, "lat": LAT, "lon": LON}, attrs={"units": {"tasmax": "degC", "pr": "mm/d"}[variable]})


@pytest.mark.parametrize("variable", ["tasmax", "pr"])
def test_bon_fichier(variable):
    r = controler(modele(variable), variable, 2001, 2002)
    assert (r.statut, r.raisons, r.exploitable) == ("ok", [], True)
    assert r.mesures["max_utile"] <= r.mesures["max"]


def _point(da, lat, lon, valeur):
    da = da.copy()
    i, j = int(abs(LAT - lat).argmin()), int(abs(LON - lon).argmin())
    da.values[200, i, j] = valeur
    return da


@pytest.mark.parametrize("nom, abimer, mot", [
    ("kelvins étiquetés °C", lambda d: d + 273.15, "kelvins"),
    ("année manquante", lambda d: d.isel(time=slice(0, 365)), "365 jours trouvés, 730 attendus"),
    ("mauvaise période", lambda d: d.assign_coords(time=modele(debut=2003, fin=2004).time), "période 2003-2004"),
    ("dates doublées", lambda d: d.isel(time=[0, *range(729)]), "en double"),
    ("dates en désordre", lambda d: d.isel(time=slice(None, None, -1)), "désordre"),
    ("vides", lambda d: d.where(d.time.dt.dayofyear != 40), "vide(s)"),
    ("tout vide", lambda d: d * np.nan, "vide(s)"),
    ("grille trop petite", lambda d: d.sel(lat=slice(25, 39)), "grille trop petite"),
])
def test_structure_cassee(nom, abimer, mot):
    r = controler(abimer(modele()), "tasmax", 2001, 2002)
    assert r.statut == "casse" and not r.exploitable
    assert mot in " ".join(r.raisons)


def test_latitudes_inversees_et_saisons_inversees():
    bon = modele()
    r = controler(bon.copy(data=bon.values[:, ::-1]), "tasmax", 2001, 2002)
    assert r.statut == "casse" and "latitudes inversées" in r.raisons[0]
    r = controler(bon.copy(data=np.roll(bon.values, 182, axis=0)), "tasmax", 2001, 2002)
    assert r.statut == "casse" and "juillet" in r.raisons[0]


def test_valeur_impossible_le_lieu_decide():
    dedans = controler(_point(modele(), 31.5, -8.0, 66.1), "tasmax", 2001, 2002)       # comme MIROC6
    assert dedans.statut == "casse" and dedans.exploitable
    assert "66,1 °C" in dedans.raisons[0] and "Marrakech-Haut Atlas" in dedans.raisons[0]
    dehors = controler(_point(modele(), 19.5, 1.0, 66.1), "tasmax", 2001, 2002)
    assert dehors.statut == "suspect" and "hors de la zone utile" in dehors.raisons[0]


def test_pluie_negative_et_unite():
    minuscule = controler(_point(modele("pr"), 31.5, -8.0, -1e-7), "pr", 2001, 2002)
    assert minuscule.statut == "ok"
    assert float(nettoyer(_point(modele("pr"), 31.5, -8.0, -1e-7), "pr").min()) == 0.0
    assert controler(_point(modele("pr"), 31.5, -8.0, -2.0), "pr", 2001, 2002).statut == "casse"
    r = controler(modele("pr") / 86400, "pr", 2001, 2002)                              # kg/m²/s étiquetés mm/jour
    assert r.statut == "casse" and "unité" in r.raisons[0]


def test_moyennes_inhabituelles():
    assert controler(modele() + 16, "tasmax", 2001, 2002).statut == "suspect"
    assert "mm par an" in controler(modele("pr") * 12, "pr", 2001, 2002).raisons[0]


def test_fichier_illisible_ou_modifie(tmp_path):
    faux = tmp_path / "a.nc"
    faux.write_bytes(b"ceci n'est pas du NetCDF")
    r, da = controler_fichier(faux, "tasmax", 2001, 2002)
    assert (r.statut, da) == ("casse", None) and "illisible" in r.raisons[0]
    bon = tmp_path / "b.nc"
    modele().to_netcdf(bon)
    assert controler_fichier(bon, "tasmax", 2001, 2002)[0].statut == "ok"
    assert "copie abîmée" in controler_fichier(bon, "tasmax", 2001, 2002, "0123456789abcdef")[0].raisons[0]
    assert "illisible" in controler_fichier(bon, "pr", 2001, 2002)[0].raisons[0]          # variable absente


def test_futur_plus_froid():
    assert verifier_rechauffement({"moyenne_utile": 25.0}, {"moyenne_utile": 28.0}) is None
    assert "3,0 °C" in verifier_rechauffement({"moyenne_utile": 28.0}, {"moyenne_utile": 25.0})


def test_zone_utile_contient_toutes_les_zones():
    utile = zone_utile(modele())
    for z in charger_config()["zones"].values():
        lat0, lat1, lon0, lon1 = z["boite"]
        assert bool(utile.sel(lat=slice(lat0 - 1.5, lat1 + 1.5), lon=slice(lon0 - 1.5, lon1 + 1.5)).all())
    assert not bool(utile.sel(lat=18, lon=1))


def test_boite_selon_le_mode(monkeypatch):
    assert boite_attendue() == [21.0, 36.0, -17.0, -1.0]
    monkeypatch.setenv("MODE_DONNEES", "synthetiques")
    assert boite_attendue() == [30.75, 33.75, -9.0, -6.0]

"""Contrôle des réglages, de la figure et du notebook d'extraction (sans réseau)."""
import json

import numpy as np
import pandas as pd
import pytest
import xarray as xr

from src.config import RACINE, charger_config
from src.rapport.figures import tracer_series


def test_config_coherente():
    c = charger_config()
    assert sum(c["validation"]["poids"].values()) == pytest.approx(1.0)
    b, g = c["boite_extraction"], c["grille"]
    assert b["lat_min"] <= g["lat_min"] - 2.5 and b["lon_max"] >= g["lon_max"] + 2.5
    for z in c["zones"].values():
        lat0, lat1, lon0, lon1 = z["boite"]
        assert g["lat_min"] <= lat0 < lat1 <= g["lat_max"] and g["lon_min"] <= lon0 < lon1 <= g["lon_max"]
    s = [m["sensibilite"] for m in c["modeles_candidats"].values()]
    assert min(s) < 2.7 and max(s) > 4


def test_figure_creee_avec_deux_periodes_separees(tmp_path):
    ans = [*range(2041, 2061), *range(2081, 2101)]
    t = pd.DataFrame({m: np.linspace(20, 24, 40) + i for i, m in enumerate("ab")}, index=ans)
    f = tracer_series({"ssp245": t, "ssp585": t + 1}, 19.0, "Essai", "°C", tmp_path / "f.png")
    assert f.stat().st_size > 10_000


def _fonctions_du_notebook(tmp_path):
    nb = json.loads((RACINE / "notebooks" / "extraction_colab.ipynb").read_text(encoding="utf-8"))
    code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    espace = {}
    reglages = next(c for c in code if "BOITE = dict" in c).replace("/content/drive/MyDrive/downscaling_maroc", str(tmp_path / "drive").replace("\\", "/"))
    exec(reglages, espace)
    exec(next(c for c in code if "def extraire" in c).replace('Path("/tmp")', f'Path(r"{tmp_path}")'), espace)
    return espace


def test_notebook_extrait_un_faux_modele_mondial(tmp_path):
    f = _fonctions_du_notebook(tmp_path)
    c = charger_config()
    assert f["BOITE"] == c["boite_extraction"] and f["MEMBRE"] == c["membre"]
    t = xr.date_range("2008-01-01T12", "2011-12-31T12", freq="D", calendar="noleap", use_cftime=True)
    lat, lon = np.arange(-88.0, 89, 4), np.arange(0.0, 360, 4)
    v = np.broadcast_to(lon.astype("f4"), (len(t), len(lat), len(lon)))
    ds = xr.DataArray(v, dims=("time", "lat", "lon"), coords={"time": t, "lat": lat, "lon": lon}, attrs={"units": "K"}).to_dataset(name="tasmax")
    ds.chunk(time=400).to_zarr(tmp_path / "v2.zarr")
    (ds * 0).chunk(time=400).to_zarr(tmp_path / "v1.zarr")
    base = dict(source_id="M", experiment_id="historical", variable_id="tasmax", table_id="day", member_id="r1i1p1f1")
    pd.DataFrame([{**base, "version": 20200101, "zstore": str(tmp_path / "v2.zarr")},
                  {**base, "version": 20180101, "zstore": str(tmp_path / "v1.zarr")}]).to_csv(tmp_path / "cat.csv", index=False)
    cat = f["lire_catalogue"](str(tmp_path / "cat.csv"))
    d = dict(modele="M", variable="tasmax", experience="historical", debut=2009, fin=2010)
    assert f["extraire"](cat, **d) == "extrait"
    assert f["extraire"](cat, **d) == "déjà présent"
    with xr.open_dataset(f["SORTIE"] / "M_tasmax_historical_2009_2010.nc") as r:
        assert r.sizes["time"] == 730
        assert float(r.lon.min()) >= -20 and float(r.lon.max()) <= 2
        assert float(r.tasmax.sel(lon=-8.0).mean()) == 352.0       # bonne version, longitude bien convertie
        assert r.tasmax.attrs["units"] == "K"
    assert len(pd.read_csv(f["SORTIE"] / "manifeste_extraction.csv")) == 1
    with pytest.raises(ValueError, match="attendus"):
        f["extraire"](cat, **{**d, "fin": 2014})


def test_demande_extraction_valide():
    d = json.loads((RACINE / "notebooks" / "demande_extraction.json").read_text(encoding="utf-8"))["extractions"]
    c = charger_config()
    assert d[0]["modele"] == c["modele_socle"] and len(d) == 24
    assert {x["modele"] for x in d} == set(c["modeles_candidats"])

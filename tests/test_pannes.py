"""Les six pannes, en petit : vrais agents, vrais PDF, petites données. Et surtout : les vraies données ne changent jamais."""
import json
import os
import shutil
import sys
import textwrap

import pandas as pd
import pytest
import xarray as xr
from test_downscaler_agent import PR, TASMAX
from test_preparation import projet  # noqa: F401
from test_scenarios import installer

from evaluation import pannes
from src.agents import collecteur, downscaler
from src.config import RACINE, dossier_donnees
from src.donnees import manifeste as mf
from src.llm import fournisseur


@pytest.fixture
def petites_donnees(monkeypatch):
    installer(monkeypatch.setattr)
    monkeypatch.setattr(fournisseur, "ATTENTES_S", (0.01, 0.01, 0.01))


@pytest.fixture
def temoin(petites_donnees, tmp_path):
    return pannes.lancer("temoin", tmp_path)


@pytest.fixture
def donnees(tmp_path):
    source = tmp_path / "vraies"
    for nom, texte in (("prepare/a.nc", "aaa"), ("brut/cmip6/b.nc", "bbb"), ("corrige/validation_a.json", "{}"), ("corrige/gros.nc", "x" * 50)):
        (source / nom).parent.mkdir(parents=True, exist_ok=True)
        (source / nom).write_text(texte)
    return source


# --- la copie

def test_les_vraies_donnees_ne_changent_pas(donnees, tmp_path):
    copie, avant = tmp_path / "copie", pannes.empreinte(donnees)
    pannes.copier_donnees(donnees, copie)
    assert sorted(p.name for p in copie.rglob("*") if p.is_file()) == ["a.nc", "b.nc", "validation_a.json"]      # pas les grosses séries
    assert (copie / "prepare/a.nc").stat().st_mtime_ns == (donnees / "prepare/a.nc").stat().st_mtime_ns         # les calculs gardés restent valables
    (copie / "prepare/a.nc").unlink()
    (copie / "brut/cmip6/b.nc").write_text("abîmé")
    assert pannes.empreinte(donnees) == avant
    assert pannes.remettre(donnees, copie) == ["brut/cmip6/b.nc", "prepare/a.nc"] and pannes.remettre(donnees, copie) == []
    assert (copie / "brut/cmip6/b.nc").read_text() == "bbb"


def test_l_empreinte_voit_tout_changement(donnees):
    avant = pannes.empreinte(donnees)
    os.utime(donnees / "corrige/gros.nc", (1, 1))
    assert pannes.empreinte(donnees) != avant


def test_disque_plein(donnees, tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "disk_usage", lambda _: type("D", (), {"free": 3})())
    with pytest.raises(OSError, match="Pas assez de place"):
        pannes.copier_donnees(donnees, tmp_path / "copie")
    assert not (tmp_path / "copie").exists()


def test_tout_le_projet_lit_la_copie_puis_revient(tmp_path):
    avant = dossier_donnees()
    with pytest.raises(ZeroDivisionError), pannes.donnees_dans(tmp_path):
        assert dossier_donnees() == tmp_path and mf.chemin_manifeste().parent.parent == tmp_path
        1 / 0  # noqa: B018
    assert dossier_donnees() == avant and "COPIE_DONNEES" not in os.environ


# --- 1 et 2 : données abîmées

def test_des_kelvins_etiquetes_celsius_sont_refuses(projet, monkeypatch):  # noqa: F811
    monkeypatch.setattr(pannes, "VARIABLE", "tasmax")
    mf.construire_manifeste()
    chemin = projet / "cmip6" / "A_tasmax_ssp585_2081_2082.nc"
    with xr.open_dataset(chemin) as ds:
        ds = ds.load()
    ds["tasmax"] = (ds.tasmax + 273.15).assign_attrs(units="K")
    ds.to_netcdf(chemin)
    pd.DataFrame([{"modele": "A", "variable": "tasmax", "experience": "ssp585", "debut": 2081, "fin": 2082, "empreinte": "ancienne"}]).to_csv(projet / "cmip6" / "manifeste_extraction.csv", index=False)
    assert pannes.etiqueter_en_celsius(chemin) > 250
    m = mf.construire_manifeste()
    ligne = m[(m.source == "A") & (m.variable == "tasmax") & (m.experience == "ssp585")].iloc[0]
    assert ligne.statut == "casse" and "kelvins, étiquetés °C" in ligne.raisons
    assert not (projet.parent / "prepare" / chemin.name).exists() and (projet.parent / "prepare" / "B_tasmax_ssp585_2081_2082.nc").exists()
    assert collecteur._pourquoi_refuse(m, "A").startswith("fichier refusé au contrôle, moyenne de")


def test_l_alerte_donne_la_raison_du_remplacement(petites_donnees):
    t = collecteur.lire_candidats()
    s, _ = collecteur.choisir_par_regle(t, 5)
    t.loc[t.modele == "EC-Earth3", ["statut", "raisons"]] = ["absent", "un fichier de données manque"]
    _, alertes = collecteur.remplacer(s.model_dump(), t, ["EC-Earth3"])
    assert alertes[0].startswith("Modèle remplacé : EC-Earth3 → ") and alertes[0].endswith("Raison : un fichier de données manque.")


# --- 3 : service occupé

def test_service_occupe(temoin, tmp_path):
    c = pannes.jouer("3", tmp_path, temoin)
    assert c.problemes == [] and c.verdict == "réparée"
    assert c.observe[0].startswith("9 demandes refusées")                         # 4 pour la première étape, puis une seule par étape


# --- 4 : méthode refusée

@pytest.mark.parametrize("variable, tableau, methode, barriere, attendu", [
    ("tasmax", TASMAX, "BCSD", "signal déformé de 2,00 °C, limite 0,30", "Température : méthode QDM refusée (signal déformé de 2,00 °C, limite 0,30). BCSD est utilisée"),
    ("pr", PR, "EQM", "OK", "Pluie : méthode QDM écartée. EQM est utilisée"),
])
def test_une_autre_methode_est_toujours_annoncee(variable, tableau, methode, barriere, attendu):
    t = tableau.copy()
    t.loc[t.methode == "QDM", "barrieres"] = barriere
    assert downscaler._alerte_autre_methode(t, methode, variable)[0].startswith(attendu)
    assert downscaler._alerte_autre_methode(t, "QDM", variable) == []


# --- 5 : nombre inventé

def test_un_nombre_invente_n_arrive_jamais_dans_le_pdf(temoin, tmp_path):
    c = pannes.jouer("5", tmp_path, temoin)
    assert c.problemes == [] and c.verdict == "réparée" and "Chiffre interdit : 873" in " ".join(c.trace)


# --- 6 : programme tué

def test_programme_tue_de_l_exterieur(temoin, tmp_path):
    programme = textwrap.dedent(f"""
        import sys
        from pathlib import Path
        sys.path[:0] = [{str(RACINE)!r}, {str(RACINE / 'tests')!r}]
        from test_scenarios import installer
        installer(setattr)
        from src.agents import collecteur
        collecteur.SELECTION_FINALE = Path(sys.argv[1]) / "absente.json"
        from evaluation.pannes import victime
        victime(Path(sys.argv[1]))
    """)
    c = pannes.jouer("6", tmp_path, temoin, commande=[sys.executable, "-c", programme])
    assert c.problemes == [] and c.verdict == "réparée"
    assert "Un autre programme a repris" in c.observe[0]


def test_un_programme_qui_meurt_trop_tot_est_un_echec(temoin, tmp_path):
    c = pannes.jouer("6", tmp_path, temoin, commande=[sys.executable, "-c", "raise SystemExit('trop tôt')"])
    assert c.verdict == "échec" and "n'est pas arrivé au Downscaler" in c.problemes[0]


# --- le juge doit savoir dire non

def test_des_nombres_differents_sans_un_mot_sont_un_echec(temoin, tmp_path, monkeypatch):
    c = pannes.Constat("0", "", "")
    e = pannes.lancer("autre", tmp_path)
    e.etat["faits"][0]["valeur"] += 1
    monkeypatch.setattr(pannes, "reprendre", lambda *a, **k: e.situation)
    monkeypatch.setattr(pannes, "texte_du_pdf", lambda _: "")
    monkeypatch.setitem(e.etat, "statut", "publie")
    pannes.conclure(c, e, temoin)
    assert c.verdict == "échec" and c.problemes == ["les nombres changent et le rapport ne le dit pas"]


def test_une_alerte_absente_du_pdf_est_un_echec(temoin, tmp_path):
    c = pannes.Constat("0", "", "")
    pannes.conclure(c, pannes.lancer("autre", tmp_path), temoin, ("Modèle remplacé",))
    assert c.verdict == "échec" and len(c.problemes) == 2


def test_un_plantage_est_un_constat(temoin, tmp_path, monkeypatch):
    monkeypatch.setitem(pannes.PANNES, "1", ("x", "y", lambda *a: 1 / 0))
    c = pannes.jouer("1", tmp_path, temoin)
    assert c.verdict == "échec" and "ZeroDivisionError" in c.problemes[0] and json.dumps(c.__dict__)

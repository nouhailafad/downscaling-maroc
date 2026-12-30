"""Incertitude : des cas dont on connaît la réponse, puis les vrais nombres par un autre chemin."""
import itertools

import numpy as np
import pandas as pd
import pytest

from src.config import RACINE
from src.rapport import faits as module
from src.science import indices
from src.science import incertitude as i
from test_faits import CHOIX, CINQ, plan


def un_cube(modele=0.0, scenario=0.0, methode=0.0, melange=0.0):
    m, s, k = np.meshgrid(np.arange(5), np.arange(2), np.arange(3), indexing="ij")
    return 3 + modele * m + scenario * s + methode * k + melange * (m - 2) * (s - 0.5) * (k - 1)


@pytest.mark.parametrize("source", ["modele", "scenario", "methode"])
def test_une_seule_source(source):
    p = i.parts_de_variance(un_cube(**{source: 2.0}))
    assert p[source] == pytest.approx(1) and i.source_dominante(p) == source and i.nettement_devant(p)


def test_combinaisons_seules():
    p = i.parts_de_variance(un_cube(melange=1.0))
    assert p["combinaisons"] == pytest.approx(1)


def test_exemple_de_la_fiche_huit_nombres():
    """2 modèles × 2 scénarios × 2 méthodes. Moyennes : modèles 2 et 4, scénarios 2,5 et 3,5, méthodes 3 et 3."""
    c = np.array([[[1.5, 1.5], [2.5, 2.5]], [[3.5, 3.5], [4.5, 4.5]]])
    p = i.parts_de_variance(c)
    assert p == pytest.approx({"modele": 0.8, "scenario": 0.2, "methode": 0.0, "combinaisons": 0.0})


def test_somme_toujours_un_et_pourcents_toujours_cent():
    rng = np.random.default_rng(0)
    for _ in range(200):
        p = i.parts_de_variance(rng.normal(size=(rng.integers(2, 6), 2, rng.integers(2, 4))))
        assert sum(p.values()) == pytest.approx(1) and min(p.values()) >= 0
        assert sum(i.en_pourcents(p).values()) == 100 and all(abs(i.en_pourcents(p)[s] - 100 * p[s]) < 1 for s in p)


def test_valeurs_egales_sans_division_par_zero():
    assert i.parts_de_variance(np.full((5, 2, 3), 4.2)) is None
    with pytest.raises(ValueError, match="sans vide"):
        i.parts_de_variance(np.full((5, 2, 3), np.nan))


def test_l_unite_ne_change_pas_la_part():
    x = np.random.default_rng(1).normal(size=(5, 2, 3))
    assert i.parts_de_variance(x) == pytest.approx(i.parts_de_variance(1000 * x + 7))


def valeurs_de_reference():
    v = {}
    for r in pd.read_csv(RACINE / "evaluation" / "changements_reference.csv").itertuples():
        v.setdefault((r.indicateur, r.zone, r.periode, r.scenario), {})[r.modele, r.methode] = (r.changement, r.unite)
    return v


def test_vrais_resultats_recalcules_autrement():
    """La même décomposition, écrite avec des sommes simples sur le tableau de référence."""
    v, p = valeurs_de_reference(), plan()
    lignes = i.bilan_des_parts(v, p.variables, p.indicateurs, p.zones, p.periodes, CINQ, p.scenarios)
    assert [(x["variable"], x["periode"], x["dominante"]) for x in lignes] == [
        ("tasmax", "2041-2060", "modele"), ("tasmax", "2081-2100", "scenario"), ("pr", "2041-2060", "modele"), ("pr", "2081-2100", "modele")]
    assert all(x["dominante_sans_eqm"] == x["dominante"] and x["nette"] for x in lignes)
    parts = []
    for code, zone in itertools.product(("PRtot", "R1", "CDD", "RX1"), p.zones):
        t = pd.DataFrame([(m, s, k, v[code, zone, "2081-2100", s][m, k][0]) for m in CINQ for s in p.scenarios for k in ("EQM", "QDM", "BCSD")], columns=list("mskx"))
        parts.append(t.groupby("m").x.mean().var(ddof=0) / t.x.var(ddof=0))
    assert lignes[3]["parts"]["modele"] == pytest.approx(np.mean(parts))


def test_pas_de_comparaison_possible():
    v, p = valeurs_de_reference(), plan()
    arguments = (p.variables, p.indicateurs, p.zones, p.periodes)
    assert i.bilan_des_parts(v, *arguments, CINQ[:1], p.scenarios) == [] and i.bilan_des_parts(v, *arguments, CINQ, ["ssp245"]) == []
    seule = {c: {k: y for k, y in x.items() if k[1] == "QDM"} for c, x in v.items()}
    assert i.bilan_des_parts(seule, *arguments, CINQ, p.scenarios) == []


# --- les quinze valeurs

def test_quinze_valeurs_et_une_methode_en_panne(monkeypatch):
    p = plan(["oriental"], ["pr"], scenarios=("ssp585",))
    v = valeurs_de_reference()

    def lire(modele, variable, methode, reglages=None):
        if methode == "BCSD" and panne:
            raise OSError("BCSD absente")
        return {c: x[modele, methode] for c, x in v.items()}
    monkeypatch.setattr(module, "changements_par_zone", lire)
    panne = False
    toutes = module.valeurs_des_modeles(p, CINQ, CHOIX)
    assert all(len(x) == 15 for x in toutes.values()) and {c[3] for c in toutes} == {"ssp245", "ssp585"}
    assert module.methodes_absentes(toutes, p.variables) == []
    panne = True                                                             # le modèle n'est pas accusé : la méthode est seulement absente
    toutes = module.valeurs_des_modeles(p, CINQ, CHOIX)
    assert all(len(x) == 10 for x in toutes.values()) and "la pluie ne compte pas la méthode BCSD" in module.methodes_absentes(toutes, p.variables)[0]
    with pytest.raises(module.ModeleEnPanne):
        module.valeurs_des_modeles(p, CINQ, {"pr": {"methode": "BCSD", "reglage": None}})


def test_petit_fichier_relu_puis_repare(monkeypatch, tmp_path):
    appels = []
    monkeypatch.setattr(indices, "_chemin", lambda nom, cle: tmp_path / f"{nom}.nc")
    monkeypatch.setattr(indices, "_cle", lambda *a: "c")
    monkeypatch.setattr(indices, "calculer_indices", lambda *a, **k: appels.append(a) or {n: None for n in ("passe", *(f"{s}_{p}" for s in ("ssp245", "ssp585") for p in ("2021_2040", "2041_2060", "2061_2080", "2081_2100")))})
    monkeypatch.setattr(indices, "changement", lambda p, f, code, zone, *a: indices.Changement(code, zone, 1, 3, 2.0, "°C"))
    a = indices.changements_par_zone("X", "tasmax", "QDM")
    assert indices.changements_par_zone("X", "tasmax", "QDM") == a and len(a) == 4 * 6 * 4 * 2 and len(appels) == 1
    next(tmp_path.glob("*.json")).write_text("{abîmé", encoding="utf-8")
    assert indices.changements_par_zone("X", "tasmax", "QDM") == a and len(appels) == 2

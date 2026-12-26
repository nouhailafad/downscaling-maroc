"""Les faits : valeur, intervalle, accord, affichage français et choix par section."""
import numpy as np
import pytest

from src.agents.contrats import ETAPES, Plan, variable_de
from src.config import charger_config
from src.rapport import faits as module
from src.rapport.faits import (
    ModeleEnPanne, afficher, decrire_faits, fabriquer_faits, faits_de_section, juger, mode_emploi, noeud_faits, remplacer_etiquettes, sens,
)
from test_controle import FAITS, LOIN, PRES, fait

E = "\u00a0"
CINQ = ["EC-Earth3", "GFDL-ESM4", "MPI-ESM1-2-HR", "NorESM2-MM", "IPSL-CM6A-LR"]
CHOIX = {v: {"methode": "QDM", "reglage": None} for v in ("tasmax", "pr")}


def plan(zones=None, variables=("tasmax", "pr"), periodes=(PRES, LOIN), scenarios=("ssp245", "ssp585"), indicateurs=None):
    c = charger_config()
    return Plan(hors_perimetre=False, raison_hors_perimetre="", zones=zones or list(c["zones"]), variables=list(variables), scenarios=list(scenarios),
                periodes=list(periodes), etapes=list(ETAPES), hypotheses=[], justification="t",
                indicateurs=indicateurs or [i for v in variables for i in c["indicateurs_par_variable"][v]])


def selection(modeles):
    return {"retenus": [{"modele": m} for m in modeles]}


def fausses_valeurs(p, modeles, fonction=lambda i, cle: 1.0 + i):
    unites = {"TXmoy": "°C", "TXx": "°C", "PRtot": "%", "RX1": "%"}
    return {cle: {(m, "QDM"): (fonction(i, cle), unites.get(cle[0], "jours")) for i, m in enumerate(modeles)}
            for cle in ((i, z, q, s) for i in p.indicateurs for z in p.zones for q in p.periodes for s in p.scenarios)}


# --- fabrication

def test_un_fait_par_combinaison_dans_un_ordre_fixe():
    p = plan()
    f = fabriquer_faits(p, selection(CINQ), CHOIX, fausses_valeurs(p, CINQ))
    assert len(f) == 6 * 8 * 2 * 2 and [x.id for x in f[:2]] == ["F001", "F002"] and f[-1].id == "F192"
    a_l_envers = dict(reversed(fausses_valeurs(p, CINQ).items()))
    assert fabriquer_faits(p, selection(CINQ), CHOIX, a_l_envers) == f


def test_mediane_intervalle_accord():
    p = plan(["oriental"], ["tasmax"], [LOIN], ["ssp585"], ["TXmoy"])
    f = fabriquer_faits(p, selection(CINQ), CHOIX, fausses_valeurs(p, CINQ))[0]           # 1, 2, 3, 4, 5
    assert (f.valeur, f.borne_basse, f.borne_haute, f.accord, f.etiquette) == (3.0, 1.4, 4.6, "5/5", "solide")


def test_un_seul_modele_sans_intervalle():
    p = plan(["oriental"], ["tasmax"], [LOIN], ["ssp585"], ["TXmoy"])
    f = fabriquer_faits(p, selection(CINQ[:1]), CHOIX, fausses_valeurs(p, CINQ[:1]))[0]
    assert f.borne_basse is None and f.accord is None and f.etiquette == "un_seul_modele" and afficher(f) == f"1,0{E}°C"


def test_autres_methodes_dans_l_intervalle_seulement():
    """La valeur vient de la méthode choisie, l'intervalle de toutes."""
    p = plan(["oriental"], ["tasmax"], [LOIN], ["ssp585"], ["TXmoy"])
    v = fausses_valeurs(p, CINQ)
    cle = next(iter(v))
    v[cle] |= {(m, "EQM"): (10.0, "°C") for m in CINQ}
    f = fabriquer_faits(p, selection(CINQ), CHOIX, v)[0]
    assert f.valeur == 3.0 and f.accord == "5/5" and f.borne_haute == 10.0


@pytest.mark.parametrize("valeurs, basse, haute, attendu", [
    ([1, 2, 3, 4, 5], 1, 5, ("5/5", "solide")), ([-1, 2, 3, 4, 5], 0.2, 5, ("4/5", "solide")), ([-1, 2, 3, 4, 5], -0.4, 5, ("4/5", "moyen")),
    ([-1, -2, 3, 4, 5], -2, 5, ("3/5", "fragile")), ([-1, 2, 3, 4], -1, 4, ("3/4", "fragile")), ([1, 2, 3], 1, 3, ("3/3", "solide")),
    ([-3, -2, -1], -3, -1, ("3/3", "solide")), ([0, 0, 0], 0, 0, ("3/3", "moyen")),
])
def test_accord_et_etiquette(valeurs, basse, haute, attendu):
    assert juger(valeurs, basse, haute) == attendu


def test_valeur_vide_ou_unites_melangees_refusees():
    p = plan(["oriental"], ["tasmax"], [LOIN], ["ssp585"], ["TXmoy"])
    with pytest.raises(ValueError, match="Valeur vide"):
        fabriquer_faits(p, selection(CINQ), CHOIX, fausses_valeurs(p, CINQ, lambda i, _: np.nan if i == 2 else 1.0))
    v = fausses_valeurs(p, CINQ)
    v[next(iter(v))][(CINQ[0], "QDM")] = (1.0, "jours")
    with pytest.raises(ValueError, match="Unités différentes"):
        fabriquer_faits(p, selection(CINQ), CHOIX, v)


# --- affichage

@pytest.mark.parametrize("i, texte", [
    (1, f"5,2{E}°C (entre 3,9 et 7,0{E}°C)"), (3, f"60{E}jours (entre 40 et 90{E}jours)"), (4, f"38{E}% (entre 20 et 62{E}%)"),
    (5, f"un changement de −6{E}% (entre −19 et +8{E}%)"), (8, f"9{E}mm (entre 2 et 15{E}mm)"),
])
def test_affichage(i, texte):
    assert afficher(FAITS[i - 1]) == texte


def test_cas_limites_de_l_affichage():
    def f(v, a, b, u="jours"):
        return fait(1, {"jours": "TX35", "%": "PRtot"}[u], "oriental", LOIN, "ssp585", v, a, b, u, "5/5", "solide")
    assert afficher(f(1.2, 0.6, 1.4)) == f"1{E}jour (entre 1 et 1{E}jour)"
    assert sens(f(0.3, 0.1, 0.4)) == "stable" and afficher(f(0.3, 0.1, 0.4)) == f"un changement presque nul (entre 0 et 0{E}jour)"
    assert sens(f(-5, -9, -0.2)) == "baisse" and afficher(f(-5, -9, -0.2, "%")) == f"5{E}% (entre 0 et 9{E}%)"          # jamais « −0 »


def test_remplacement_et_etiquette_inconnue():
    assert remplacer_etiquettes("diminue de {{F004}}.", FAITS) == f"diminue de 38{E}% (entre 20 et 62{E}%)."
    with pytest.raises(ValueError, match="F999"):
        remplacer_etiquettes("{{F999}}", FAITS)


def test_le_redacteur_ne_voit_aucune_valeur():
    texte = decrire_faits(FAITS)
    assert "5,2" not in texte and "38" not in texte and "écrire « diminue de {{F004}} »" in texte and mode_emploi(FAITS[4]) == "« les simulations montrent {{F005}} »"


# --- choix

@pytest.mark.parametrize("zones, section", [(None, "temperature"), (["oriental"], "temperature"), (None, "pluie"), (["oriental"], "resume"), (None, "incertitude")])
def test_faits_de_section(zones, section):
    p = plan(zones)
    tous = fabriquer_faits(p, selection(CINQ), CHOIX, fausses_valeurs(p, CINQ))
    f = faits_de_section(tous, section)
    assert len(f) == 12 and len({x.id for x in f}) == 12
    assert {x.scenario for x in f} == {"ssp245", "ssp585"} and {x.periode for x in f} == {PRES, LOIN}
    attendues = {"temperature": {"tasmax"}, "pluie": {"pr"}}.get(section, {"tasmax", "pr"})
    assert {variable_de(x.indicateur) for x in f} == attendues and {x.zone for x in f} == set(p.zones)


def test_petite_demande_tout_est_garde():
    p = plan(["oriental"], ["pr"], [LOIN], ["ssp585"])
    tous = fabriquer_faits(p, selection(CINQ), CHOIX, fausses_valeurs(p, CINQ))
    assert faits_de_section(tous, "pluie") == tous and faits_de_section(tous, "temperature") == []


def test_la_section_incertitude_montre_les_faits_fragiles():
    p = plan(["oriental"])
    tous = fabriquer_faits(p, selection(CINQ), CHOIX, fausses_valeurs(p, CINQ, lambda i, c: (-1.0 if i < 2 else 1.0) if c[0] in ("RX1", "VCJ") else 1.0 + i))
    choisis = faits_de_section(tous, "incertitude", 4)
    assert {f.indicateur for f in choisis} == {"RX1", "VCJ"}


# --- le nœud

def test_noeud_signale_un_modele_en_panne(monkeypatch):
    def panne(*a):
        raise ModeleEnPanne("GFDL-ESM4", OSError("x"))
    e = {"plan": plan().model_dump(), "selection": selection(CINQ), "choix_methodes": CHOIX}
    monkeypatch.setattr(module, "valeurs_des_modeles", panne)
    maj = noeud_faits(e, None)
    assert maj["modeles_casses"] == ["GFDL-ESM4"] and "faits" not in maj


def test_noeud_zone_seche(monkeypatch):
    p = plan(["sud_saharien"], ["pr"], [LOIN], ["ssp585"], ["PRtot"])
    monkeypatch.setattr(module, "valeurs_des_modeles", lambda *a: {("PRtot", "sud_saharien", LOIN, "ssp585"): {(m, k): (-9.0, "mm") for m in CINQ for k in module.METHODES_COMPAREES}})
    maj = noeud_faits({"plan": p.model_dump(), "selection": selection(CINQ), "choix_methodes": CHOIX}, None)
    assert "Sud saharien" in maj["alertes"][0] and maj["faits"][0]["unite"] == "mm"


def test_fait_recalcule_par_un_autre_chemin(fabrique, monkeypatch):
    """TXmoy d'une zone, recalculé à la main : moyenne de tous les jours, puis de la zone, pondérée par la surface."""
    import xarray as xr

    from src.donnees import masques
    from src.science import indices
    masque = masques.masque_zone("oriental")
    calcul = masques.points_utiles()
    rng = np.random.default_rng(0)
    n = int(calcul.sum())
    carte = calcul.stack(point=("lat", "lon")).reset_index("point")
    carte = carte[carte.values]

    def serie(annee, ajout):
        t = xr.date_range(f"{annee}-01-01", periods=730, calendar="noleap", use_cftime=True)
        v = (25 + ajout + rng.normal(0, 3, (730, n))).astype("float32")
        return xr.DataArray(v, dims=("time", "point"), coords={"time": t, "lat": ("point", carte.lat.values), "lon": ("point", carte.lon.values)})
    passe, futur = serie(1981, 0), serie(2081, 4)
    seuil = indices.seuil_canicule(passe)
    series = {"passe": indices.indices_annuels(passe, "tasmax", seuil), "ssp585_2081_2100": indices.indices_annuels(futur, "tasmax", seuil)}
    monkeypatch.setattr(module, "changements_par_zone", lambda *a, **k: {("TXmoy", "oriental", LOIN, s): (x.valeur, x.unite) for s in ("ssp245", "ssp585")
                                                                         for x in [indices.changement(series["passe"], series["ssp585_2081_2100"], "TXmoy", "oriental", masque, calcul)]})
    p = plan(["oriental"], ["tasmax"], [LOIN], ["ssp585"], ["TXmoy"])
    f = fabriquer_faits(p, selection(["EC-Earth3"]), CHOIX)[0]
    dedans = np.array([bool(masque.sel(lat=a, lon=o)) for a, o in zip(carte.lat.values, carte.lon.values, strict=True)])
    poids = np.cos(np.deg2rad(carte.lat.values[dedans]))
    attendu = np.average((futur.values.astype(float).mean(0) - passe.values.astype(float).mean(0))[dedans], weights=poids)
    assert f.valeur == pytest.approx(attendu, abs=1e-4)

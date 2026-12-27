"""Downscaler : le modèle de langage propose, les barrières et les vrais scores décident."""
import json

import pandas as pd
import pytest

from src.agents import downscaler
from src.agents.contrats import ChoixMethode, reglages_permis
from src.agents.controles import nombres_absents
from src.agents.downscaler import controler_choix, corriger, dominee, lire_reglage, tableau_pour_llm
from src.agents.lancement import demarrer
from src.agents.superviseur import Services
from src.config import RACINE
from src.journal import Journal, lire_trace
from src.llm.client import Budget, ClientLLM, extraire_json
from src.llm.enregistrement import FauxFournisseur
from src.llm.fournisseur import FournisseurIndisponible

COLONNES = ["methode", "biais", "distribution", "extremes", "global", "ecart_signal", "ecart_jours_humides", "maximum", "barrieres"]
REFERENCE = ("interpolation", 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 57.0, "référence")
CINQ = ["EC-Earth3", "GFDL-ESM4", "MPI-ESM1-2-HR", "NorESM2-MM", "IPSL-CM6A-LR"]


def tableau(*lignes, detail=()):
    t = pd.DataFrame([REFERENCE, *lignes], columns=COLONNES)
    t.attrs |= {"detail": [{"modele": m, "methode": k, "global": 0.5, "ecart_signal": s, "ecart_jours_humides": 0.0, "maximum": 50.0, "vides": 0}
                           for m, k, s in detail], "alertes": []}
    return t


# Les vrais scores des cinq modèles, calculés à l'étape 4.2
TASMAX = tableau(("EQM", 0.676, 0.714, 0.687, 0.693, 0.450, 0.0, 58.0, "signal déformé de 0,45 °C, limite 0,30"),
                 ("QDM", 0.674, 0.707, 0.709, 0.696, 0.000, 0.0, 57.8, "OK"), ("BCSD", 0.675, 0.699, 0.453, 0.617, 0.033, 0.0, 56.0, "OK"),
                 detail=[("NorESM2-MM", "EQM", 1.276), ("IPSL-CM6A-LR", "EQM", 0.746), ("NorESM2-MM", "QDM", 0.0), ("GFDL-ESM4", "BCSD", 0.049)])
PR = tableau(("EQM", 0.430, 0.577, 0.396, 0.471, 8.062, 1.1, 226.0, "OK"), ("QDM", 0.493, 0.601, 0.504, 0.534, 4.7653, 1.0, 212.0, "OK"),
             ("BCSD", 0.515, 0.516, 0.434, 0.491, 11.300, 1.5, 236.0, "signal déformé de 11,30 points, limite 10,00"),
             detail=[("EC-Earth3", "EQM", 15.107), ("NorESM2-MM", "QDM", 8.574), ("IPSL-CM6A-LR", "BCSD", 18.983)])
AUCUNE = tableau(("EQM", 0.1, 0.1, 0.1, 0.10, 0.0, 0.0, 50.0, "compétence 0,10 < 0,30"), ("QDM", 0.2, 0.2, 0.2, 0.20, 0.0, 0.0, 50.0, "compétence 0,20 < 0,30"))


def decision(methode="QDM", score=0.70, signal=0.0, action="choisir", reglage=None, variable="tasmax", raison="Meilleur compromis.", ecartees=()):
    return {"action": action, "variable": variable, "methode": methode, "reglage": reglage, "scores_cites": {"global": score, "ecart_signal": signal},
            "raison": raison, "methodes_ecartees": [{"methode": m, "raison": r} for m, r in ecartees], "reserve": ""}


def erreurs(d, t=TASMAX, essayes=()):
    return " ".join(controler_choix(ChoixMethode.model_validate(d), t, d["variable"], list(essayes), 5))


# --- contrôle du sens

def test_bonne_decision_acceptee():
    assert erreurs(decision(ecartees=[("EQM", "Déforme le réchauffement de 0,45 °C, au-dessus de 0,30."), ("BCSD", "Extrêmes à 0,45 seulement.")])) == ""
    assert erreurs(decision("QDM", 0.53, 4.77, variable="pr", raison="Avec NorESM2-MM, le signal est déformé de 8,57 points."), PR) == ""


@pytest.mark.parametrize("d, t, message", [
    (decision("EQM", 0.69, 0.45), TASMAX, "EQM ne peut pas être choisie : signal déformé de 0,45"),
    (decision("interpolation", 0.0, 0.0), TASMAX, "interpolation ne peut pas être choisie"),
    (decision("BCSD", 0.62, 0.03), TASMAX, "BCSD : QDM a un meilleur score"),
    (decision("EQM", 0.47, 8.06, variable="pr"), PR, "EQM : QDM a un meilleur score"),
    (decision(score=0.90), TASMAX, "scores_cites.global : 0.9 au lieu de 0.70"),
    (decision("QDM", 0.53, 0.0, variable="pr"), PR, "scores_cites.ecart_signal : 0.0 au lieu de 4.77"),
    (decision(raison="Réduit l'erreur de 85 %."), TASMAX, "85 n'est pas dans le tableau"),
    (decision(action="reessayer", reglage="n_quantiles=30"), TASMAX, "mets « choisir »"),
    (decision("QDM", 0.20), AUCUNE, "mets « reessayer »"),
])
def test_mauvaises_decisions(d, t, message):
    assert message in erreurs(d, t)


def test_methode_absente_du_tableau():
    assert "n'est pas dans le tableau" in erreurs(decision("BCSD", 0.6, 0.0), AUCUNE)


def test_reglage_deja_essaye():
    d = decision("QDM", 0.20, action="reessayer", reglage="n_quantiles=30")
    assert erreurs(d, AUCUNE) == "" and "a déjà été essayé" in erreurs(d, AUCUNE, ["n_quantiles=30"])


def test_methode_dominee():
    assert dominee("QDM", TASMAX) is None and dominee("BCSD", TASMAX) == "QDM"
    proches = tableau(("EQM", 0, 0, 0, 0.84, 0.20, 0, 50, "OK"), ("QDM", 0, 0, 0, 0.82, 0.0, 0, 50, "OK"))
    assert dominee("EQM", proches) is None and dominee("QDM", proches) is None           # vrai compromis : l'agent est libre


def test_nombres_absents():
    assert nombres_absents("MPI-ESM1-2-HR : 0,5 puis 12", [0.5], ["MPI-ESM1-2-HR"]) == ["12"]
    assert nombres_absents("ERA5, x2, 3.0", [3]) == []


def test_reglages_lus_avec_le_bon_type():
    assert lire_reglage(None) is None and lire_reglage("n_quantiles=30") == {"n_quantiles": 30}
    assert [list(lire_reglage(r).values())[0] for r in reglages_permis()] == ["time.dayofyear", 30, "nearest"]


def test_le_pire_modele_est_montre():
    texte = tableau_pour_llm(PR)
    assert "EC-Earth3 : 15.11" in texte and "QDM | 0.49 | 0.60 | 0.50 | 0.53 | 4.77 | NorESM2-MM : 8.57 | OK" in texte


# --- le nœud complet

@pytest.fixture
def monde(tmp_path, monkeypatch):
    class M:
        tableaux = {"tasmax": TASMAX, "pr": PR}
        reglages: list = []

        def lancer(self, *reponses, variables=("tasmax",), **etat):
            budget = Budget(25)
            llm = [r if isinstance(r, Exception) else json.dumps(r) for r in reponses]
            self.client = ClientLLM(FauxFournisseur(llm), budget, None) if reponses else None
            e = {"plan": {"variables": list(variables)}, "selection": {"retenus": [{"modele": m} for m in CINQ]}, **etat}
            return corriger(e, Services(Journal("t", tmp_path), {}, self.client, budget))
    m = M()
    m.dossier, m.reglages = tmp_path, []

    def faux_tableau(variable, modeles, reglages=None):
        m.reglages.append(reglages)
        t = m.tableaux[variable]
        return t(reglages) if callable(t) else t
    monkeypatch.setattr(downscaler, "tableau_scores", faux_tableau)
    monkeypatch.setattr(downscaler, "fichiers_absents", lambda m: [])
    return m


def test_une_decision_par_variable(monde):
    maj = monde.lancer(decision(), decision("QDM", 0.53, 4.77, variable="pr"), variables=("tasmax", "pr"))
    assert {v: c["methode"] for v, c in maj["choix_methodes"].items()} == {"tasmax": "QDM", "pr": "QDM"}
    assert maj["alertes"] == [] and monde.client.budget.utilises == 2


def test_methode_sous_une_barriere_refusee_puis_corrigee(monde):
    maj = monde.lancer(decision("EQM", 0.69, 0.45), decision())
    assert maj["choix_methodes"]["tasmax"]["methode"] == "QDM" and "EQM ne peut pas être choisie" in monde.client.fournisseur.recus[1]
    assert [e["type"] for e in lire_trace("t", monde.dossier)] == ["boucle", "decision"]


@pytest.mark.parametrize("reponses, texte", [([decision(score=0.9)] * 2, "refusée deux fois"), ([FournisseurIndisponible("x")], "sans modèle de langage")])
def test_regle_par_defaut_en_secours(monde, reponses, texte):
    maj = monde.lancer(*reponses)
    assert maj["choix_methodes"]["tasmax"]["methode"] == "QDM" and texte in maj["alertes"][0]


def test_aucune_methode_un_reglage_demande_puis_calcule(monde):
    monde.tableaux["tasmax"] = lambda reglages: TASMAX if reglages else AUCUNE
    maj = monde.lancer(decision("QDM", 0.20, action="reessayer", reglage="interpolation_facteurs=nearest"))
    assert maj["choix_methodes"] == {} and maj["reglages_essayes"] == {"tasmax": ["interpolation_facteurs=nearest"]}
    maj = monde.lancer(decision(), choix_methodes={}, reglages_essayes=maj["reglages_essayes"])
    assert monde.reglages[-1] == {"interpolation_facteurs": "nearest"}
    assert maj["choix_methodes"]["tasmax"]["reglage"] == "interpolation_facteurs=nearest"


def test_apres_deux_reglages_plus_aucun_appel(monde):
    monde.tableaux["tasmax"] = AUCUNE
    maj = monde.lancer(decision(), choix_methodes={}, reglages_essayes={"tasmax": reglages_permis()[:2]})
    assert maj["choix_methodes"] == {} and monde.client.budget.utilises == 0


def test_dans_le_graphe_deux_essais_puis_repli(monde, tmp_path):
    from test_graphe import faux_agents

    monde.tableaux = {"tasmax": AUCUNE, "pr": PR}
    agents, _ = faux_agents()
    s = demarrer("Chaleur et pluie à Agadir en 2050", id_execution="g", services=Services(Journal("g", tmp_path), {**agents, "downscaler": corriger}),
                 chemin_memoire=tmp_path / "m.sqlite")
    assert monde.reglages == [None, None, lire_reglage(reglages_permis()[0]), lire_reglage(reglages_permis()[1])]       # pr n'est pas refait
    assert s.etat["choix_methodes"]["tasmax"]["methode"] == "interpolation" and s.etat["choix_methodes"]["pr"]["methode"] == "QDM"
    assert s.etat["essais"]["methode"] == 2 and any("aucune méthode acceptée après 2 essais" in a for a in s.etat["alertes"])


def test_acceptee_en_moyenne_mais_pas_pour_un_modele(monde):
    monde.tableaux["pr"] = tableau(("EQM", 0.5, 0.5, 0.5, 0.60, 8.0, 0, 100, "OK"), detail=[("EC-Earth3", "EQM", 15.107), ("IPSL-CM6A-LR", "EQM", 1.0)])
    maj = monde.lancer(variables=("pr",))
    assert "pas pour EC-Earth3 (signal déformé de 15,11" in " ".join(maj["alertes"])


# --- pannes pendant le calcul

def panne(*_):
    raise OSError("fichier illisible")


def test_modele_en_panne_signale_au_superviseur(monde, monkeypatch):
    monde.tableaux["tasmax"] = panne
    monkeypatch.setattr(downscaler, "valider", lambda m, *_: panne() if m == "GFDL-ESM4" else {})
    maj = monde.lancer()
    assert maj["modeles_casses"] == ["GFDL-ESM4"] and "Calcul impossible pour GFDL-ESM4" in maj["alertes"][0]


def test_panne_generale_n_accuse_aucun_modele(monde, monkeypatch):
    monde.tableaux["tasmax"] = panne
    for faux in (panne, lambda *_: {}):
        monkeypatch.setattr(downscaler, "valider", faux)
        with pytest.raises(OSError):
            monde.lancer()


def test_fichier_supprime_du_seul_modele(monde, monkeypatch):
    monde.tableaux["tasmax"] = panne
    monkeypatch.setattr(downscaler, "fichiers_absents", lambda m: [{"modele": m}])
    assert monde.lancer(selection={"retenus": [{"modele": "IPSL-CM6A-LR"}]})["modeles_casses"] == ["IPSL-CM6A-LR"]


def test_manque_de_memoire_n_accuse_pas_un_modele(monde, monkeypatch):
    def pleine(*_):
        raise MemoryError
    monde.tableaux["tasmax"] = pleine
    with pytest.raises(MemoryError):
        monde.lancer()


def test_vraies_reponses_enregistrees():
    """Une réponse gardée passe tous les contrôles, pour chaque variable, avec les scores des cinq modèles."""
    chemins = list((RACINE / "tests" / "enregistrements").glob("downscaler_*.json"))
    if not chemins:
        pytest.skip("aucune réponse enregistrée : python scripts/tester_downscaler.py")
    acceptees = set()
    for p in chemins:
        r = json.loads(p.read_text(encoding="utf-8"))
        try:
            c = ChoixMethode.model_validate(extraire_json(r["reponse"]))
        except ValueError:
            continue                                          # refusée par le contrat : la correction est dans un autre fichier
        if c.action == "choisir" and "sur 5 modèles" in r["utilisateur"]:
            faux = controler_choix(c, {"tasmax": TASMAX, "pr": PR}[c.variable], c.variable, [], 5)
            acceptees |= set() if [e for e in faux if "pas dans le tableau" not in e] else {c.variable}
    assert acceptees == {"tasmax", "pr"}


def test_le_point_faible_est_trouve_par_le_code(monde):
    """Vraie erreur du 25 décembre : les extrêmes (0,71) étaient présentés comme le point faible, alors que c'est le biais (0,67)."""
    maj = monde.lancer({**decision(), "reserve": "La correction des extrêmes est la moins réussie, avec une compétence de 0,71."})
    assert maj["choix_methodes"]["tasmax"]["reserve"] == "Point le moins bien corrigé par QDM : le biais moyen, compétence 0,67."

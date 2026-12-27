"""Collecteur : chaque règle métier, les nombres cités, le remplacement et les données manquantes."""
import copy
import json

import pandas as pd
import pytest

from src.agents import collecteur
from src.agents.collecteur import choisir_par_regle, collecter, controler_selection, nombres_inventes, regles_non_respectees, remplacer
from src.agents.contrats import SelectionModeles
from src.agents.superviseur import Services
from src.config import RACINE
from src.journal import Journal, lire_trace
from src.llm.client import Budget, ClientLLM, extraire_json
from src.llm.enregistrement import FauxFournisseur
from src.llm.fournisseur import FournisseurIndisponible

# Le vrai tableau de l'étape 2.3
CHAUD = "tasmax historical 1981-2014 : maximum impossible : 66,1 °C"
LIGNES = [("EC-Earth3", "EC-Earth-Consortium", "ok", 0.8802, 1, 1, 4.3, ""), ("GFDL-ESM4", "NOAA-GFDL", "ok", 0.8432, 2, 2, 2.7, ""),
          ("MRI-ESM2-0", "MRI", "suspect", 0.6783, 4, 3, 3.1, "maximum impossible : 60,6 °C"), ("MPI-ESM1-2-HR", "MPI", "ok", 0.5184, 5, 5, 3.0, ""),
          ("NorESM2-MM", "NCC", "ok", 0.4550, 3, 6, 2.5, ""), ("IPSL-CM6A-LR", "IPSL", "ok", 0.3439, 6, 7, 4.6, ""),
          ("MIROC6", "MIROC", "casse", 0.3024, 8, 4, 2.6, CHAUD), ("INM-CM5-0", "INM", "ok", 0.1878, 7, 8, 1.9, "")]
TABLEAU = pd.DataFrame(LIGNES, columns=[*collecteur.COLONNES_COLLECTEUR, "raisons"])
CINQ = ["EC-Earth3", "GFDL-ESM4", "MPI-ESM1-2-HR", "NorESM2-MM", "IPSL-CM6A-LR"]
SCORES = dict(zip(TABLEAU.modele, TABLEAU.score_global.round(2), strict=True))


def tableau(**statuts):
    t = TABLEAU.copy()
    for m, s in statuts.items():
        t.loc[t.modele.str.startswith(m), "statut"] = s
    return t


def proposition(retenus=CINQ, remplacants=("MRI-ESM2-0", "INM-CM5-0"), **raisons):
    r = {m: raisons.get(m[:3], f"Score de {SCORES[m]}.") for m in SCORES}
    return {"retenus": [{"modele": m, "score_cite": SCORES[m], "raison": r[m]} for m in retenus],
            "remplacants": [{"modele": m, "raison": r[m]} for m in remplacants],
            "ecartes": [{"modele": m, "raison": r[m]} for m in SCORES if m not in (*retenus, *remplacants)], "reserve": "Prudence."}


def erreurs(d, t=TABLEAU, nombre=5):
    return " ".join(controler_selection(SelectionModeles.model_validate(d), t, nombre))


# --- règles métier

def test_la_bonne_selection_passe():
    assert erreurs(proposition()) == ""


@pytest.mark.parametrize("retenus, remplacants, message", [
    (["EC-Earth3", "GFDL-ESM4", "MRI-ESM2-0", "NorESM2-MM", "IPSL-CM6A-LR"], ("MPI-ESM1-2-HR", "INM-CM5-0"), "MRI-ESM2-0 : statut « suspect »"),
    (["EC-Earth3", "GFDL-ESM4", "MIROC6", "NorESM2-MM", "IPSL-CM6A-LR"], ("MPI-ESM1-2-HR", "INM-CM5-0"), "MIROC6 : statut « casse »"),
    (CINQ, ("MIROC6", "INM-CM5-0"), "ne peut pas être remplaçant"),
    (CINQ[:4], ("MRI-ESM2-0", "INM-CM5-0"), "4 modèles au lieu de 5"),
    (CINQ, ("INM-CM5-0",), "remplacants : 1 au lieu de 2"),
])
def test_statut_et_nombre(retenus, remplacants, message):
    assert message in erreurs(proposition(retenus, remplacants))


def test_deux_modeles_du_meme_institut():
    t = tableau()
    t.loc[t.modele == "GFDL-ESM4", "institut"] = "MPI"
    assert "même institut : GFDL-ESM4, MPI-ESM1-2-HR" in erreurs(proposition(), t)


def test_diversite_des_sensibilites():
    assert "inférieure à 2,7" in regles_non_respectees(["EC-Earth3", "GFDL-ESM4"], TABLEAU)[0]            # 2,7 n'est pas « moins de 2,7 »
    assert "supérieure à 4" in regles_non_respectees(["NorESM2-MM", "GFDL-ESM4"], TABLEAU)[0]
    assert regles_non_respectees(["IPSL-CM6A-LR"], TABLEAU) == []                                         # un seul modèle : règle sans objet


def test_dernier_sur_les_deux_variables():
    t = tableau()
    t.loc[t.modele == "IPSL-CM6A-LR", ["rang_tasmax", "rang_pr"]] = [9, 9]
    assert "IPSL-CM6A-LR : dernier" in erreurs(proposition(), t)


# --- nombres cités

def test_faux_score_refuse():
    d = proposition()
    d["retenus"][4]["score_cite"] = 0.74
    assert "IPSL-CM6A-LR : score_cite 0.74 au lieu de 0.34" in erreurs(d)


@pytest.mark.parametrize("texte, faux", [
    ("Score de 0,88, premier sur les 2 variables, sensibilité 4.3.", []), ("Sensibilité supérieure à 4 et score 0.8802", []),
    ("MPI-ESM1-2-HR et GFDL-ESM4 couvrent le milieu", []), ("Atteint 66,1 °C, valeur impossible", []),
    ("Score de 0,91", ["0,91"]), ("Biais de 3,7 °C et sensibilité 5,2", ["3,7", "5,2"]), ("Fiable à 95 %", ["95"]),
])
def test_nombres_inventes(texte, faux):
    assert nombres_inventes(texte, TABLEAU) == faux


# --- règle par défaut

def test_regle_par_defaut_meilleur_groupe_permis():
    s, alertes = choisir_par_regle(TABLEAU, 5)
    assert [m.modele for m in s.retenus] == CINQ and not alertes
    assert [m.modele for m in s.remplacants] == ["MRI-ESM2-0", "INM-CM5-0"] and [m.modele for m in s.ecartes] == ["MIROC6"]
    assert controler_selection(s, TABLEAU, 5) == []


def test_regle_par_defaut_prefere_la_diversite_au_score():
    s, _ = choisir_par_regle(TABLEAU, 3)
    assert [m.modele for m in s.retenus] == ["EC-Earth3", "GFDL-ESM4", "NorESM2-MM"]            # et pas MPI, mieux noté


def test_combinaison_impossible_annoncee():
    s, alertes = choisir_par_regle(tableau(EC="casse", IPSL="casse"), 5)
    assert len(s.retenus) == 5 and "ne respecte toutes les règles" in alertes[0] and "supérieure à 4" in alertes[0]


# --- remplacement

def selection():
    return SelectionModeles.model_validate(proposition()).model_dump()


def noms(s, liste="retenus"):
    return [m["modele"] for m in s[liste]]


def test_remplacement_garde_la_diversite_sinon_l_ordre_de_l_agent():
    avant = selection()
    copie = copy.deepcopy(avant)
    s, alertes = remplacer(avant, tableau(EC="casse"), ["EC-Earth3"])
    assert noms(s)[-1] == "MRI-ESM2-0" and noms(s, "remplacants") == ["INM-CM5-0"] and "EC-Earth3 → MRI-ESM2-0" in alertes[0] and "suspect" in alertes[1]
    assert avant == copie
    s, _ = remplacer(selection(), tableau(Nor="casse"), ["NorESM2-MM"])
    assert noms(s)[-1] == "INM-CM5-0"                               # seul INM garde une sensibilité faible
    SelectionModeles.model_validate(s)                              # aucun modèle cité deux fois


def test_trois_pannes_pour_deux_remplacants():
    casses = CINQ[:3]
    s, alertes = remplacer(selection(), tableau(EC="casse", GFDL="casse", MPI="casse"), casses)
    assert len(s["retenus"]) == 4 and not set(casses) & set(noms(s)) and any("plus de remplaçant" in a for a in alertes)


# --- le nœud complet

@pytest.fixture
def monde(tmp_path, monkeypatch):
    class M:
        t = TABLEAU

        def lancer(self, *reponses, **etat):
            llm = [r if isinstance(r, Exception) else json.dumps(r) for r in reponses]
            budget = Budget(25)
            self.client = ClientLLM(FauxFournisseur(llm), budget, None) if reponses else None
            return collecter(etat, Services(Journal("t", tmp_path), {}, self.client, budget))
    m = M()
    m.dossier = tmp_path
    monkeypatch.setattr(collecteur, "lire_candidats", lambda casses=None: m.t)
    monkeypatch.setattr(collecteur, "fichiers_absents", lambda modele: [{"modele": modele, "variable": "pr"}])
    return m


def test_proposition_acceptee_du_premier_coup(monde):
    maj = monde.lancer(proposition())
    assert noms(maj["selection"]) == CINQ and maj["alertes"] == [] and monde.client.budget.utilises == 1
    assert "66,1" in monde.client.fournisseur.recus[0]                       # l'agent voit pourquoi MIROC6 est refusé


def test_proposition_corrigee_au_deuxieme_essai(monde):
    maj = monde.lancer(proposition(IPS="Score de 0,99."), proposition())
    assert "cite 0,99, absent du tableau" in monde.client.fournisseur.recus[1] and maj["alertes"] == []
    assert [e["type"] for e in lire_trace("t", monde.dossier)] == ["boucle"]


def test_deux_refus_puis_regle_par_defaut(monde):
    mauvais = proposition(CINQ[:4])
    maj = monde.lancer(mauvais, mauvais)
    assert noms(maj["selection"]) == CINQ and "refusée deux fois" in maj["alertes"][0]


def test_llm_muet(monde):
    maj = monde.lancer(FournisseurIndisponible("coupure"))
    assert noms(maj["selection"]) == CINQ and "sans modèle de langage" in maj["alertes"][0]


def test_modele_oublie_par_l_agent_range_par_le_code(monde):
    d = proposition()
    d["ecartes"] = []
    s = monde.lancer(d)["selection"]
    assert s["ecartes"][0]["modele"] == "MIROC6" and "ajouté par le code" in s["ecartes"][0]["raison"]


def test_futurs_manquants_un_seul_modele_et_demande_pour_colab(monde):
    monde.t = tableau(EC="absent", GFDL="absent", MRI="absent", MPI="absent", Nor="absent", INM="absent")
    maj = monde.lancer()
    assert noms(maj["selection"]) == ["IPSL-CM6A-LR"] and any("Un seul modèle" in a for a in maj["alertes"])
    demande = json.loads((monde.dossier / "t" / "demande_extraction.json").read_text(encoding="utf-8"))
    assert len(demande["extractions"]) == 6 and any("6 fichiers de données manquent" in a for a in maj["alertes"])


def test_ensemble_reduit_et_aucun_modele(monde):
    monde.t = tableau(EC="absent", MRI="absent", INM="absent")
    assert any("4 modèles utilisables au lieu de 5" in a for a in monde.lancer()["alertes"])
    monde.t = tableau(EC="absent")
    assert any("« suspect » utilisé, faute de mieux : MRI-ESM2-0" in a for a in monde.lancer()["alertes"]) is False      # il reste 5 « ok »
    monde.t = tableau(EC="absent", GFDL="absent")
    assert any("« suspect » utilisé, faute de mieux : MRI-ESM2-0" in a for a in monde.lancer()["alertes"])
    monde.t = tableau(**{m[:3]: "absent" for m in SCORES})
    maj = monde.lancer()
    assert maj["statut"] == "arrete" and "preparer_donnees" in maj["message"]


def test_deuxieme_passage_sans_appel_au_llm(monde):
    monde.t = tableau(EC="casse")
    maj = monde.lancer(proposition(), selection=selection(), modeles_casses=["EC-Earth3"])
    assert monde.client.budget.utilises == 0 and "EC-Earth3" not in noms(maj["selection"]) and "statut" not in maj


def test_trop_de_pannes_arret(monde):
    casses = [m for m in SCORES if m not in ("IPSL-CM6A-LR", "INM-CM5-0")]
    monde.t = tableau(**{m[:3]: "casse" for m in casses})
    maj = monde.lancer(selection=selection(), modeles_casses=casses)
    assert maj["statut"] == "arrete" and "Trop peu de modèles" in maj["message"]


def test_modeles_imposes_par_l_humain_respectes(monde, monkeypatch):
    monkeypatch.setattr(collecteur.regles, "collecter", lambda etat, services: "imposé")
    assert monde.lancer(proposition(), options={"modeles": ["IPSL-CM6A-LR"]}) == "imposé"


# --- état du disque et vraies réponses

def test_un_fichier_supprime_est_vu(monkeypatch, tmp_path):
    cles = ["source", "variable", "experience", "debut", "fin"]
    manifeste = pd.DataFrame([("GFDL-ESM4", "pr", "ssp585", 2081, 2100, True, ""), ("EC-Earth3", "pr", "ssp585", 2081, 2100, False, "valeurs vides")],
                             columns=[*cles, "exploitable", "raisons"])
    monkeypatch.setattr(collecteur, "lire_notation", lambda: TABLEAU.copy())
    monkeypatch.setattr(collecteur, "lire_manifeste", lambda: manifeste)
    absent = tmp_path / "absent.nc"
    monkeypatch.setattr(collecteur, "chemin_prepare", lambda m, v, e, a, b:
                        absent if m in ("GFDL-ESM4", "EC-Earth3") and (v, e, a) == ("pr", "ssp585", 2081) else tmp_path)
    t = collecteur.lire_candidats(["INM-CM5-0"]).set_index("modele")
    assert t.statut["GFDL-ESM4"] == "absent" and t.raisons["GFDL-ESM4"] == "un fichier de données manque"
    assert t.raisons["EC-Earth3"] == "fichier refusé au contrôle, valeurs vides"
    assert t.statut["EC-Earth3"] == "casse"                                   # refusé au contrôle, pas seulement absent
    assert t.statut["INM-CM5-0"] == "casse" and t.statut["IPSL-CM6A-LR"] == "ok"


def test_vraies_reponses_enregistrees():
    """Au moins une réponse gardée respecte les règles et les nombres, avec le tableau de l'étape 2.3.

    Une affirmation fausse (« le seul ») est tolérée ici : dans une vraie exécution, elle est renvoyée à l'agent.
    """
    reponses = [json.loads(p.read_text(encoding="utf-8")) for p in (RACINE / "tests" / "enregistrements").glob("collecteur_*.json")]
    if not reponses:
        pytest.skip("aucune réponse enregistrée : python scripts/tester_collecteur.py")
    bilans = [controler_selection(SelectionModeles.model_validate(extraire_json(r["reponse"])), TABLEAU, 5) for r in reponses]
    graves = [[e for e in b if "n'est pas le seul" not in e and "est faux" not in e and "même institut" not in e] for b in bilans]
    assert [] in graves, bilans


# --- affirmations vérifiables

@pytest.mark.parametrize("modele, raison, juste", [
    ("INM-CM5-0", "C'est le seul modèle de sensibilité inférieure à 2,7, avec 1.9.", False),          # NorESM2-MM aussi : vraie erreur du 25 décembre
    ("EC-Earth3", "C'est l'unique modèle très sensible du groupe.", True),
    ("EC-Earth3", "Le plus sensible et le meilleur score.", True),
    ("GFDL-ESM4", "Il a le meilleur score du groupe.", False),
    ("NorESM2-MM", "Le moins sensible.", False), ("INM-CM5-0", "Le moins sensible.", True),
    ("MPI-ESM1-2-HR", "Le seul modèle allemand, avec un score moyen et une sensibilité faible.", True),
    ("GFDL-ESM4", "Sensibilité moyenne, score élevé.", True),
    ("IPSL-CM6A-LR", "Écarté des retenus en raison de la règle d'un modèle par institut ou du score.", False),      # vraie erreur du 25 décembre
])
def test_affirmations(modele, raison, juste):
    groupe = ["EC-Earth3", "GFDL-ESM4", "MPI-ESM1-2-HR", "NorESM2-MM", "INM-CM5-0"]
    assert (collecteur.affirmations_fausses(modele, raison, groupe, TABLEAU) == []) is juste


def test_affirmation_fausse_renvoyee_a_l_agent(monde):
    maj = monde.lancer(proposition(Nor="Le seul modèle très sensible."), proposition())
    assert "n'est pas le seul modèle très sensible du groupe : EC-Earth3, IPSL-CM6A-LR" in monde.client.fournisseur.recus[1] and maj["alertes"] == []

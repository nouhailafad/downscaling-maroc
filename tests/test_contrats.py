"""Contrats : un cas valide et au moins trois refus chacun, et accord avec les prompts."""
import json
import re
from copy import deepcopy
from typing import get_args

import pytest
from pydantic import BaseModel, ValidationError

from src.agents import contrats as k
from src.config import RACINE, charger_config

PLAN = {"hors_perimetre": False, "raison_hors_perimetre": "", "zones": ["souss_massa"], "variables": ["tasmax"],
        "scenarios": ["ssp245", "ssp585"], "periodes": ["2041-2060"], "indicateurs": ["TXmoy", "TX35"],
        "etapes": list(k.ETAPES), "hypotheses": [], "justification": "Agadir est dans la zone Souss-Massa."}
SELECTION = {"retenus": [{"modele": "IPSL-CM6A-LR", "score_cite": 0.71, "raison": "bon score"}],
             "remplacants": [{"modele": "MIROC6", "raison": "sensibilité faible"}], "ecartes": [], "reserve": ""}
CHOIX = {"action": "choisir", "variable": "tasmax", "methode": "QDM", "reglage": None,
         "scores_cites": {"global": 0.88, "ecart_signal": 0.0}, "raison": "garde le signal",
         "methodes_ecartees": [{"methode": "EQM", "raison": "écart plus fort"}], "reserve": ""}
SOLIDE = {"faits": ["F001"], "message": "La chaleur augmente de {{F001}} en 2041-2060."}
BILAN = {"sources": [{"variable": "pr", "periode": "2081-2100", "source_dominante": "modèle", "explication": "Les modèles diffèrent."}],
         "messages_solides": [SOLIDE], "messages_fragiles": [{**SOLIDE, "pourquoi": "Le signe varie."}], "avertissements": ["Zone très sèche."]}
SECTION = {"titre_section": "Chaleur", "paragraphes": ["Les simulations indiquent une hausse."], "faits_utilises": ["F001"]}
NOTES = dict.fromkeys(k.CRITERES, 1)
GRILLE = {"grille": {"chaleur": NOTES}, "erreurs": [{"section": "chaleur", "critere": "langue_claire", "phrase": "p", "correction": "c"}]}
IMPREVU = {"action": "arreter", "raison": "trompeur", "alerte_pour_le_rapport": ""}
FAIT = {"id": "F001", "indicateur": "TXmoy", "zone": "souss_massa", "periode": "2041-2060", "scenario": "ssp585", "valeur": 2.1,
        "borne_basse": 1.5, "borne_haute": 3.0, "unite": "°C", "accord": "5/5", "etiquette": "solide", "formule_autorisee": "Les modèles s'accordent sur"}

# contrat, exemple valide, puis des changements qui doivent être refusés avec un mot du message
CAS = [
    (k.Plan, PLAN, [({"zones": ["paris"]}, "inconnues"), ({"zones": []}, "vide"), ({"etapes": ["corriger", "collecter"]}, "ordre"),
                    ({"indicateurs": ["TXmoy", "CDD"]}, "CDD demande la variable pr"), ({"variables": ["tasmax", "pr"]}, "aucun indicateur"),
                    ({"hors_perimetre": True}, "raison"), ({"zones": "souss_massa"}, "list")]),
    (k.SelectionModeles, SELECTION, [({"retenus": []}, "at least 1"), ({"ecartes": [{"modele": "MIROC6", "raison": "x"}]}, "deux fois"),
                                     ({"remplacants": [{"modele": "INVENTE", "raison": "x"}]}, "inconnues")]),
    (k.ChoixMethode, CHOIX, [({"methode": "ANN"}, "inconnues"), ({"action": "reessayer"}, "obligatoire"), ({"reglage": "n_quantiles=9999"}, "inconnues"),
                             ({"methode": "EQM"}, "choisie et écartée"), ({"scores_cites": {"global": float("nan"), "ecart_signal": 0}}, "finite")]),
    (k.BilanIncertitude, BILAN, [({"messages_solides": [SOLIDE] * 5}, "at most 4"), ({"messages_fragiles": BILAN["messages_fragiles"] * 4}, "at most 3"),
                                 ({"avertissements": ["Une hausse de 30 % est possible."]}, "Chiffres interdits"),
                                 ({"messages_solides": [{"faits": ["12"], "message": "x"}]}, "pattern")]),
    (k.Section, SECTION, [({"paragraphes": []}, "at least 1"), ({"paragraphes": ["  "]}, "at least 1"), ({"titre_section": ""}, "at least 1")]),
    (k.GrilleVerification, GRILLE, [({"grille": {}}, "at least 1"), ({"grille": {"chaleur": {**NOTES, "langue_claire": 2}}}, "0 or 1"),
                                    ({"grille": {"chaleur": {"langue_claire": 1}}}, "absents"),
                                    ({"erreurs": [{**GRILLE["erreurs"][0], "section": "pluie"}]}, "inconnues")]),
    (k.DecisionImprevu, IMPREVU, [({"action": "dormir"}, "arreter"), ({"raison": ""}, "at least 1"), ({"action": "continuer_avec_alerte"}, "obligatoire")]),
    (k.Fait, FAIT, [({"borne_basse": 9.0}, "dépasse"), ({"accord": None}, "un seul modèle"), ({"accord": "6/5"}, "impossible"),
                    ({"etiquette": "un_seul_modele"}, "un seul modèle"), ({"unite": "K"}, "unite"), ({"inconnu": 1}, "inconnu")]),
]


@pytest.mark.parametrize("contrat, exemple, refus", CAS, ids=[c[0].__name__ for c in CAS])
def test_valide_puis_refuse(contrat, exemple, refus):
    contrat.model_validate_json(json.dumps(exemple))                      # comme une vraie réponse : du texte
    for changement, mot in refus:
        with pytest.raises(ValidationError, match=re.escape(mot)):
            contrat.model_validate({**deepcopy(exemple), **changement})
    for champ in exemple:                                                 # aucun champ facultatif
        with pytest.raises(ValidationError):
            contrat.model_validate({c: v for c, v in exemple.items() if c != champ})


def test_hors_perimetre_vide_les_listes():
    p = k.Plan.model_validate({**PLAN, "hors_perimetre": True, "raison_hors_perimetre": "Autre pays.", "zones": ["paris"]})
    assert p.zones == [] and p.etapes == []


def test_reessayer_avec_un_reglage_permis():
    c = k.ChoixMethode.model_validate({**CHOIX, "action": "reessayer", "reglage": "n_quantiles=30"})
    assert c.reglage == "n_quantiles=30"
    assert k.ChoixMethode.model_validate({**CHOIX, "reglage": "null"}).reglage is None
    assert c.model_dump(by_alias=True)["scores_cites"]["global"] == 0.88


def test_fait_avec_un_seul_modele_et_non_modifiable():
    f = k.Fait.model_validate({**FAIT, "borne_basse": None, "borne_haute": None, "accord": None, "etiquette": "un_seul_modele"})
    with pytest.raises(ValidationError):
        f.valeur = 99.0


@pytest.mark.parametrize("texte, attendu", [
    ("hausse de {{F012}} entre 1981-2014 et 2081-2100", []),
    ("sous SSP5-8.5, ssp245 et SSP 2-4.5, selon ERA5, CMIP6, TX35 et IPSL-CM6A-LR", []),
    ("augmente de 30 %", ["30"]), ("+2,5 °C en 2041", ["2,5"]), ("en 2050", ["2050"]), ("{{F12}} jours", ["12"]),
])
def test_chiffres_libres(texte, attendu):
    assert k.chiffres_libres(texte) == attendu


# --- le schéma écrit dans chaque prompt et le contrat doivent dire la même chose

def _schema_du_prompt(nom):
    texte = (RACINE / "src/llm/prompts" / f"{nom}_systeme.md").read_text(encoding="utf-8")
    ligne = next(x for x in re.split(r"Schéma\s*:\s*", texte)[1].splitlines() if x.strip())
    ligne = re.sub(r'"\w+" \| "\w+"|str \| null|0 \| 1|\bstr\b|\bfloat\b|\bbool\b', '"x"', ligne)
    return json.loads(ligne)


def _comparer(exemple, contrat, chemin):
    champs = {c.alias or n: c for n, c in contrat.model_fields.items()}
    assert set(exemple) == set(champs), chemin
    for nom, champ in champs.items():
        dedans = exemple[nom][0] if isinstance(exemple[nom], list) and exemple[nom] else exemple[nom]
        types = [champ.annotation, *get_args(champ.annotation)]
        sous = next((t for t in types if isinstance(t, type) and issubclass(t, BaseModel)), None)
        assert (sous is not None) == (isinstance(dedans, dict) and nom != "grille"), f"{chemin}.{nom}"
        if sous:
            _comparer(dedans, sous, f"{chemin}.{nom}")


@pytest.mark.parametrize("nom", k.CONTRAT_DU_PROMPT)
def test_prompt_et_contrat_identiques(nom):
    _comparer(_schema_du_prompt(nom), k.CONTRAT_DU_PROMPT[nom], nom)


def test_exemple_et_criteres_des_prompts():
    dossier = RACINE / "src/llm/prompts"
    exemple = (dossier / "superviseur_systeme.md").read_text(encoding="utf-8").split("Réponse : ")[1]
    k.Plan.model_validate_json(exemple)
    verificateur = (dossier / "verificateur_systeme.md").read_text(encoding="utf-8")
    assert tuple(re.findall(r"^- (\w+) :", verificateur, re.M)) == k.CRITERES
    prompts = {p.name.removesuffix("_systeme.md") for p in dossier.glob("*_systeme.md")}
    assert prompts == set(k.CONTRAT_DU_PROMPT)


def test_zone_maroc_entier_seulement_avec_un_contour(monkeypatch):
    assert "maroc_entier" not in k.zones_permises()
    monkeypatch.setitem(charger_config(), "contour_maroc", "contour.geojson")
    assert "maroc_entier" in k.zones_permises()

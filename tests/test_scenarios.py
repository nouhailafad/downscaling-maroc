"""Les sept scénarios, avec de petits tableaux à la place des vrais calculs. Les agents, eux, sont les vrais."""
import json
import sys
import textwrap

import pytest
from test_collecteur import TABLEAU
from test_downscaler_agent import AUCUNE, PR, TASMAX

from evaluation import scenarios
from src.agents import collecteur, downscaler, publication
from src.agents.contrats import variable_de
from src.config import RACINE, charger_config
from src.rapport import faits
from src.science.indices import UNITES


def installer(poser):
    """Remplace les données par de petits tableaux. `poser(module, nom, valeur)`."""
    def candidats(casses=None):
        t = TABLEAU.copy()
        t.loc[t.modele.isin(casses or []), ["statut", "raisons"]] = ["casse", "cassé pendant cette exécution"]
        return t

    def tableau(variable, modeles, *a, **k):
        exigence = charger_config()["validation"]["seuils"][variable]["competence_min"]
        return {"tasmax": TASMAX, "pr": PR}[variable] if exigence < 0.5 else AUCUNE
    def valeurs(plan, modeles, choix):
        return {(i, z, q, s): {(m, choix[variable_de(i)]["methode"]): (1.0 + n, UNITES[i]) for n, m in enumerate(modeles)}
                for i in plan.indicateurs for z in plan.zones for q in plan.periodes for s in plan.scenarios}
    poser(faits, "valeurs_des_modeles", valeurs)
    poser(publication, "dessiner", lambda etat, dossier: [])
    poser(collecteur, "lire_candidats", candidats)
    poser(downscaler, "tableau_scores", tableau)
    poser(downscaler, "valider", lambda *a, **k: {})
    poser(downscaler, "fichiers_absents", lambda m: [])
    poser(collecteur.regles, "lire_notation", lambda: TABLEAU)
    poser(collecteur.regles, "lire_manifeste", lambda: None)
    poser(collecteur.regles, "statut_modele", lambda _, m: (TABLEAU.set_index("modele").statut[m], ""))


@pytest.fixture
def petites_donnees(monkeypatch):
    installer(monkeypatch.setattr)


@pytest.mark.parametrize("numero", ["1", "2", "3", "4", "5", "6"])
def test_scenario(petites_donnees, tmp_path, numero):
    assert scenarios.jouer(numero, tmp_path).problemes == []


def test_programme_tue_pendant_le_downscaler(petites_donnees, tmp_path):
    programme = textwrap.dedent(f"""
        import sys
        from pathlib import Path
        sys.path[:0] = [{str(RACINE)!r}, {str(RACINE / 'tests')!r}]
        from test_scenarios import installer
        installer(setattr)
        from evaluation.scenarios import mourir
        mourir(Path(sys.argv[1]))
    """)
    r = scenarios.tuer_puis_reprendre(tmp_path, [sys.executable, "-c", programme])
    assert r.problemes == [] and r.retenus[0] == "EC-Earth3"
    assert [e["sortie"] for e in r.trace if e["entree"] == "reprise"] == ["après un arrêt"]


def test_tous_les_modeles_casses_arret_propre(petites_donnees, tmp_path):
    with scenarios.modeles_illisibles(*TABLEAU.modele[TABLEAU.modele != "GFDL-ESM4"]):
        r = scenarios._lancer("tous", tmp_path)
    assert r.situation.finie and r.situation.etat["statut"] == "arrete" and "Trop peu de modèles" in r.situation.etat["message"]


def test_un_scenario_rate_est_vu(petites_donnees, tmp_path):
    """Le contrôle doit savoir dire non : ici, une boucle dépasse sa limite."""
    r = scenarios.jouer("1", tmp_path)
    r.situation.etat["essais"] = {"modele": 3}
    r.situation.etat["appels_llm"] = 26
    scenarios.controles_communs(r, tmp_path)
    assert len(r.problemes) == 2


def test_les_pannes_ne_laissent_rien_derriere_elles():
    avant = downscaler.tableau_scores, downscaler.valider, json.dumps(charger_config()["validation"])
    with scenarios.modeles_illisibles("EC-Earth3"), scenarios.barriere_durcie("pr", 0.95), pytest.raises(OSError):
        assert charger_config()["validation"]["seuils"]["pr"]["competence_min"] == 0.95
        downscaler.tableau_scores("pr", ["EC-Earth3"])
    assert avant == (downscaler.tableau_scores, downscaler.valider, json.dumps(charger_config()["validation"]))

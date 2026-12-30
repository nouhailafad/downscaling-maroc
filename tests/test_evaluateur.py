"""Évaluateur : un bilan juste passe, un bilan faux est refusé, et le rapport garde toujours un bilan."""
import copy
import json

import pytest

from src.agents import evaluateur as ev
from src.agents import redacteur
from src.agents.contrats import BilanIncertitude, Fait
from src.llm.client import Budget, ClientLLM
from src.llm.enregistrement import FauxFournisseur
from src.llm.fournisseur import FournisseurIndisponible
from src.journal import Journal
from src.agents.superviseur import Services
from src.rapport.assemblage import contenu, en_texte
from src.rapport.controle import source_mal_attribuee
from test_controle import LOIN, PRES, fait
from test_redaction import etat

FAITS = [fait(1, "TXmoy", "souss_massa", LOIN, "ssp245", 2.7, 2.6, 3.7, "°C", "5/5", "solide"), fait(2, "TXmoy", "souss_massa", LOIN, "ssp585", 5.1, 4.5, 6.9, "°C", "5/5", "solide"),
         fait(3, "PRtot", "souss_massa", LOIN, "ssp585", -41, -55, 3, "%", "5/5", "moyen"), fait(4, "PRtot", "oriental", LOIN, "ssp585", -38, -52, -24, "%", "4/5", "solide"),
         fait(5, "RX1", "souss_massa", PRES, "ssp245", -2, -15, 12, "%", "3/5", "fragile")]


def source(variable, periode, dominante):
    parts = {s: 0.1 for s in ("modele", "scenario", "methode", "combinaisons")} | {dominante: 0.7}
    return {"variable": variable, "periode": periode, "methodes": ["BCSD", "EQM", "QDM"], "parts": parts, "dominante": dominante, "nette": True, "parts_sans_eqm": parts, "dominante_sans_eqm": dominante}


INCERTITUDE = [source("tasmax", LOIN, "scenario"), source("pr", LOIN, "modele")]
BON = {"sources": [{"variable": "tasmax", "periode": LOIN, "source_dominante": "scenario", "explication": "Les émissions futures comptent le plus : le scénario change beaucoup le résultat."},
                   {"variable": "pr", "periode": LOIN, "source_dominante": "modele", "explication": "Les modèles ne réagissent pas de la même façon."}],
       "messages_solides": [{"faits": ["F001", "F002"], "message": "La chaleur augmente dans le Souss-Massa en 2081-2100, sous les deux scénarios."}],
       "messages_fragiles": [{"faits": ["F005"], "message": "L'évolution des pluies les plus fortes reste incertaine dans le Souss-Massa.", "pourquoi": "Les modèles ne s'accordent pas."}],
       "avertissements": []}


def erreurs(bilan, zones=("souss_massa", "oriental")):
    return ev.controler_bilan(BilanIncertitude.model_validate(bilan), FAITS, INCERTITUDE, list(zones))


def change(chemin, valeur):
    b = copy.deepcopy(BON)
    d = b
    for k in chemin[:-1]:
        d = d[k]
    d[chemin[-1]] = valeur
    return b


def test_bon_bilan_accepte():
    assert erreurs(BON) == []


SOLIDE, FRAGILE = ("messages_solides", 0), ("messages_fragiles", 0)


@pytest.mark.parametrize("chemin, valeur, morceau", [
    (("sources", 0, "source_dominante"), "modele", "source_dominante est « scenario »"),
    (("sources",), BON["sources"][:1], "une ligne exactement"),
    (("sources", 1, "explication"), "Pour la pluie, les différences viennent surtout du scénario, plus que des modèles.", "n'est pas la source principale"),
    ((*SOLIDE, "faits"), ["F003"], "n’est pas solide"), ((*SOLIDE, "faits"), ["F999"], "faits inconnus"), ((*FRAGILE, "faits"), ["F002"], "est solide"),
    ((*SOLIDE, "message"), "La chaleur diminue dans le Souss-Massa.", "parle de baisse"),
    ((*SOLIDE, "message"), "La chaleur augmente dans l'Oriental.", "Oriental : aucun fait"),
    ((*SOLIDE, "message"), "La chaleur augmente dans le Souss-Massa en 2041-2060.", "2041-2060 : aucun fait"),
    ((*SOLIDE, "message"), "La chaleur augmente dans toutes les zones.", "toutes les zones"),
    ((*SOLIDE, "message"), "La pluie augmente dans le Souss-Massa.", "nomme l'indicateur"),
    ((*SOLIDE, "message"), "La chaleur augmente de {{F001}}.", "aucune étiquette"),
    ((*SOLIDE, "message"), "Il est probable que la chaleur augmente.", "probabilités"),
    ((*SOLIDE, "message"), "La chaleur augmentera certainement.", "comme certain"),
    ((*FRAGILE, "message"), "Les modèles s'accordent sur les fortes pluies.", "ne dit pas que les modèles"),
    (("messages_solides",), [], "au moins un message"), (("avertissements",), ["Ce scénario est le plus probable."], "avertissements"),
])
def test_bilans_faux_refuses(chemin, valeur, morceau):
    assert any(morceau in e for e in erreurs(change(chemin, valeur))), erreurs(change(chemin, valeur))


def test_accord_partiel_n_est_pas_tous_les_modeles():
    b = change((*SOLIDE, "faits"), ["F004"])
    b["messages_solides"][0]["message"] = "Tous les modèles indiquent moins de pluie dans l'Oriental."
    assert any("tous les modèles" in e for e in erreurs(b))


@pytest.mark.parametrize("phrase, juste", [
    ("Pour la température, l'incertitude vient surtout du scénario.", True), ("Le scénario domine les écarts entre modèles pour la chaleur.", True),
    ("Pour la pluie, la source principale est le choix du modèle.", True), ("Pour la pluie, l'incertitude vient surtout des émissions.", False),
    ("Pour la chaleur, la source principale est la méthode de correction.", False), ("Les modèles s'accordent sur la hausse.", True),
])
def test_source_dans_le_texte(phrase, juste):
    assert (source_mal_attribuee(phrase, {("tasmax", LOIN): "scenario", ("pr", LOIN): "modele"}) is None) == juste


# --- le nœud

@pytest.fixture
def jouer(tmp_path):
    def f(*reponses, **champs):
        budget = Budget(25)
        client = ClientLLM(FauxFournisseur([r if isinstance(r, Exception) else json.dumps(r) for r in reponses]), budget, None) if reponses else None
        e = {**etat(FAITS, ("souss_massa", "oriental")), "incertitude": INCERTITUDE, **champs}
        maj = ev.evaluer(e, Services(Journal("t", tmp_path), {}, client, budget))
        return {**e, **maj}, budget.utilises, client
    return f


def test_agent_corrige_puis_accepte(jouer):
    e, n, client = jouer(change((*SOLIDE, "faits"), ["F003"]), BON)
    assert n == 2 and e["bilan"]["auteur"] == "agent" and e["alertes"] == [] and "refusé par le code" in client.fournisseur.recus[1]
    assert "2,7" not in client.fournisseur.recus[0] and "5,1" not in client.fournisseur.recus[0]          # l'agent ne voit aucune valeur


TOUT_FAUX = {**change((*SOLIDE, "faits"), ["F003"]), "messages_fragiles": []}


@pytest.mark.parametrize("reponses, morceau", [([TOUT_FAUX] * 2, "refusée deux fois"), ([FournisseurIndisponible("x")], "sans modèle de langage")])
def test_regles_par_defaut(jouer, reponses, morceau):
    e, *_ = jouer(*reponses)
    assert e["bilan"]["auteur"] == "code" and morceau in e["alertes"][0] and erreurs({k: v for k, v in e["bilan"].items() if k != "auteur"}) == []


def test_un_seul_modele_aucun_appel(jouer):
    seul = [Fait(**{**f.model_dump(), "borne_basse": None, "borne_haute": None, "accord": None, "etiquette": "un_seul_modele"}) for f in FAITS]
    e, n, _ = jouer(BON, faits=[f.model_dump() for f in seul], incertitude=[])
    assert n == 0 and "Un seul modèle" in e["bilan"]["avertissements"][0] and e["bilan"]["messages_solides"] == []


def test_le_rapport_utilise_le_bilan(jouer, tmp_path):
    e, *_ = jouer()
    choisis = redacteur.faits_pour("incertitude", e, {})
    assert {f.etiquette for f in choisis} >= {"solide", "fragile"} and choisis[0].etiquette == "solide"
    e |= redacteur.rediger(e, Services(Journal("t", tmp_path), {}, None, Budget(5)))
    texte = en_texte(contenu(e))
    assert "Pour la pluie, en 2081-2100, les différences entre les résultats viennent surtout du choix du modèle mondial." in texte
    assert "| Pluie | 2081-2100 | 70\u00a0% | 10\u00a0% | 10\u00a0% | 10\u00a0% | Modèle |" in texte and "pas une probabilité" in texte


def test_phrase_vide_retiree():
    from src.agents.contrats import Section
    s = redacteur._nettoyer(Section(titre_section="x", paragraphes=["La chaleur augmente de {{F001}}. Les simulations indiquent ces évolutions.", "Les simulations montrent ces changements."], faits_utilises=[]), "resume")
    assert s.paragraphes == ["La chaleur augmente de {{F001}}."]


def test_forme_corrigee_sans_nouvelle_requete(jouer):
    b = change(("sources", 0, "source_dominante"), "Scénarios")
    b["messages_solides"][0]["message"] = "Pour savoir comment vont évoluer les canicules et la pluie dans le Souss et l'Oriental, la chaleur augmente dans le Souss-Massa en 2081-2100."
    e, n, _ = jouer(b)
    assert n == 1 and e["bilan"]["auteur"] == "agent" and e["bilan"]["sources"][0]["source_dominante"] == "scenario"
    assert e["bilan"]["messages_solides"][0]["message"] == "La chaleur augmente dans le Souss-Massa en 2081-2100."


def test_deux_refus_les_parties_justes_sont_gardees(jouer):
    b = change(("sources", 1, "source_dominante"), "methode")
    b["messages_solides"].append({"faits": ["F003"], "message": "La pluie diminue dans le Souss-Massa."})
    b["avertissements"] = ["Le scénario fort est peu probable."]
    e, n, _ = jouer(b, b)
    bilan = e["bilan"]
    assert n == 2 and bilan["auteur"] == "agent et code" and e["alertes"] == [] and erreurs({k: v for k, v in bilan.items() if k != "auteur"}) == []
    assert [m["message"] for m in bilan["messages_solides"]] == [BON["messages_solides"][0]["message"]] and bilan["avertissements"] == []
    assert bilan["sources"][0]["explication"] == BON["sources"][0]["explication"] and bilan["sources"][1]["source_dominante"] == "modele"


def test_vraies_reponses_rejouees():
    """Les réponses de Gemini du 26 décembre, sur les vrais faits. Le seul défaut qui reste : annoncer une hausse quand le signe est incertain."""
    from src.config import RACINE
    from src.rapport.faits import fabriquer_faits
    from src.science.incertitude import bilan_des_parts
    from test_faits import CHOIX, CINQ, plan, selection
    from test_incertitude import valeurs_de_reference
    p, v = plan(), {c: {k: x for k, x in d.items() if k[0] in CINQ} for c, d in valeurs_de_reference().items() if c[2] in plan().periodes}
    faits = fabriquer_faits(p, selection(CINQ), CHOIX, v)
    parts = bilan_des_parts(v, p.variables, p.indicateurs, p.zones, p.periodes, CINQ, p.scenarios)
    chemins = sorted((RACINE / "tests" / "enregistrements").glob("evaluateur_*.json"))
    assert len(chemins) >= 2
    for chemin in chemins:
        bilan = ev.nettoyer(BilanIncertitude.model_validate_json(json.loads(chemin.read_text(encoding="utf-8"))["reponse"]))
        if chemin.stem in ("evaluateur_991cf48bec55", "evaluateur_c7eaaa25d6bc"):                  # d'autres réponses peuvent s'ajouter
            restantes = ev.controler_bilan(bilan, faits, parts, p.zones)
            assert all(e.startswith("messages_fragiles") and "n'est pas établi" in e for e in restantes)
            assert bool(restantes) == (chemin.stem == "evaluateur_991cf48bec55")

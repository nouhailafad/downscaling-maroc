"""Rédacteur et Vérificateur : le texte à trous est toujours juste, et un mauvais texte n'atteint jamais le lecteur sans être signalé."""
import copy
import json
import random

import pytest
from test_controle import FAITS, LOIN, PRES, fait
from test_faits import CHOIX, CINQ, fausses_valeurs, plan, selection

from src.agents import redacteur
from src.agents.contrats import CRITERES
from src.agents.lancement import demarrer, reprendre
from src.agents.redacteur import controler_section, faits_pour, rediger, sections_utiles
from src.agents.regles import methode_de_repli
from src.agents.superviseur import Services
from src.agents.verificateur import erreurs_du_code, verifier
from src.journal import Journal, lire_trace
from src.llm.client import Budget, ClientLLM
from src.llm.enregistrement import FauxFournisseur
from src.llm.fournisseur import FournisseurIndisponible
from src.rapport.assemblage import contenu, en_texte
from src.rapport.faits import fabriquer_faits
from src.rapport.limites import LIMITES
from src.rapport.trous import section_a_trous


def etat(faits=None, zones=("souss_massa",), variables=("tasmax", "pr"), modeles=CINQ, **champs):
    p = plan(list(zones), variables)
    faits = faits if faits is not None else fabriquer_faits(p, selection(modeles), CHOIX, fausses_valeurs(p, modeles, lambda i, c: (-1 if c[0] in ("PRtot", "R1") else 1) * (3.0 + i)))
    choix = {v: {**methode_de_repli(v), "methode": "QDM", "scores_cites": {"global": 0.7, "ecart_signal": 0.0}} for v in variables}
    return {"id_execution": "t", "demande": "La chaleur dans le Souss ?", "plan": p.model_dump(), "selection": selection(modeles), "choix_methodes": choix,
            "bilan": {"avertissements": ["Prudence."]}, "faits": [f.model_dump() for f in faits], "alertes": [], **champs}


@pytest.fixture
def services(tmp_path):
    def creer(*reponses, maximum=25):
        budget = Budget(maximum)
        llm = [r if isinstance(r, Exception) else json.dumps(r) for r in reponses]
        return Services(Journal("t", tmp_path), {}, ClientLLM(FauxFournisseur(llm), budget, None) if reponses else None, budget)
    creer.dossier = tmp_path
    return creer


def bonne(nom, e, brouillon=None):
    """Une réponse correcte de l'agent : on emprunte le texte à trous."""
    s = section_a_trous(nom, faits_pour(nom, e, brouillon or {}), CINQ, ["Prudence."]).model_dump()
    return {**s, "titre_section": "Titre de l'agent"}


def fausse(nom, e, phrase="La température augmente de 9 °C."):
    s = bonne(nom, e)
    return {**s, "paragraphes": [*s["paragraphes"], phrase]}


# --- le texte à trous

def test_texte_a_trous_toujours_accepte_par_le_gardien():
    """60 rapports au hasard, section par section : tous les signes, tous les accords, un ou cinq modèles."""
    hasard = random.Random(0)
    for _ in range(60):
        modeles = CINQ if hasard.random() < 0.7 else CINQ[:1]
        zones = hasard.sample(["rif_nord", "souss_massa", "oriental", "sud_saharien", "casablanca_settat"], hasard.choice([1, 2, 5]))
        p = plan(zones)
        f = fabriquer_faits(p, selection(modeles), CHOIX, fausses_valeurs(p, modeles, lambda i, c: hasard.choice([-8.0, -0.2, 0.0, 0.3, 1.0, 12.0, 30.0]) + i * hasard.choice([0, 1, 5])))
        e = etat(f, zones, modeles=modeles)
        brouillon = {}
        for nom in sections_utiles(e):
            autorises = faits_pour(nom, e, brouillon)
            s = section_a_trous(nom, autorises, modeles, ["Prudence."])
            restantes = [x for x in controler_section(nom, s, f, autorises, len(modeles)) if x.regle != "longueur"]
            assert restantes == [], restantes[0]
            brouillon[nom] = s.model_dump()


def test_sans_llm_un_rapport_complet(services):
    e = etat()
    maj = rediger(e, services())
    assert list(maj["brouillon"]) == ["temperature", "pluie", "incertitude", "methode", "resume"] and {s["auteur"] for s in maj["brouillon"].values()} == {"code"}
    v = verifier({**e, **maj}, services())["verification"]
    assert v["erreurs"] == [] and not v["relu"]
    texte = en_texte(contenu({**e, **maj, "verification": v}))
    assert "{{" not in texte and all(x in texte for x in LIMITES) and "note globale 0,70 sur 1" in texte
    assert texte.index("## Résumé") < texte.index("## Température")


def test_section_sans_objet_absente():
    assert "pluie" not in sections_utiles(etat(variables=("tasmax",)))


# --- le Rédacteur

def test_l_agent_ecrit_cinq_sections_sans_voir_les_valeurs(services):
    e = etat(variables=("tasmax",))
    s = services(*[bonne(n, e) for n in ("temperature", "incertitude", "methode", "resume")])
    maj = rediger(e, s)
    assert {x["auteur"] for x in maj["brouillon"].values()} == {"agent"} and s.budget.utilises == 4
    assert maj["brouillon"]["temperature"]["titre_section"] == "Température et canicules"              # le titre vient du code
    message = s.client.fournisseur.recus[0]
    assert "F001 | Température maximale moyenne | Souss-Massa" in message and "3,0" not in message and "5,0" not in message


def test_erreur_corrigee_tout_de_suite(services):
    e = etat(variables=("tasmax",))
    s = services(fausse("temperature", e), *[bonne(n, e) for n in ("temperature", "incertitude", "methode", "resume")])
    maj = rediger(e, s)
    assert "Chiffre interdit : 9" in s.client.fournisseur.recus[1] and "Version précédente" in s.client.fournisseur.recus[1]
    assert erreurs_du_code({**e, **maj}) == []


def test_llm_muet_ou_budget_vide(services):
    for s in (services(FournisseurIndisponible("x"), *[FournisseurIndisponible("x")] * 4), services({}, maximum=0)):
        maj = rediger(etat(), s)
        assert {x["auteur"] for x in maj["brouillon"].values()} == {"code"} and len(maj["alertes"]) == 5


def test_dernier_passage_une_erreur_de_nombre_ne_survit_pas(services):
    e = etat(variables=("tasmax",))
    e["brouillon"] = {n: {**bonne(n, e), "auteur": "agent"} for n in sections_utiles(e)}
    e["brouillon"]["temperature"] = {**fausse("temperature", e), "auteur": "agent"}
    e |= {"a_corriger": erreurs_du_code(e), "essais": {"redaction": 2}}
    maj = rediger(e, services(fausse("temperature", e), fausse("temperature", e)))
    assert maj["brouillon"]["temperature"]["auteur"] == "code" and "gardait 1 erreur" in maj["alertes"][0]
    assert maj["brouillon"]["methode"] == e["brouillon"]["methode"]                                      # les autres sections ne bougent pas


def test_un_texte_juste_n_est_jamais_remplace_par_un_faux(services):
    e = etat(variables=("tasmax",))
    e["brouillon"] = {n: {**bonne(n, e), "auteur": "agent"} for n in sections_utiles(e)}
    e["a_corriger"] = [{"section": "temperature", "critere": "langue_claire", "phrase": "x", "correction": "Plus court."}]
    maj = rediger(e, services(fausse("temperature", e), fausse("temperature", e)))
    assert maj["brouillon"]["temperature"] == e["brouillon"]["temperature"]


@pytest.mark.parametrize("nom, paragraphes, regle", [
    ("temperature", ["Dans le Souss-Massa, la chaleur augmente beaucoup et change la vie " + "de la région " * 20], "resultats"),
    ("temperature", ["mot " * 500], "longueur"), ("methode", ["Trop court."], "longueur"), ("methode", ["QDM corrige parfaitement les extrêmes. " + "mot " * 60], "exageration"),
    ("methode", ["Ce rapport utilise trois modèles mondiaux. " + "mot " * 60], "nombre_de_modeles"),
])
def test_regles_d_une_section(nom, paragraphes, regle):
    from src.agents.contrats import Section
    e = etat(variables=("tasmax",))
    faits = redacteur._faits(e)
    s = Section(titre_section="t", paragraphes=paragraphes, faits_utilises=[])
    assert regle in {x.regle for x in controler_section(nom, s, faits, faits_pour(nom, e, {}), 5)}


# --- le Vérificateur

def grille(e, *erreurs):
    return {"grille": {s: dict.fromkeys(CRITERES, 1) for s in e["brouillon"]},
            "erreurs": [{"section": s, "critere": c, "phrase": p, "correction": "Corrige."} for s, c, p in erreurs]}


@pytest.fixture
def ecrit():
    e = etat(variables=("tasmax",))
    e["brouillon"] = {n: {**bonne(n, e), "auteur": "agent"} for n in sections_utiles(e)}
    e["brouillon"]["methode"]["paragraphes"].append("Cela vient de l'anticyclone des Açores.")
    return e


def test_erreur_de_nombre_vue_sans_appeler_le_llm(services, ecrit):
    ecrit["brouillon"]["temperature"]["paragraphes"].append("La chaleur gagne 9 °C.")
    s = services(grille(ecrit))
    v = verifier(ecrit, s)["verification"]
    assert v["erreurs"][0]["origine"] == "code" and s.budget.utilises == 0


def test_vraie_phrase_gardee_phrase_inventee_ignoree(services, ecrit):
    v = verifier(ecrit, services(grille(ecrit, ("methode", "pas_de_cause_inventee", "« Cela vient de l’anticyclone des Açores »"),
                                        ("methode", "langue_claire", "Cette phrase n'existe pas dans le rapport."))))["verification"]
    assert [e["critere"] for e in v["erreurs"]] == ["pas_de_cause_inventee"] and v["relu"]
    assert v["erreurs"][0]["phrase"] == "Cela vient de l'anticyclone des Açores."
    assert any("introuvable" in str(e["sortie"]) for e in lire_trace("t", services.dossier))


def test_remarque_contredite_par_le_code_ignoree(services, ecrit):
    lisible = contenu({**ecrit, "verification": None}).sections[1][1][0].split(". ")[0] + "."
    v = verifier(ecrit, services(grille(ecrit, ("temperature", "scenario_nomme", lisible))))["verification"]
    assert v["erreurs"] == []
    v = verifier(ecrit, services(grille(ecrit, ("temperature", "langue_claire", lisible))))["verification"]
    assert "{{F" in v["erreurs"][0]["phrase"]                               # rendue au Rédacteur avec ses étiquettes


def test_verificateur_muet(services, ecrit):
    maj = verifier(ecrit, services(FournisseurIndisponible("x")))
    assert maj["verification"]["erreurs"] == [] and "non relu" in maj["alertes"][0]


# --- dans le graphe

def _graphe(tmp_path, nom, reponses, e):
    from test_graphe import faux_agents
    from src.agents import verificateur
    agents, _ = faux_agents(collecteur={"selection": {**e["selection"], "ecartes": []}}, downscaler={"choix_methodes": e["choix_methodes"]},
                            evaluateur={"bilan": e["bilan"]}, faits={"faits": e["faits"]})
    agents |= {"redacteur": rediger, "verificateur": verificateur.verifier}
    b = Budget(25)
    return Services(Journal(nom, tmp_path), agents, ClientLLM(FauxFournisseur([json.dumps(r) for r in reponses]), b, None), b)


def test_boucle_complete_puis_correction_humaine(tmp_path):
    e = etat(variables=("tasmax",))
    ordre = ["temperature", "incertitude", "methode", "resume"]
    faux = copy.deepcopy(bonne("methode", e))
    faux["paragraphes"].append("Cela vient de l'anticyclone des Açores.")
    b = {"brouillon": {n: 0 for n in ordre}}
    p = {**e["plan"]}
    reponses = [p, bonne("temperature", e), bonne("incertitude", e), faux, bonne("resume", e),
                grille(b, ("methode", "pas_de_cause_inventee", "Cela vient de l'anticyclone des Açores.")), bonne("methode", e), grille(b)]
    s = _graphe(tmp_path, "g", reponses, e)
    r = demarrer("La chaleur dans le Souss", id_execution="g", services=s, chemin_memoire=tmp_path / "m.sqlite")
    assert r.attend_humain and r.etat["essais"] == {"redaction": 1} and r.etat["verification"]["erreurs"] == [] and r.etat["appels_llm"] == 8
    assert "Açores" not in json.dumps(r.etat["brouillon"], ensure_ascii=False)

    s = _graphe(tmp_path, "g", [*(bonne(n, e) for n in ordre), grille(b)], e)
    r = reprendre("g", "corriger", "Parle plus simplement.", services=s, chemin_memoire=tmp_path / "m.sqlite")
    assert r.attend_humain and "corriger" not in r.reponses and "Parle plus simplement." in s.client.fournisseur.recus[0]


def test_erreurs_restantes_montrees_a_l_humain(tmp_path):
    e = etat(variables=("tasmax",))
    ordre, phrase = ["temperature", "incertitude", "methode", "resume"], "Cela vient de l'anticyclone des Açores."
    faux = bonne("methode", e)
    faux["paragraphes"].append(phrase)
    g = grille({"brouillon": {n: 0 for n in ordre}}, ("methode", "pas_de_cause_inventee", phrase))
    s = _graphe(tmp_path, "g", [e["plan"], bonne("temperature", e), bonne("incertitude", e), faux, bonne("resume", e), g, faux, g, faux, g], e)
    r = demarrer("La chaleur dans le Souss", id_execution="g", services=s, chemin_memoire=tmp_path / "m.sqlite")
    assert r.attend_humain and any("1 erreur(s) restent" in a for a in r.etat["alertes"])
    assert "## Défauts connus du texte" in en_texte(contenu(r.etat)) and phrase in contenu(r.etat).erreurs[0]


def test_annexe_avec_signes():
    c = contenu({**etat([*FAITS, fait(10, "TX35", "oriental", PRES, "ssp245", 0.2, 0.1, 0.4, "jours", "5/5", "solide")]), "brouillon": {}, "verification": None})
    valeurs = {ligne[0]: ligne[5] for ligne in c.annexe}
    assert valeurs["F001"].startswith("+5,2") and valeurs["F004"] == "−38\u00a0% (entre −62 et −20\u00a0%)" and valeurs["F005"].startswith("−6") and valeurs["F010"].startswith("0")
    assert LOIN in {ligne[3] for ligne in c.annexe}

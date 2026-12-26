"""Graphe : il se termine toujours, il se met en pause, et il reprend dans un autre programme."""
import json
import subprocess
import sys
import textwrap

import pytest

from src.agents import lancement
from src.agents.etat import STATUTS_FINAUX
from src.agents.lancement import ReponseImpossible, demarrer, lire, reprendre
from src.agents.regles import methode_de_repli
from src.agents.superviseur import Services
from src.config import RACINE, charger_config
from src.journal import Journal, lire_trace

DEMANDE = "La chaleur et la pluie à Agadir en 2050"
CINQ = ["EC-Earth3", "GFDL-ESM4", "NorESM2-MM", "IPSL-CM6A-LR", "MPI-ESM1-2-HR"]


def faux_agents(**remplaces):
    """Agents instantanés. `appels` note l'ordre de passage."""
    appels = []

    def agent(nom, resultat):
        def f(etat, services):
            appels.append(nom)
            r = remplaces.get(nom, resultat)
            return r(etat) if callable(r) else r
        return f

    choix = {v: methode_de_repli(v) for v in ("tasmax", "pr")}
    retenus = [{"modele": m, "score_cite": 0.5, "raison": "r"} for m in CINQ]
    normaux = {"collecteur": {"selection": {"retenus": retenus, "remplacants": [], "ecartes": [], "reserve": ""}},
               "downscaler": {"choix_methodes": choix}, "evaluateur": {"bilan": {}}, "faits": {"faits": []},
               "redacteur": {"brouillon": {"a": {}}}, "verificateur": {"verification": {"erreurs": []}}, "mise_en_page": {"pdf": {}}, "publication": {"statut": "publie"}}
    return {n: agent(n, r) for n, r in normaux.items()}, appels


@pytest.fixture
def monde(tmp_path):
    """Lance avec de faux agents, dans un dossier temporaire."""
    memoire = tmp_path / "memoire.sqlite"

    class M:
        def services(self, **remplaces):
            agents, self.appels = faux_agents(**remplaces)
            return Services(Journal("t", tmp_path), agents, None)

        def demarrer(self, demande=DEMANDE, **remplaces):
            return demarrer(demande, id_execution="t", sans_llm=True, services=self.services(**remplaces), chemin_memoire=memoire)

        def reprendre(self, decision=None, **remplaces):
            return reprendre("t", decision, "merci", services=self.services(**remplaces), chemin_memoire=memoire)

    m = M()
    m.memoire, m.dossier = memoire, tmp_path
    return m


def leve(erreur):
    def f(etat):
        raise erreur
    return f


NORMAL = ["collecteur", "downscaler", "faits", "evaluateur", "redacteur", "verificateur", "mise_en_page"]


def test_circuit_normal_jusqu_a_la_pause_puis_approbation(monde):
    s = monde.demarrer()
    assert monde.appels == NORMAL and s.attend_humain and s.etat["statut"] == "attente" and s.reponses == ["approuver", "corriger", "refuser"]
    s = monde.reprendre("approuver")
    assert monde.appels == ["publication"] and s.finie and s.etat["commentaire_humain"] == "merci"


def test_refuser_ne_publie_pas(monde):
    monde.demarrer()
    s = monde.reprendre("refuser")
    assert s.etat["statut"] == "refuse" and monde.appels == []


def test_corriger_une_fois_puis_trancher(monde):
    monde.demarrer()
    s = monde.reprendre("corriger")
    assert monde.appels == ["redacteur", "verificateur", "mise_en_page"] and s.reponses == ["approuver", "refuser"]
    with pytest.raises(ReponseImpossible, match="Possibles : approuver, refuser"):
        monde.reprendre("corriger")


def test_hors_sujet_aucun_agent_lance(monde):
    s = monde.demarrer("Quel temps fera-t-il demain à Paris ?")
    assert s.etat["statut"] == "hors_perimetre" and monde.appels == [] and s.etat["message"]


def test_la_pause_n_ecrit_rien(monde):
    monde.demarrer()
    avant = {p: p.read_bytes() for p in monde.dossier.rglob("*.jsonl")}
    assert monde.reprendre().attend_humain                     # sans décision : on relit seulement
    assert {p: p.read_bytes() for p in monde.dossier.rglob("*.jsonl")} == avant
    monde.reprendre("approuver")
    assert [e["agent"] for e in lire_trace("t", monde.dossier)].count("approbation") == 0


def test_reponses_impossibles(monde):
    with pytest.raises(ReponseImpossible, match="Aucune exécution"):
        lire("t", monde.memoire)
    monde.demarrer()
    with pytest.raises(ReponseImpossible, match="existe déjà"):
        monde.demarrer()
    with pytest.raises(ReponseImpossible, match="inconnue"):
        lire("autre", monde.memoire)
    with pytest.raises(ReponseImpossible, match="Modèles inconnus"):
        demarrer(DEMANDE, modeles=["GPT"], services=monde.services(), chemin_memoire=monde.memoire)
    monde.reprendre("refuser")
    with pytest.raises(ReponseImpossible, match="finie"):
        monde.reprendre("approuver")
    assert lancement.derniere(monde.memoire) == "t"


CASSE = {"modeles_casses": ["EC-Earth3"], "choix_methodes": {}}


@pytest.mark.parametrize("pannes, statut", [
    ({"downscaler": {"choix_methodes": {}}}, "attente"),                                   # aucune méthode, jamais
    ({"downscaler": CASSE}, "attente"),                                                    # modèle cassé jamais remplacé
    ({"downscaler": {"modeles_casses": CINQ, "choix_methodes": {}}}, "arrete"),            # tous cassés
    ({"verificateur": {"verification": {"erreurs": [{}]}}}, "attente"),                    # texte toujours faux
    ({"downscaler": CASSE, "verificateur": {"verification": {"erreurs": [{}]}}}, "attente"),
    ({"evaluateur": {**CASSE, "bilan": {}}, "verificateur": {"verification": {"erreurs": [{}]}}}, "attente"),
    ({"verificateur": {"modeles_casses": ["EC-Earth3"], "verification": {"erreurs": [{}]}}}, "attente"),    # le pire : tout est refait
    *(({nom: leve(OSError("panne"))}, "arrete") for nom in NORMAL),                        # un nœud échoue toujours
])
def test_toute_panne_se_termine(monde, pannes, statut):
    s = monde.demarrer(**pannes)
    assert s.etat["statut"] == statut and (s.finie or s.attend_humain)
    assert max((s.etat.get("essais") or {"": 0}).values()) <= 2
    if s.finie:
        assert s.etat["statut"] in STATUTS_FINAUX and s.etat["message"]


def test_le_pire_cas_tient_sous_la_limite_du_graphe(monde):
    """Chaque boucle va au bout, l'une après l'autre : modèle, imprévu, méthode, rédaction."""
    tours = []

    def verificateur(etat):
        tours.append(1)
        if len(tours) <= 3:                                        # toute la chaîne est refaite, trois fois
            return {"modeles_casses": [CINQ[len(tours) - 1]], "verification": {"erreurs": []}}
        if len(tours) <= 5:
            raise OSError("panne")
        return {"verification": {"erreurs": [{}]}}
    vus = []
    agents = {"collecteur": lambda e: {"selection": {"retenus": [{"modele": m} for m in [*CINQ, "MRI-ESM2-0", "INM-CM5-0"]
                                                                if m not in (e.get("modeles_casses") or [])][:5], "ecartes": []}},
              "downscaler": {"choix_methodes": {}}, "verificateur": verificateur}
    s = demarrer(DEMANDE, id_execution="t", sans_llm=True, services=monde.services(**agents), chemin_memoire=monde.memoire,
                 suivre=lambda nom, _: vus.append(nom))
    assert s.attend_humain
    assert s.etat["essais"] == {"modele": 2, "methode": 2, "imprevu": 2, "redaction": 2}
    assert len(vus) + 1 < charger_config()["limites"]["recursion_graphe"]
    print(len(vus) + 1)


def test_les_compteurs_survivent_a_une_reprise(monde):
    s = monde.demarrer(downscaler=CASSE)
    assert s.etat["essais"]["modele"] == 2 and any("Ensemble réduit à 4" in a for a in s.etat["alertes"])
    assert lire("t", monde.memoire).etat["essais"]["modele"] == 2


def test_une_erreur_passagere_est_reessayee(monde):
    fois = []

    def capricieux(etat):
        fois.append(1)
        if len(fois) == 1:
            raise ConnectionError("coupure")
        return {"faits": []}
    s = monde.demarrer(faits=capricieux)
    assert s.attend_humain and monde.appels.count("faits") == 2 and monde.appels.count("downscaler") == 1


def test_l_etat_reste_petit_et_en_json(monde):
    s = monde.demarrer()
    assert len(json.dumps(s.etat)) < 20_000


def test_programme_tue_puis_reprise_dans_un_autre_programme(tmp_path):
    """Le premier programme meurt au milieu du Downscaler. Le second continue sans refaire le Collecteur."""
    commun = textwrap.dedent(f"""
        import os, sys
        from pathlib import Path
        sys.path[:0] = [{str(RACINE)!r}, {str(RACINE / 'tests')!r}]
        from test_graphe import DEMANDE, faux_agents
        from src.agents.lancement import demarrer, reprendre
        from src.agents.superviseur import Services
        from src.journal import Journal
        dossier = Path({str(tmp_path)!r})
        options = dict(chemin_memoire=dossier / "memoire.sqlite")
    """)
    tue = commun + "agents, _ = faux_agents(downscaler=lambda e: os._exit(9))\n" \
                   "demarrer(DEMANDE, id_execution='tue', services=Services(Journal('tue', dossier), agents), **options)\n"
    suite = commun + "agents, appels = faux_agents()\n" \
                     "s = reprendre('tue', services=Services(Journal('tue', dossier), agents), **options)\n" \
                     "print(','.join(appels), s.attend_humain)\n"
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", tue], cwd=RACINE, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 9, r.stderr
    r = subprocess.run([sys.executable, "-X", "utf8", "-c", suite], cwd=RACINE, capture_output=True, text=True, encoding="utf-8")
    assert r.stdout.split() == ["downscaler,faits,evaluateur,redacteur,verificateur,mise_en_page", "True"], r.stderr


def test_reprise_garde_le_budget_deja_consomme(tmp_path):
    services, _ = lancement.preparer_services("x", True, 7, tmp_path)
    assert services.budget.utilises == 7


def test_les_appels_au_llm_sont_comptes_dans_l_etat(tmp_path):
    from test_superviseur import PLAN, client

    agents, _ = faux_agents()
    c = client(PLAN)
    s = demarrer(DEMANDE, id_execution="t", services=Services(Journal("t", tmp_path), agents, c, c.budget), chemin_memoire=tmp_path / "m.sqlite")
    assert s.etat["appels_llm"] == 1 and s.etat["plan"]["zones"] == ["souss_massa"]

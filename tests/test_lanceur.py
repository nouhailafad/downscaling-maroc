"""Le lanceur : une seule exécution par clic, rien ne se perd, et des erreurs lisibles."""
import functools
import threading
import time
from types import SimpleNamespace

import pytest
from test_graphe import faux_agents, leve

from src.agents import lancement, lanceur
from src.agents.lancement import ReponseImpossible
from src.agents.superviseur import Services
from src.journal import Journal

DEMANDE = "La chaleur et la pluie à Agadir en 2050"


@pytest.fixture
def monde(monkeypatch, tmp_path):
    """Le vrai lanceur et le vrai graphe, avec de faux agents et un dossier temporaire."""
    memoire, departs = tmp_path / "memoire.sqlite", []

    class M:
        remplaces: dict = {}

        def attendre(self, identifiant, s=20):
            lanceur._TRAVAUX[identifiant].fil.join(s)
            assert not lanceur._TRAVAUX[identifiant].actif
            return lanceur.etat(identifiant)

    m = M()

    def services(identifiant):
        agents, m.appels = faux_agents(**m.remplaces)
        return Services(Journal(identifiant, tmp_path), agents, None)

    def demarrer(demande, id_execution, **options):
        departs.append((demande, options))
        return lancement.demarrer(demande, id_execution=id_execution, services=services(id_execution), chemin_memoire=memoire, **options)

    def reprendre(id_execution, **reponse):
        departs.append((id_execution, reponse))
        return lancement.reprendre(id_execution, services=services(id_execution), chemin_memoire=memoire, **reponse)
    monkeypatch.setattr(lanceur, "lancement", SimpleNamespace(demarrer=demarrer, reprendre=reprendre, nouvel_identifiant=lancement.nouvel_identifiant,
                                                               lire=functools.partial(lancement.lire, chemin_memoire=memoire)))
    monkeypatch.setattr(lanceur, "DOSSIER", tmp_path)
    monkeypatch.setattr(lanceur, "_TRAVAUX", {})
    m.departs, m.dossier = departs, tmp_path
    return m


def lent(porte):
    def f(etat):
        porte.wait(20)
        return {"faits": []}
    return f


def test_rend_la_main_tout_de_suite_puis_finit(monde):
    porte = threading.Event()
    monde.remplaces = {"faits": lent(porte)}
    i = lanceur.demarrer(DEMANDE)
    for _ in range(200):
        e = lanceur.etat(i)
        if e["actuelle"] and e["actuelle"]["agent"] == "faits":
            break
        time.sleep(0.02)
    assert e["en_cours"] and e["actuelle"]["agent"] == "faits" and [x["agent"] for x in e["etapes"]] == ["superviseur", "collecteur", "downscaler"]
    porte.set()
    e = monde.attendre(i)
    assert e["situation"] == "attente" and e["reponses"] == ["approuver", "corriger", "refuser"] and e["actuelle"] is None


def test_deux_clics_une_seule_execution(monde):
    porte, ids = threading.Event(), []
    monde.remplaces = {"faits": lent(porte)}
    clics = [threading.Thread(target=lambda: ids.append(lanceur.demarrer(DEMANDE))) for _ in range(8)]
    for c in clics:
        c.start()
    for c in clics:
        c.join()
    porte.set()
    monde.attendre(ids[0])
    assert len(set(ids)) == 1 and len(monde.departs) == 1


def test_meme_question_plus_tard_nouvelle_execution(monde, monkeypatch):
    i = lanceur.demarrer(DEMANDE)
    monde.attendre(i)
    monkeypatch.setattr(lanceur, "DOUBLE_CLIC_S", 0.0)
    j = lanceur.demarrer(DEMANDE)
    monde.attendre(j)
    assert i != j


def test_une_autre_question_attend(monde):
    porte = threading.Event()
    monde.remplaces = {"faits": lent(porte)}
    i = lanceur.demarrer(DEMANDE)
    with pytest.raises(lanceur.LancementRefuse, match="Une autre question est en cours"):
        lanceur.demarrer("La pluie à Oujda")
    assert lanceur.en_cours() == i
    porte.set()
    monde.attendre(i)
    assert lanceur.en_cours() is None


@pytest.mark.parametrize("demande, options, motif", [("   ", {}, "Écris une question"), ("a" * 5000, {}, "trop longue"), (DEMANDE, {"modele": "x"}, "Options inconnues"), (DEMANDE, {"sans_llm": "oui"}, "Options inconnues")])
def test_demande_refusee_avant_de_partir(monde, demande, options, motif):
    with pytest.raises(lanceur.LancementRefuse, match=motif):
        lanceur.demarrer(demande, options)
    assert monde.departs == []


def test_relire_ne_relance_rien(monde):
    i = lanceur.demarrer(DEMANDE)
    monde.attendre(i)
    lanceur._TRAVAUX.clear()                             # comme après un redémarrage de l'application
    for _ in range(5):
        assert lanceur.etat(i)["situation"] == "attente"
    assert len(monde.departs) == 1


def test_repondre_une_fois(monde):
    i = lanceur.demarrer(DEMANDE)
    monde.attendre(i)
    lanceur.repondre(i, "approuver", par="Amina")
    e = monde.attendre(i)
    assert e["situation"] == "publie" and [x["agent"] for x in e["etapes"]][-2:] == ["humain", "publication"]
    with pytest.raises(lanceur.LancementRefuse, match="déjà terminée"):
        lanceur.repondre(i, "approuver")
    assert len(monde.departs) == 2


def test_reponse_impossible_refusee(monde):
    i = lanceur.demarrer(DEMANDE)
    monde.attendre(i)
    with pytest.raises(lanceur.LancementRefuse, match="pas possible"):
        lanceur.repondre(i, "danser")


def test_execution_coupee_puis_reprise(monde, monkeypatch):
    monde.remplaces = {"faits": leve(KeyboardInterrupt())}          # le programme est tué : rien n'est rattrapé
    monkeypatch.setattr(threading, "excepthook", lambda *_: None)
    i = lanceur.demarrer(DEMANDE)
    e = monde.attendre(i)
    assert e["situation"] == "interrompue" and e["actuelle"] is None
    monde.remplaces = {}
    lanceur.continuer(i)
    assert monde.attendre(i)["situation"] == "attente" and "collecteur" not in monde.appels


@pytest.mark.parametrize("erreur, phrase", [(KeyError("zone_x"), "Une erreur imprévue"), (MemoryError(), "plus assez de mémoire"), (PermissionError("C:\\x"), "ouvert dans un autre programme")])
def test_erreur_en_francais_et_detail_dans_la_trace(monde, monkeypatch, erreur, phrase):
    def casse(*a, **k):
        Journal(k["id_execution"], monde.dossier).ecrire("humain", "decision", "demande", "x")
        raise erreur
    monkeypatch.setattr(lanceur.lancement, "demarrer", casse)
    i = lanceur.demarrer(DEMANDE)
    e = monde.attendre(i)
    assert e["situation"] == "erreur" and phrase in e["message"] and "Traceback" not in e["message"] and "zone_x" not in e["message"]
    assert "Traceback" in (monde.dossier / i / "trace.jsonl").read_text(encoding="utf-8")


@pytest.mark.parametrize("identifiant", ["../../.env", "inconnue", "", "a" * 200])
def test_adresse_inconnue(monde, identifiant):
    with pytest.raises(ReponseImpossible, match="aucune exécution"):
        lanceur.etat(identifiant)


def test_boucles_et_echecs_visibles(monde):
    passages = iter([{"verification": {"erreurs": [{"section": "a"}, {"section": "a"}]}}, {"verification": {"erreurs": []}}])
    rate = iter([True, False])

    def downscaler(etat):
        if next(rate):
            raise OSError("disque")
        return faux_agents()[0]["downscaler"](etat, None)
    monde.remplaces = {"verificateur": lambda e: next(passages), "downscaler": downscaler}
    i = lanceur.demarrer(DEMANDE)
    e = monde.attendre(i)
    types = [(x["agent"], x["type"]) for x in e["etapes"]]
    assert ("downscaler", "echec") in types and ("downscaler", "retour") in types and ("redacteur", "retour") in types
    assert next(x for x in e["etapes"] if x["agent"] == "redacteur" and x["type"] == "retour")["texte"] == "2 erreurs dans le texte"


def test_l_attente_humaine_ne_compte_pas():
    def ev(s, agent, entree):
        return {"heure": f"2026-12-26T10:00:{s:02d}+01:00", "agent": agent, "entree": entree, "type": "decision", "sortie": ""}
    suite = [ev(0, "humain", "demande"), ev(5, "superviseur", "x"), ev(45, "humain", "reprise"), {**ev(50, "publication", "nœud terminé"), "type": "outil", "duree_s": 1.0}]
    for e in suite:
        e.setdefault("duree_s", None)
    assert lanceur._pauses(suite) == 40 and [x["a_s"] for x in lanceur.deroulement(suite)[0]] == [5, 10]


@pytest.mark.parametrize("numero, situation", [("999999999", "interrompue"), (None, "en_cours"), ("illisible", "en_cours")])
def test_programme_tue_ou_autre_programme(monde, numero, situation):
    """Tué : on propose la reprise tout de suite. Lancé dans un terminal : on montre qu'il avance."""
    monde.remplaces = {"faits": leve(KeyboardInterrupt())}
    with pytest.raises(KeyboardInterrupt):
        lanceur.lancement.demarrer(DEMANDE, "coupee")
    if numero:
        lanceur._marque("coupee").write_text(numero)
    assert lanceur.etat("coupee")["situation"] == situation

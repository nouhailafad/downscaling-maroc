"""Calcul complet : protocole gelé, choix final réutilisé, reprise sans doublon, comparaison des deux ordinateurs."""
import copy
import sys

import pandas as pd
import pytest

from src.agents import collecteur
from src.agents.superviseur import Services
from src.config import RACINE, charger_config
from src.journal import Journal
from src.llm.client import Budget
from src.science import gel
from tests.test_collecteur import CINQ, proposition, tableau

sys.path.insert(0, str(RACINE / "scripts"))
import calcul_complet as cc  # noqa: E402


def test_le_protocole_est_gele():
    assert charger_config()["validation"]["seuils_geles"] is True
    assert gel.verifier_gel() == charger_config()["protocole_gele"]["empreinte"]


@pytest.mark.parametrize("chemin, valeur", [(("validation", "seuils", "pr", "ecart_signal_max"), 12.0), (("validation", "poids", "biais"), 0.4),
                                            (("nombre_modeles_retenus",), 4), (("periodes", "passe"), [1981, 2010])])
def test_un_seuil_change_apres_le_gel_est_refuse(monkeypatch, chemin, valeur):
    c = copy.deepcopy(charger_config())
    d = c
    for k in chemin[:-1]:
        d = d[k]
    d[chemin[-1]] = valeur
    monkeypatch.setattr(gel, "charger_config", lambda: c)
    with pytest.raises(gel.ProtocoleModifie, match="a changé"):
        gel.verifier_gel()


@pytest.fixture
def services(tmp_path):
    return Services(Journal("essai", tmp_path), {}, None, Budget(5))


def test_choix_gele_reutilise_puis_repare(monkeypatch, services):
    retenus = [*CINQ[:4], "INM-CM5-0"]                                       # différent de la règle par défaut
    collecteur.geler_selection(proposition(retenus, ("MRI-ESM2-0", "IPSL-CM6A-LR")), "agent Collecteur")
    monkeypatch.setattr(collecteur, "lire_candidats", lambda casses=(): tableau())
    noms = lambda maj: [m["modele"] for m in maj["selection"]["retenus"]]  # noqa: E731
    assert noms(collecteur.collecter({"options": {}}, services)) == retenus
    assert noms(collecteur.collecter({"options": {"rechoisir": True}}, services)) == CINQ
    monkeypatch.setattr(collecteur, "lire_candidats", lambda casses=(): tableau(INM="absent"))       # un fichier a disparu depuis
    maj = collecteur.collecter({"options": {}}, services)
    assert "INM-CM5-0" not in noms(maj) and len(noms(maj)) == 5 and maj["alertes"]


def test_choix_gele_abime_n_est_pas_ignore():
    collecteur.SELECTION_FINALE.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError):
        collecteur.selection_gelee()


def test_arret_puis_reprise_sans_doublon(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cc, "dossier_donnees", lambda: tmp_path)
    monkeypatch.setattr(cc, "JOURNAL", tmp_path / "journal.csv")
    (tmp_path / "indices").mkdir()
    calculs, panne = [], {"c"}

    def tache(nom):
        chemin = tmp_path / "indices" / f"{nom}.nc"
        if chemin.exists():
            return
        if nom in panne:
            raise KeyboardInterrupt
        calculs.append(nom)
        chemin.write_text("ok")

    taches = [(n, lambda n=n: tache(n)) for n in "abcd"]
    with pytest.raises(KeyboardInterrupt):
        cc.executer_taches("Essai", taches)
    assert calculs == ["a", "b"] and len((tmp_path / "journal.csv").read_text(encoding="utf-8").splitlines()) == 2
    panne.clear()
    cc.executer_taches("Essai", taches)
    assert calculs == list("abcd")
    assert "calculés cette fois : 2." in capsys.readouterr().out
    cc.executer_taches("Essai", taches)
    assert "calculés cette fois : 0." in capsys.readouterr().out


def _valeurs(**autres):
    base = {"methode": "QDM", "indicateur": "TXmoy", "zone": "sud", "periode": "2041-2060", "scenario": "ssp245", "unite": "°C"}
    return pd.DataFrame([{"modele": m, **base, "changement": x} for m, x in autres.items()])


def test_comparaison_des_deux_ordinateurs(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cc, "REFERENCE_CSV", tmp_path / "ref.csv")
    _valeurs(A=2.0, B=3.0).to_csv(tmp_path / "ref.csv", index=False)
    assert cc.comparer(_valeurs(A=2.0, B=3.01))
    assert not cc.comparer(_valeurs(A=2.0, B=3.5))
    assert cc.comparer(_valeurs(A=2.0, C=9.0))                               # C n'est pas dans la référence : dit, pas compté comme une erreur
    assert "non comparés : B, C" in capsys.readouterr().out
    assert not cc.comparer(_valeurs(C=9.0))


def test_reference_complete():
    """Sept modèles, trois méthodes, huit indicateurs, six zones, quatre périodes, deux scénarios."""
    t = pd.read_csv(cc.REFERENCE_CSV)
    assert len(t) == 7 * 3 * 8 * 6 * 4 * 2 == 8064 and not t.duplicated(["modele", "methode", "indicateur", "zone", "periode", "scenario"]).any()
    assert t.changement.notna().all() and set(CINQ) <= set(t.modele)


@pytest.mark.parametrize("repond", [True, False])
def test_choix_de_l_agent_enregistre_seulement_s_il_est_accepte(monkeypatch, tmp_path, capsys, repond):
    from evaluation.scenarios import LLMMuet, LLMSimule
    from src.llm.client import ClientLLM

    journal, budget = Journal("essai", tmp_path), Budget(25)
    client = ClientLLM(LLMSimule() if repond else LLMMuet(), budget, None, journal)
    monkeypatch.setattr(cc, "preparer_services", lambda nom, sans_llm: (Services(journal, {}, client, budget), []))
    monkeypatch.setattr(cc, "RACINE", tmp_path)
    monkeypatch.setattr(collecteur, "lire_candidats", lambda casses=(): tableau())
    selection = cc.choisir_les_modeles(sans_llm=False, rechoisir=False)
    if repond:
        gelee = collecteur.selection_gelee()
        assert gelee["origine"] == "agent Collecteur" and [m["modele"] for m in gelee["selection"]["retenus"]] == CINQ
        assert cc.choisir_les_modeles(sans_llm=False, rechoisir=False) == selection                    # la deuxième fois : relue
        assert "déjà enregistrée" in capsys.readouterr().out
    else:
        assert selection is None and not collecteur.SELECTION_FINALE.exists()

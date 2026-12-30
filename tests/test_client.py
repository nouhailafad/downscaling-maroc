"""Client LLM : cache, budget, correction unique, erreurs réelles du fournisseur, réponses enregistrées."""
import json
from typing import Literal

import httpx
import pytest
from pydantic import BaseModel

from src.agents.contrats import CONTRAT_DU_PROMPT
from src.config import RACINE
from src.journal import Journal, lire_trace
from src.llm import fournisseur as f
from src.llm.client import BudgetEpuise, Budget, ClientLLM, SortieInvalide, extraire_json
from src.llm.enregistrement import EnregistrerFournisseur, FauxFournisseur, RejouerFournisseur

BON = '{"couleur": "bleu", "note": 3}'
FAUX = '{"couleur": "vert", "note": "beaucoup"}'


class Exemple(BaseModel):
    couleur: Literal["bleu", "rouge"]
    note: int


def _client(tmp_path, *reponses, budget=25):
    faux = FauxFournisseur(list(reponses))
    return ClientLLM(faux, Budget(budget), tmp_path / "cache", Journal("essai", tmp_path)), faux


@pytest.mark.parametrize("texte, attendu", [
    (BON, 3), ("Voici :\n```json\n" + BON + "\n```\nBonne journée {ami}", 3), ('Fait {{F012}} : {"note": 1}', 1), ('[{"note": 5}]', 5),
    ('{"note": 2, "t": "ligne\nsuivante"}', 2),
])
def test_json_trouve(texte, attendu):
    assert extraire_json(texte)["note"] == attendu


@pytest.mark.parametrize("texte, mot", [("", "vide"), ("désolé", "aucun objet"), ('{"a": {"note": 1}, "b": "cou', "incomplet")])
def test_json_absent_ou_coupe(texte, mot):
    with pytest.raises(ValueError, match=mot):
        extraire_json(texte)


def test_reponse_valide_puis_cache(tmp_path):
    client, faux = _client(tmp_path, BON)
    assert client.appeler("a", "s", "u", Exemple) == client.appeler("a", "s", "u", Exemple)
    assert client.budget.utilises == 1 and len(faux.recus) == 1
    assert [e["cache"] for e in lire_trace("essai", tmp_path)] == [False, True]


def test_cache_change_avec_la_question_ou_la_temperature(tmp_path):
    client, _ = _client(tmp_path, BON, BON, BON, BON)
    client.appeler("a", "s", "u", Exemple)
    client.appeler("a", "s", "autre", Exemple)
    client.appeler("a", "autre", "u", Exemple)
    client.appeler("a", "s", "u", Exemple, temperature=0.9)
    assert client.budget.utilises == 4


def test_cache_abime_refait(tmp_path):
    client, _ = _client(tmp_path, BON, BON)
    client.appeler("a", "s", "u", Exemple)
    fichier, = (tmp_path / "cache").glob("*.json")
    for contenu in ("coupé {", '{"reponse": {"couleur": "vert"}}'):
        fichier.write_text(contenu, encoding="utf-8")
        assert client._lire_cache(fichier, Exemple) is None
    client.appeler("a", "s", "u", Exemple)
    assert client.budget.utilises == 2


def test_une_correction_avec_les_erreurs_exactes(tmp_path):
    client, faux = _client(tmp_path, FAUX, BON)
    assert client.appeler("a", "s", "u", Exemple).couleur == "bleu"
    assert "couleur : Input should be 'bleu' or 'rouge'" in faux.recus[1] and "note :" in faux.recus[1] and FAUX in faux.recus[1]
    assert [e["type"] for e in lire_trace("essai", tmp_path)] == ["llm", "boucle", "llm"]


def test_deux_reponses_invalides_puis_arret(tmp_path):
    client, faux = _client(tmp_path, FAUX, "")
    with pytest.raises(SortieInvalide, match="vide"):
        client.appeler("a", "s", "u", Exemple)
    assert len(faux.recus) == 2 and not (tmp_path / "cache").exists()
    assert lire_trace("essai", tmp_path)[-1]["type"] == "alerte"


def test_budget_compte_aussi_les_corrections(tmp_path):
    client, faux = _client(tmp_path, FAUX, BON, budget=1)
    with pytest.raises(BudgetEpuise):
        client.appeler("a", "s", "u", Exemple)
    assert len(faux.recus) == 1


# --- vraie bibliothèque openai, serveur imité : les erreurs ont la forme réelle

def _imiter(monkeypatch, *reponses):
    from openai import OpenAI
    reste, pauses = list(reponses), []

    def serveur(requete):
        r = reste.pop(0)
        if isinstance(r, Exception):
            raise r
        code, corps = r
        return httpx.Response(code, json=corps)

    api = OpenAI(base_url="https://exemple.test/v1/", api_key="x", max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(serveur)))
    monkeypatch.setenv("GEMINI_API_KEY", f"cle-de-test-{id(api)}")      # chaque clé a son compteur
    monkeypatch.setattr(f, "_client_openai", lambda *_: api)
    fournisseur = f.fournisseur_reel()
    fournisseur._attendre = pauses.append
    return fournisseur, pauses


def _corps(texte):
    return 200, {"id": "1", "object": "chat.completion", "created": 1, "model": "m", "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7},
                 "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": texte}}]}


def _quota(nom):
    return 429, [{"error": {"code": 429, "message": "quota", "status": "RESOURCE_EXHAUSTED",
                            "details": [{"violations": [{"quotaId": nom}]}, {"retryDelay": "27s"}]}}]


def test_vraie_bibliotheque_surcharge_reseau_puis_reponse(monkeypatch):
    fournisseur, pauses = _imiter(monkeypatch, _quota("GenerateRequestsPerMinutePerProjectPerModel-FreeTier"),
                                  httpx.ConnectError("pas de réseau"), (503, {"error": {"message": "surcharge"}}), _corps(BON))
    messages = []
    r = fournisseur.completer("s", "u", signaler=messages.append)
    assert (r.texte, r.tokens) == (BON, 7) and pauses == [28, 2, 15]
    assert "429" in messages[0] and "pas de réseau" in messages[1]


def test_vrai_client_se_construit(monkeypatch):
    """Sans réseau : la construction du client suffit à voir une erreur de réglage."""
    monkeypatch.setenv("GEMINI_API_KEY", "fausse-valeur")
    api = f._client_openai()
    assert api.timeout.connect == f.DELAI_CONNEXION_S and api.timeout.read == 60 and api.max_retries == 0
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(f.CleRefusee, match="vide"):
        f._client_openai()


def test_connexion_instable_ne_coute_rien(monkeypatch):
    coupures = [httpx.ConnectError("getaddrinfo failed"), httpx.ConnectTimeout("timed out")] * 2
    fournisseur, pauses = _imiter(monkeypatch, *coupures, _corps(BON), *[httpx.ConnectError("getaddrinfo failed")] * 6)
    budget = Budget(1)                                                    # une seule requête permise
    client = ClientLLM(fournisseur, budget, None)
    assert client.appeler("a", "s", "u", Exemple).note == 3
    assert pauses == [2, 4, 8, 15] and budget.utilises == 1 and fournisseur._acces[0].compteur.etat(fournisseur.modeles[0])["demandes"] == 1
    budget.maximum = 2
    with pytest.raises(f.FournisseurIndisponible, match="Vérifie Internet.*getaddrinfo"):
        client.appeler("a", "s", "autre", Exemple)
    assert budget.utilises == 1


def test_vraie_bibliotheque_erreurs_definitives(monkeypatch):
    cas = [(_quota("GenerateRequestsPerDayPerProjectPerModel-FreeTier"), f.QuotaDuJourEpuise),
           ((400, [{"error": {"code": 400, "message": "API key not valid. Please pass a valid API key."}}]), f.CleRefusee),
           ((404, {"error": {"message": "model not found"}}), f.FournisseurIndisponible),
           ((400, {"error": {"message": "bad request"}}), f.FournisseurIndisponible)]
    for reponse, attendue in cas:
        fournisseur, pauses = _imiter(monkeypatch, reponse)
        with pytest.raises(attendue):
            fournisseur.completer("s", "u")
        assert pauses == []


# --- enregistrer puis rejouer

def test_enregistrer_puis_rejouer(tmp_path):
    enregistreur = EnregistrerFournisseur(FauxFournisseur([BON]), tmp_path / "r")
    ClientLLM(enregistreur, Budget(5), None).appeler("a", "s", "question  longue", Exemple)
    rejeu = ClientLLM(RejouerFournisseur(tmp_path / "r"), Budget(0), None)
    assert rejeu.appeler("a", "autre système", "question longue", Exemple).note == 3
    with pytest.raises(f.FournisseurIndisponible, match="Aucune réponse enregistrée"):
        rejeu.appeler("a", "s", "jamais posée", Exemple)


ENREGISTREMENTS = sorted((RACINE / "tests" / "enregistrements").glob("*.json"))


@pytest.mark.parametrize("chemin", ENREGISTREMENTS, ids=lambda p: p.stem)
def test_vraies_reponses_lues_sans_surprise(chemin):
    """Une vraie réponse est acceptée ou refusée proprement. Elle ne fait jamais planter le programme."""
    d = json.loads(chemin.read_text(encoding="utf-8"))
    try:
        CONTRAT_DU_PROMPT[d["agent"]].model_validate(extraire_json(d["reponse"]))
    except ValueError:
        pass


# --- hors ligne

def test_hors_ligne_relit_le_cache_sans_reseau(tmp_path, monkeypatch):
    """Même clé de cache que le vrai fournisseur : une réponse gardée en ligne sert hors ligne."""
    import socket

    from pydantic import BaseModel

    from src.llm.client import Budget, ClientLLM
    from src.llm.enregistrement import FauxFournisseur
    from src.llm.fournisseur import FournisseurHorsLigne, HorsLigne

    class R(BaseModel):
        mot: str
    en_ligne = FauxFournisseur(['{"mot": "pluie"}'])
    en_ligne.modeles = FournisseurHorsLigne().modeles
    assert ClientLLM(en_ligne, Budget(5), tmp_path).appeler("a", "s", "question", R).mot == "pluie"

    def interdit(*a, **k):
        raise AssertionError("appel réseau")
    monkeypatch.setattr(socket.socket, "connect", interdit)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    budget = Budget(5)
    client = ClientLLM(FournisseurHorsLigne(), budget, tmp_path)
    assert client.appeler("a", "s", "question", R).mot == "pluie"
    with pytest.raises(HorsLigne) as e:
        client.appeler("a", "s", "autre question", R)
    assert budget.utilises == 0 and e.value.raison == "hors ligne, réponse jamais gardée"


def test_chaque_erreur_a_une_raison_lisible():
    from src.llm.client import ERREURS_LLM
    from src.llm.fournisseur import CleRefusee, HorsLigne, QuotaDuJourEpuise
    raisons = [e.raison for e in (*ERREURS_LLM, QuotaDuJourEpuise, CleRefusee, HorsLigne)]
    assert len(set(raisons)) == len(raisons) == 6

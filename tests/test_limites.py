"""Les limites de Gemini : gardées dans un fichier, partagées entre les programmes. Et l'ajout de la clé, sans jamais l'afficher."""
import datetime
import json
import subprocess
import sys
import textwrap

import pytest
from test_llm import Erreur, _scenario

from src.config import RACINE
from src.llm import compteur as cp
from src.llm import fournisseur as f

sys.path.insert(0, str(RACINE / "scripts"))
import cle as script  # noqa: E402

JOUR = "quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier"
CLE = "AIzaFausseCleDeTest0123456789"


class Horloge:
    def __init__(self, texte="2026-12-27 15:00"):
        self.t = datetime.datetime.fromisoformat(texte).replace(tzinfo=datetime.UTC).timestamp()

    def __call__(self):
        return self.t


@pytest.fixture
def horloge():
    return Horloge()


def compteur(tmp_path, horloge, cle="a", par_minute=3):
    return cp.Compteur(cle, par_minute, tmp_path / "limites.json", horloge)


# --- la minute

def test_deux_programmes_partagent_la_meme_minute(tmp_path, horloge):
    a, b = compteur(tmp_path, horloge), compteur(tmp_path, horloge)
    assert [a.reserver("m"), b.reserver("m"), a.reserver("m")] == [0, 0, 0]
    horloge.t += 20
    assert b.reserver("m") == pytest.approx(41)              # la plus ancienne demande sort après 60 s, plus une seconde de marge
    horloge.t += 41
    assert b.reserver("m") == 0 and a.etat("m")["demandes"] == 4
    assert a.reserver("autre modèle") == 0                   # chaque modèle a sa limite


def test_le_fournisseur_attend_puis_continue(tmp_path, horloge):
    pauses = []

    def attendre(s):
        pauses.append(s)
        horloge.t += s
    fournisseur = f.Fournisseur(["m"], lambda *_: "{}", attendre, compteur=compteur(tmp_path, horloge))
    for _ in range(7):
        fournisseur.completer("s", "u")
    assert pauses == [61, 61]


def test_une_demande_jamais_partie_ne_compte_pas(tmp_path, horloge):
    c = compteur(tmp_path, horloge)
    c.reserver("m")
    c.rendre("m")
    assert (c.etat("m")["demandes"], c.etat("m")["derniere_minute"]) == (0, 0)


# --- le jour

@pytest.mark.parametrize("maintenant, remise", [("2026-12-27 15:00", "2026-12-28 08:00"), ("2026-12-27 07:59", "2026-12-27 08:00"), ("2026-07-10 12:00", "2026-07-11 07:00")])
def test_remise_a_zero_a_minuit_en_californie(maintenant, remise):
    assert cp.prochaine_remise(Horloge(maintenant).t) == Horloge(remise).t


def test_sans_fuseau_horaire_sous_windows(monkeypatch):
    def absent(_):
        raise cp.ZoneInfoNotFoundError
    monkeypatch.setattr(cp, "ZoneInfo", absent)
    assert cp.prochaine_remise(Horloge().t) == Horloge("2026-12-28 08:00").t


def test_limite_du_jour_retenue_par_les_autres_programmes(tmp_path, horloge):
    envoyer, attendre, appels, pauses = _scenario(Erreur(429, JOUR), "{}")
    premier = f.Fournisseur(["m"], envoyer, attendre, compteur=compteur(tmp_path, horloge))
    with pytest.raises(f.QuotaDuJourEpuise, match="remise à zéro le"):
        premier.completer("s", "u")
    second = f.Fournisseur(["m"], envoyer, attendre, compteur=compteur(tmp_path, horloge))          # un autre programme, plus tard
    with pytest.raises(f.QuotaDuJourEpuise) as e:
        second.completer("s", "u")
    assert appels == ["m"] and pauses == [] and "retour le" in e.value.raison                         # aucune demande inutile
    horloge.t = Horloge("2026-12-28 08:01").t
    assert second.completer("s", "u").texte == "{}"                                                    # le lendemain, tout repart


def test_le_modele_de_secours_prend_la_suite(tmp_path, horloge):
    c = compteur(tmp_path, horloge)
    c.noter_epuise("m")
    envoyer, attendre, appels, _ = _scenario("{}")
    f.Fournisseur(["m", "secours"], envoyer, attendre, compteur=c).completer("s", "u")
    assert appels == ["secours"]


# --- le fichier

def test_un_fichier_abime_n_arrete_rien(tmp_path, horloge):
    c = compteur(tmp_path, horloge)
    for contenu in ("{coupé", "[]", '{"x/m": 3}', json.dumps({f"{c._cle}/m": {"remise": "faux"}})):
        c.fichier.write_text(contenu, encoding="utf-8")
        assert c.reserver("m") == 0 and c.etat("m")["demandes"] == 1


def test_un_verrou_oublie_est_ignore(tmp_path, horloge, monkeypatch):
    monkeypatch.setattr(cp, "VERROU_PERIME_S", 0.2)
    c = compteur(tmp_path, horloge)
    c.fichier.with_suffix(".verrou").touch()
    assert c.reserver("m") == 0 and not c.fichier.with_suffix(".verrou").exists()


def test_plusieurs_programmes_en_meme_temps(tmp_path):
    programme = textwrap.dedent(f"""
        import sys; sys.path.insert(0, {str(RACINE)!r})
        from pathlib import Path
        from src.llm.compteur import Compteur
        c = Compteur("a", 1000, Path(sys.argv[1]))
        for _ in range(25): c.reserver("m")
    """)
    p = [subprocess.Popen([sys.executable, "-c", programme, str(tmp_path / "limites.json")]) for _ in range(3)]
    assert [x.wait(60) for x in p] == [0, 0, 0]
    assert cp.Compteur("a", 1000, tmp_path / "limites.json").etat("m")["demandes"] == 75


def test_la_cle_n_est_jamais_dans_le_fichier(tmp_path, horloge):
    c = compteur(tmp_path, horloge, cle=CLE)
    c.reserver("m")
    assert CLE not in c.fichier.read_text(encoding="utf-8") and CLE[:12] not in c.fichier.read_text(encoding="utf-8")


# --- la commande

@pytest.fixture
def env(tmp_path, monkeypatch):
    chemin = tmp_path / ".env"
    chemin.write_text("# note\nGEMINI_API_KEY=\nEARTHENGINE_PROJET=projet-a\n", encoding="utf-8")
    monkeypatch.setattr(script, "ENV", chemin)
    monkeypatch.setattr(script.garder, "__defaults__", (chemin,))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return chemin


def coller(monkeypatch, texte, raison="", reponse="n"):
    monkeypatch.setattr(script.getpass, "getpass", lambda _: texte)
    monkeypatch.setattr(script, "essayer_cle", lambda _: raison)
    monkeypatch.setattr("builtins.input", lambda _: reponse)


def test_ajouter_une_cle(env, monkeypatch, capsys):
    coller(monkeypatch, f"  GEMINI_API_KEY={CLE}\n")
    assert script.ajouter() == 0
    assert env.read_text(encoding="utf-8") == f"# note\nGEMINI_API_KEY={CLE}\nEARTHENGINE_PROJET=projet-a\n"
    ecran = capsys.readouterr().out
    assert CLE not in ecran and "elle marche" in ecran and "par projet" in ecran


@pytest.mark.parametrize("texte, raison, mot", [("", "", "Rien n'a été collé"), ("\x16", "", "clic droit"), ("bonjour", "", "ne ressemble pas"), (CLE, "Google refuse cette clé.", "refuse")])
def test_une_mauvaise_cle_ne_change_rien(env, monkeypatch, capsys, texte, raison, mot):
    avant = env.read_text(encoding="utf-8")
    coller(monkeypatch, texte, raison)
    assert script.ajouter() == 1 and env.read_text(encoding="utf-8") == avant
    ecran = capsys.readouterr().out
    assert mot in ecran and "Rien n'est changé" in ecran and CLE not in ecran


@pytest.mark.parametrize("reponse, gardee", [("n", "ancienne-cle-0123456789"), ("o", CLE)])
def test_remplacer_demande_un_accord(env, monkeypatch, reponse, gardee):
    env.write_text("GEMINI_API_KEY=ancienne-cle-0123456789\n", encoding="utf-8")
    coller(monkeypatch, CLE, reponse=reponse)
    assert script.ajouter() == 0 and f"GEMINI_API_KEY={gardee}\n" in env.read_text(encoding="utf-8")


def test_essayer_une_cle(monkeypatch):
    def leve(e):
        def fonction(_):
            raise e
        return fonction
    monkeypatch.setattr(f, "lister_modeles", lambda _: [f.charger_config()["llm"]["modele"]])
    assert f.essayer_cle(CLE) == ""
    monkeypatch.setattr(f, "lister_modeles", lambda _: ["autre"])
    assert "ne donne pas accès" in f.essayer_cle(CLE)
    for erreur, mot in ((Erreur(400, "API key not valid"), "refuse"), (Erreur(403), "refuse"), (ConnectionError(), "Internet"), (Erreur(503), "503")):
        monkeypatch.setattr(f, "lister_modeles", leve(erreur))
        assert mot in f.essayer_cle(CLE)


MODELE = f.charger_config()["llm"]["modele"]


@pytest.fixture
def google(monkeypatch):
    """Le vrai client, avec un faux Google : on choisit son code, son refus et son heure."""
    import httpx
    from openai import OpenAI
    g = {"code": 200, "quota": "", "date": None, "demandes": 0}

    def serveur(_):
        g["demandes"] += 1
        corps = {"id": "1", "object": "chat.completion", "created": 1, "model": "m", "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": "{}"}}]}
        if g["code"] != 200:
            corps = [{"error": {"code": g["code"], "message": "quota", "details": [{"violations": [{"quotaId": g["quota"], "quotaValue": "250"}]}]}}]
        return httpx.Response(g["code"], json=corps, headers={"date": g["date"]} if g["date"] else {})
    api = OpenAI(base_url="https://exemple.test/v1/", api_key="x", max_retries=0, http_client=httpx.Client(transport=httpx.MockTransport(serveur)))
    monkeypatch.setenv("GEMINI_API_KEY", CLE)
    monkeypatch.setattr(f, "_client_openai", lambda *_: api)
    return g


def test_c_est_google_qui_decide(google, capsys):
    """La clé a servi ailleurs : rien n'est parti d'ici, et pourtant la limite est atteinte."""
    google.update(code=429, quota="GenerateRequestsPerDayPerProjectPerModel-FreeTier")
    assert script.etat() == 0
    ecran = capsys.readouterr().out
    assert "LIMITE DU JOUR ATTEINTE, à l'instant" in ecran and "250, pour le projet Google de cette clé, donnée par Google" in ecran and "1 aujourd'hui" in ecran
    google.update(code=200)                              # la facturation est activée, par exemple
    script.etat()
    assert "disponible, à l'instant" in capsys.readouterr().out and f.compteur_du_projet().retour(MODELE) is None


def test_etat_sans_rien_envoyer(google, capsys):
    script.etat(False)
    assert google["demandes"] == 0 and "disponible, à sa dernière réponse" in capsys.readouterr().out


@pytest.mark.parametrize("code, quota, mot", [(429, "GenerateRequestsPerMinutePerProjectPerModel-FreeTier", "limite de la minute"), (503, "", "503"), (403, "", "clé refusée")])
def test_les_autres_reponses_ne_ferment_pas_la_journee(google, capsys, code, quota, mot):
    google.update(code=code, quota=quota)
    script.etat()
    assert mot in capsys.readouterr().out and f.compteur_du_projet().retour(MODELE) is None


def test_une_horloge_fausse_d_une_heure_est_corrigee(tmp_path, horloge):
    """Vu le 27 décembre : l'ordinateur avait une heure de retard, et annonçait un retour à 9 h au lieu de 8 h."""
    c, juste = compteur(tmp_path, horloge), cp.prochaine_remise(horloge.t)
    horloge.t -= 3600
    c.reserver("m")
    c.regler_heure("m", "Sun, 27 Dec 2026 15:00:00 GMT")
    c.noter_epuise("m")
    assert c.retour("m") == juste - 3600                 # le bon instant, lu sur une horloge en retard d'une heure
    assert c.etat("m")["demandes"] == 1
    c.regler_heure("m", "n'importe quoi")
    c.regler_heure("m", None)
    assert c.retour("m") == juste - 3600


def test_une_reponse_normale_regle_l_heure(google):
    import email.utils
    import time
    google["date"] = email.utils.formatdate(time.time() + 7200, usegmt=True)
    f.fournisseur_reel().completer("s", "u")
    assert abs(json.loads(cp.FICHIER.read_text())[f"{f.compteur_du_projet()._cle}/{MODELE}"]["decalage"] - 7200) < 5


def test_la_page_previent_avant_de_lancer(monkeypatch):
    from src.interface import accueil
    monkeypatch.setenv("GEMINI_API_KEY", CLE)
    assert accueil._limite_du_jour() == ""
    f.compteur_du_projet().noter_epuise(f.charger_config()["llm"]["modele"])
    assert "revient le" in accueil._limite_du_jour()

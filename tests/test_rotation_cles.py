"""Plusieurs clés Gemini : passer à la suivante, attendre seulement si toutes sont pleines, et retenir l'heure de retour."""
import json
import sys

import pytest
from test_limites import JOUR, Horloge
from test_llm import Erreur

from src.config import RACINE
from src.llm import compteur as cp
from src.llm import fournisseur as f

sys.path.insert(0, str(RACINE / "scripts"))
import cle as script  # noqa: E402

UNE, DEUX, TROIS = "AIzaFausseCleUne0000000000", "AIzaFausseCleDeux000000000", "AIzaFausseCleTrois00000000"
MINUTE = "quotaId: GenerateRequestsPerMinutePerProjectPerModel-FreeTier, retryDelay: 27s"
MODELE = f.charger_config()["llm"]["modele"]


class Google:
    """Faux Google : une réponse par clé, et une horloge que les attentes font avancer."""

    def __init__(self, dossier, **reponses):
        self.fichier = dossier / "limites.json"
        self.reponses = {{"une": UNE, "deux": DEUX, "trois": TROIS}[k]: v for k, v in reponses.items()}
        self.horloge, self.appels, self.pauses, self.messages = Horloge(), [], [], []

    def attendre(self, s):
        self.pauses.append(round(s, 3))
        self.horloge.t += s

    def fournisseur(self, modeles=("m",), par_minute=15):
        """Un nouveau à chaque fois : un autre programme, qui lit le même fichier."""
        def acces(cle, numero):
            def envoyer(modele, messages, temperature):
                self.appels.append((cle, modele) if len(modeles) > 1 else cle)
                r = self.reponses[cle]
                r = r(modele) if callable(r) else r
                if isinstance(r, Exception):
                    raise r
                return r
            return f.Acces(envoyer, cp.Compteur(cle, par_minute, self.fichier, self.horloge), numero)
        premier, *suivants = [acces(c, n) for n, c in enumerate(self.reponses, 1)]
        return f.Fournisseur(list(modeles), premier.envoyer, self.attendre, compteur=premier.compteur, suivants=suivants)

    def demander(self, **options):
        return self.fournisseur(**options).completer("s", "u", signaler=self.messages.append).texte


# --- changer de clé

@pytest.mark.parametrize("probleme", [Erreur(429, JOUR), Erreur(429, MINUTE), Erreur(429), Erreur(400, "API key not valid"), Erreur(403), UnicodeEncodeError("ascii", "é", 0, 1, "x")])
def test_la_cle_suivante_prend_la_suite_dans_la_meme_demande(tmp_path, probleme):
    g = Google(tmp_path, une=probleme, deux="{}")
    assert g.demander() == "{}" and g.appels == [UNE, DEUX] and g.pauses == []
    assert "clé 1" in g.messages[0] and UNE not in g.messages[0]


def test_roule_entre_les_cles_et_attend_seulement_si_toutes_sont_pleines(tmp_path):
    g = Google(tmp_path, une="{}", deux=Erreur(429, JOUR), trois="{}")
    for _ in range(4):
        g.demander(par_minute=2)
        g.horloge.t += 10
    assert g.appels == [UNE, UNE, DEUX, TROIS, TROIS] and g.pauses == []       # la clé 2 n'a plus rien : essayée une fois
    g.demander(par_minute=2)                                                   # 1 et 3 pleines : la 1 se libère la première
    assert g.pauses == [21] and g.appels[-1] == UNE
    g.horloge.t += 60
    g.demander(par_minute=2)
    assert g.appels[-1] == UNE and g.appels.count(DEUX) == 1 and len(g.pauses) == 1


def test_quinze_demandes_par_minute_puis_la_cle_suivante(tmp_path):
    g = Google(tmp_path, une="{}", deux="{}")
    for _ in range(31):
        g.demander()
    assert g.appels == [UNE] * 15 + [DEUX] * 15 + [UNE] and g.pauses == [61]


def test_une_cle_epuisee_est_laissee_tranquille_jusqu_a_sa_remise(tmp_path):
    g = Google(tmp_path, une=Erreur(429, JOUR), deux="{}")
    g.demander()
    remise = Horloge("2026-12-28 08:00").t
    g.horloge.t = remise - 1
    g.demander()
    assert g.appels == [UNE, DEUX, DEUX]
    g.horloge.t, g.reponses[UNE] = remise, "{}"
    g.demander()
    assert g.appels[-1] == UNE
    texte = g.fichier.read_text(encoding="utf-8")
    assert UNE not in texte and DEUX not in texte


def test_une_cle_refusee_est_reessayee_apres_une_heure(tmp_path):
    g = Google(tmp_path, une=Erreur(403), deux="{}")
    g.demander()
    g.horloge.t += 3590
    g.demander()
    assert g.appels == [UNE, DEUX, DEUX]
    g.horloge.t += 20
    g.reponses[UNE] = "{}"
    g.demander()
    assert g.appels[-1] == UNE


# --- plus aucune clé

def test_toutes_les_cles_epuisees_une_erreur_puis_plus_aucune_demande(tmp_path):
    g = Google(tmp_path, une=Erreur(429, JOUR), deux=Erreur(403), trois=Erreur(429, JOUR))
    for _ in range(2):
        with pytest.raises(f.QuotaDuJourEpuise, match="remise à zéro le") as e:
            g.demander()
    assert g.appels == [UNE, DEUX, TROIS] and g.pauses == [] and "retour le" in e.value.raison


def test_toutes_les_cles_refusees(tmp_path):
    g = Google(tmp_path, une=Erreur(403), deux=Erreur(400, "API key not valid"))
    for _ in range(2):
        with pytest.raises(f.CleRefusee, match="toutes les clés"):
            g.demander()
    assert g.appels == [UNE, DEUX]


def test_toutes_a_la_limite_par_minute_une_seule_attente(tmp_path):
    g = Google(tmp_path, une=Erreur(429, MINUTE), deux=Erreur(429, MINUTE.replace("27", "12")))
    fournisseur = g.fournisseur()
    vraie = fournisseur._attendre

    def attendre(s):
        vraie(s)
        g.reponses[DEUX] = "{}"
    fournisseur._attendre = attendre
    fournisseur.completer("s", "u")
    assert g.appels == [UNE, DEUX, DEUX] and g.pauses == [13]                  # la clé 2 revient la première


# --- ce qui n'est pas la faute d'une clé

def test_surcharge_et_reseau_ne_changent_pas_de_cle(tmp_path):
    for probleme in (Erreur(503), ConnectionError("coupé")):
        g = Google(tmp_path, une=probleme, deux="{}")
        with pytest.raises(f.FournisseurIndisponible):
            g.demander()
        assert DEUX not in g.appels
        g.reponses[UNE] = "{}"
        g.horloge.t += 120
        assert g.demander() == "{}" and g.appels[-1] == UNE


def test_le_modele_de_secours_vient_apres_toutes_les_cles(tmp_path):
    def selon(modele):
        return Erreur(429, JOUR) if modele == "m" else "{}"
    g = Google(tmp_path, une=selon, deux=selon)
    g.demander(modeles=("m", "secours"))
    assert g.appels == [(UNE, "m"), (DEUX, "m"), (UNE, "secours")]


def test_changer_de_cle_ne_coute_rien_au_budget(tmp_path):
    from src.llm.client import Budget
    g, budget = Google(tmp_path, une=Erreur(429, JOUR), deux=Erreur(403), trois="{}"), Budget(1)
    g.fournisseur().completer("s", "u", avant_requete=budget.consommer, requete_perdue=budget.rendre)
    assert budget.utilises == 1


def test_un_fichier_abime_n_arrete_rien(tmp_path):
    g = Google(tmp_path, une="{}", deux="{}")
    empreinte = cp.Compteur(UNE, 15, g.fichier, g.horloge)._cle
    for contenu in ("{", json.dumps({f"{empreinte}/m": {"remise": g.horloge.t + 9, "pause": "x", "motif": 3}})):
        g.fichier.write_text(contenu, encoding="utf-8")
        assert g.demander() == "{}" and g.appels[-1] == UNE


# --- le fichier .env

@pytest.fixture
def env(tmp_path, monkeypatch):
    chemin = tmp_path / ".env"
    chemin.write_text(f"# note\nGEMINI_API_KEY={UNE}\nEARTHENGINE_PROJET=projet-a\n", encoding="utf-8")
    monkeypatch.setattr(f, "FICHIER_ENV", chemin)
    monkeypatch.setattr(script, "ENV", chemin)
    return chemin


def test_les_cles_numerotees_dans_l_ordre(env, monkeypatch):
    env.write_text(f"GEMINI_API_KEY_10={TROIS}\nGEMINI_API_KEY_2={DEUX}\nGEMINI_API_KEY_3= \nGEMINI_API_KEY_4={UNE}\nGEMINI_API_KEY_X=non\nGEMINI_API_KEY={UNE}\n", encoding="utf-8")
    assert f.lire_cles() == [UNE, DEUX, TROIS]
    assert list(f.cles_par_nom()) == ["GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_10"]
    env.write_text(f"GEMINI_API_KEY_1={UNE}\nGEMINI_API_KEY_2={DEUX}\n", encoding="utf-8")    # tout numéroté, c'est permis aussi
    assert f.lire_cles() == [UNE, DEUX]
    monkeypatch.setenv("GEMINI_API_KEY_2", TROIS)                              # une variable de Windows passe avant .env
    assert f.lire_cles() == [UNE, TROIS]


def test_le_vrai_fournisseur_a_toutes_les_cles(env, monkeypatch):
    env.write_text(f"GEMINI_API_KEY={UNE}\nGEMINI_API_KEY_2={DEUX}\n", encoding="utf-8")
    recues = []
    monkeypatch.setattr(f, "_client_openai", recues.append)
    assert len(f.fournisseur_reel()._acces) == 2 and recues == [UNE, DEUX]


def test_retour_du_jour_seulement_si_aucune_cle_n_est_utilisable(env):
    env.write_text(f"GEMINI_API_KEY={UNE}\nGEMINI_API_KEY_2={DEUX}\n", encoding="utf-8")
    f.compteur_du_projet(UNE).noter_epuise(MODELE)
    assert f.retour_des_cles(MODELE) is None
    f.compteur_du_projet(DEUX).noter_epuise(MODELE)
    assert f.retour_des_cles(MODELE) == f.compteur_du_projet(UNE).retour(MODELE)


# --- la commande

def coller(monkeypatch, texte, raison=""):
    monkeypatch.setattr(script.getpass, "getpass", lambda _: texte)
    monkeypatch.setattr(script, "essayer_cle", lambda _: raison)


def test_ajouter_une_deuxieme_puis_une_troisieme_cle(env, monkeypatch, capsys):
    for texte in (DEUX, f"GEMINI_API_KEY_7={TROIS}"):                          # toute la ligne copiée : seule la clé compte
        coller(monkeypatch, texte)
        assert script.ajouter() == 0
    assert env.read_text(encoding="utf-8") == f"# note\nGEMINI_API_KEY={UNE}\nEARTHENGINE_PROJET=projet-a\nGEMINI_API_KEY_2={DEUX}\nGEMINI_API_KEY_3={TROIS}\n"
    ecran = capsys.readouterr().out
    assert "GEMINI_API_KEY_3" in ecran and "3 clés" in ecran and DEUX not in ecran and TROIS not in ecran


def test_une_cle_deja_la_n_est_pas_ajoutee_deux_fois(env, monkeypatch, capsys):
    avant = env.read_text(encoding="utf-8")
    coller(monkeypatch, UNE)
    assert script.ajouter() == 0 and env.read_text(encoding="utf-8") == avant and "déjà" in capsys.readouterr().out


def test_etat_montre_chaque_cle(env, monkeypatch, capsys):
    env.write_text(f"GEMINI_API_KEY={UNE}\nGEMINI_API_KEY_2={DEUX}\n", encoding="utf-8")
    f.compteur_du_projet(UNE).noter_epuise(MODELE)
    f.compteur_du_projet(DEUX).arreter(MODELE, "refusee", 3600)
    assert script.etat(demander=False) == 0
    ecran = capsys.readouterr().out
    assert "GEMINI_API_KEY " in ecran and "GEMINI_API_KEY_2" in ecran and "LIMITE DU JOUR ATTEINTE" in ecran and "clé refusée" in ecran
    assert UNE not in ecran and DEUX not in ecran

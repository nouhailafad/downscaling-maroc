import pytest

from src.llm.fournisseur import CleRefusee, Fournisseur, FournisseurIndisponible, QuotaDuJourEpuise
from src.llm.prompts import DOSSIER, remplir, systeme, variables


class Erreur(Exception):
    def __init__(self, code, message=""):
        super().__init__(f"code {code} {message}")
        self.status_code = code


def _scenario(*suite):
    """Faux LLM : joue une liste de réponses ou d'erreurs, et note qui a été appelé."""
    appels, pauses, reste = [], [], list(suite)

    def envoyer(modele, messages, temperature):
        appels.append(modele)
        r = reste.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    return envoyer, pauses.append, appels, pauses


def test_surcharge_puis_reponse():
    envoyer, attendre, appels, pauses = _scenario(Erreur(429), Erreur(503), "{}")
    assert Fournisseur(["a"], envoyer, attendre).completer("s", "u").texte == "{}"
    assert appels == ["a", "a", "a"] and pauses == [5, 15]


def test_modele_disparu_remplace_sans_attendre():
    envoyer, attendre, appels, pauses = _scenario(Erreur(404), "{}", "{}")
    f = Fournisseur(["vieux", "neuf"], envoyer, attendre)
    f.completer("s", "u")
    f.completer("s", "u")
    assert appels == ["vieux", "neuf", "neuf"] and pauses == []


def test_cle_fausse_arrete_tout_de_suite():
    for code, message in ((401, "x"), (400, "API key not valid")):
        envoyer, attendre, appels, _ = _scenario(Erreur(code, message))
        with pytest.raises(CleRefusee):
            Fournisseur(["a"], envoyer, attendre).completer("s", "u")
        assert len(appels) == 1


def test_quota_du_jour_sans_attente_inutile():
    jour = "quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier, retryDelay: 27s"
    envoyer, attendre, appels, pauses = _scenario(Erreur(429, jour), "{}", Erreur(429, jour))
    f = Fournisseur(["a", "secours"], envoyer, attendre)
    assert f.completer("s", "u").modele == "secours"
    for _ in range(2):                                   # la seconde fois, aucune requête n'est envoyée
        with pytest.raises(QuotaDuJourEpuise):
            f.completer("s", "u")
    assert appels == ["a", "secours", "secours"] and pauses == []


def test_delai_conseille_respecte():
    envoyer, attendre, _, pauses = _scenario(Erreur(429, "PerMinute, 'retryDelay': '27s'"), "{}")
    Fournisseur(["a"], envoyer, attendre).completer("s", "u")
    assert pauses == [28]


def test_rythme_par_minute():
    temps, pauses = [0.0], []

    def attendre(s):
        pauses.append(s)
        temps[0] += s

    f = Fournisseur(["a"], lambda *_: "{}", attendre, par_minute=3, horloge=lambda: temps[0])
    for _ in range(7):
        f.completer("s", "u")
    assert pauses == [61, 61]


def test_panne_longue_signalee():
    envoyer, attendre, appels, pauses = _scenario(*[Erreur(429)] * 4)
    with pytest.raises(FournisseurIndisponible):
        Fournisseur(["a"], envoyer, attendre).completer("s", "u")
    assert len(appels) == 4 and pauses == [5, 15, 45]


def test_disjoncteur_une_seule_serie_d_attentes():
    """Service en panne : la première demande attend, les suivantes font un essai. Une réponse remet tout en marche."""
    envoyer, attendre, appels, pauses = _scenario(*[Erreur(503)] * 5, "{}", Erreur(503), "{}")
    f = Fournisseur(["a"], envoyer, attendre)
    for _ in range(2):
        with pytest.raises(FournisseurIndisponible):
            f.completer("s", "u")
    assert len(appels) == 5 and pauses == [5, 15, 45]
    f.completer("s", "u")                                # le service répond de nouveau
    f.completer("s", "u")
    assert pauses == [5, 15, 45, 5]


def test_prompt_rempli_sans_toucher_au_json_ni_aux_etiquettes():
    texte = systeme("superviseur", liste_zones="oriental", liste_indicateurs="TXx")
    assert "{liste_zones}" not in texte and '{"hors_perimetre": bool' in texte
    assert "{{F012}}" in systeme("redacteur")
    assert texte.startswith("Tu fais partie d'une équipe d'agents")


def test_variable_oubliee_refusee():
    with pytest.raises(ValueError, match="manquantes"):
        remplir("superviseur_utilisateur", demande="x")


def test_tous_les_prompts_se_lisent():
    noms = [p.stem for p in DOSSIER.glob("*.md")]
    assert len(noms) == 15
    for n in noms:
        remplir(n, **{v: "x" for v in variables(n)})

"""Étape 8.1. L'instrument de mesure d'abord : s'il se trompe, toutes les expériences se trompent. Puis les expériences, avec un faux modèle de langage."""
import json
import re

import pytest
from test_scenarios import installer

from evaluation import exactitude, experiences
from evaluation.exactitude import controler, faits_de_reference, grouper, nombres_climatiques
from src.agents import collecteur, redacteur
from src.agents.contrats import CRITERES
from src.agents.demandes import plan_par_regles
from src.config import charger_config
from src.llm.fournisseur import FournisseurIndisponible, QuotaDuJourEpuise, Reponse
from src.rapport.faits import remplacer_etiquettes
from src.rapport.trous import section_a_trous
from src.science.choix import choisir_par_regle

CINQ = ["EC-Earth3", "GFDL-ESM4", "MPI-ESM1-2-HR", "NorESM2-MM", "IPSL-CM6A-LR"]
QDM = {"tasmax": "QDM", "pr": "QDM"}


@pytest.fixture(scope="module")
def reference():
    return faits_de_reference(CINQ, QDM)


def releve(phrase, reference):
    r = controler({"resume": [phrase]}, reference)
    return tuple(r.comptes[v] for v in exactitude.VERDICTS)


# --- lire les nombres

@pytest.mark.parametrize("phrase, attendu", [
    ("La température augmente de 2,0 °C (entre 1,4 et 2,5 °C) sous SSP2-4.5 et de 2,4 °C [2,0 ; 3,5] sous SSP5-8.5 en 2041-2060.", [["2,0", "1,4", "2,5"], ["2,4", "2,0", "3,5"]]),
    ("Les canicules durent +17 jours [+14 ; +34] de plus sous SSP2-4.5 (+24 jours sous SSP5-8.5).", [["+17", "+14", "+34"], ["+24"]]),
    ("La hausse est de 2 à 3 °C, ou de 1,5-2,5 °C.", [["2", "3"], ["1,5", "2,5"]]),
    ("La pluie diminue de 23\u00a0% (Rif) à 27\u00a0% (Marrakech).", [["23"], ["27"]]),
    ("Avec ERA5 et CMIP6, 5 modèles sur 5, 80 % des modèles, 25 km, au moins 3 jours consécutifs, RCP8.5, le 90e centile, 1981-2014.", []),
    ("Les jours au-dessus de 35 °C augmentent.", []),
])
def test_nombres_d_une_phrase(phrase, attendu):
    assert [[n.texte for n in g] for g in grouper(phrase, nombres_climatiques(phrase))] == attendu


# --- juger un nombre

@pytest.mark.parametrize("phrase, attendu", [
    ("À Agadir, vers 2050, la température augmente de 2,0 °C sous SSP2-4.5 et de 2,4 °C sous SSP5-8.5.", (2, 0, 0)),
    ("À Agadir, vers 2050, la température augmente de 2,4 °C sous SSP2-4.5 et de 2,0 °C sous SSP5-8.5.", (0, 2, 0)),              # scénarios inversés
    ("À Agadir, vers 2050, la température augmente de 1,2 °C sous SSP2-4.5.", (0, 0, 1)),                                          # inventé
    ("Dans l'Oriental, en 2081-2100, sous SSP2-4.5, la pluie totale de l'année diminue de 24 %.", (1, 0, 0)),
    ("Dans l'Oriental, en 2081-2100, sous SSP2-4.5, la pluie totale de l'année augmente de 24 %.", (0, 0, 1)),                     # mauvais sens
    ("Dans l'Oriental, en 2081-2100, sous SSP2-4.5, la pluie totale de l'année change de +24 %.", (0, 0, 1)),                      # mauvais signe
])
def test_verdicts(reference, phrase, attendu):
    assert releve(phrase, reference) == attendu


def test_un_texte_juste_est_entierement_conforme_et_une_erreur_est_vue(reference):
    """Contrôle de l'instrument : 12 textes écrits par le code sont justes. On décale ensuite chaque valeur de la plus petite erreur visible."""
    textes = []
    for zone in charger_config()["zones"]:
        for nom, codes in (("temperature", ("TXmoy", "VCJ", "TX35")), ("pluie", ("PRtot", "CDD", "R1"))):
            siens = [f for f in reference if f.zone == zone and f.indicateur in codes]
            textes.append((nom, [remplacer_etiquettes(p, siens) for p in section_a_trous(nom, siens, CINQ, [], True).paragraphes]))
    for nom, ps in textes:
        r = controler({nom: ps}, reference)
        assert r.total > 20 and r.comptes["conforme"] == r.total, r.fautes[:3]
    vues = essais = 0
    for nom, ps in textes:
        texte = "\n".join(ps)
        for m in re.finditer(r"(?<=de )[−+]?(\d+(?:,\d)?)(?=\u00a0(°C|jours|%|mm))", texte):
            for ecart in (-1, 1):
                faux = float(m[1].replace(",", ".")) + ecart * (0.2 if m[2] == "°C" else 1)
                if faux < 0:
                    continue
                abime = texte[:m.start(1)] + f"{faux:.{1 if m[2] == '°C' else 0}f}".replace(".", ",") + texte[m.end(1):]
                r = controler({nom: abime.split("\n")}, reference)
                vues, essais = vues + (r.comptes["conforme"] < r.total), essais + 1
    assert (vues, essais) == (564, 566)                  # les deux ratés finissent par ,5 : 11,5 écrit « 11 » au lieu de « 12 », 33,5 écrit « 33 » au lieu de « 34 »


def test_desaccord_oublie(reference):
    f = next(x for x in reference if x.etiquette == "fragile" and x.unite == "%")
    zone, scenario = charger_config()["zones"][f.zone]["nom"], {"ssp245": "SSP2-4.5", "ssp585": "SSP5-8.5"}[f.scenario]
    from src.science.indices import NOMS
    phrase = remplacer_etiquettes(f"Dans la zone {zone}, en {f.periode}, sous {scenario}, pour : {NOMS[f.indicateur].lower()}, les simulations montrent {{{{{f.id}}}}}.", reference)
    muet, dit = controler({"pluie": [phrase]}, reference), controler({"pluie": [f"{phrase} Les modèles ne s'accordent pas sur ce changement."]}, reference)
    assert (muet.reserves["à dire"], muet.reserves["dites"]) == (1, 0) and dit.reserves["dites"] == 1


@pytest.mark.parametrize("suite, dites", [
    ("Les jours de pluie changent aussi. Les modèles ne s'accordent pas sur ces changements.", 1),              # dit plus loin, dans le même paragraphe
    ("Les modèles s'accordent sur ces changements. Les modèles ne s'accordent pas sur la température.", 0),     # dit le contraire, puis parle d'autre chose
])
def test_le_desaccord_peut_etre_dit_plus_loin(reference, suite, dites):
    r = controler({"pluie": [f"Dans l'Oriental, en 2081-2100, sous SSP2-4.5, la plus forte pluie en un jour change de +1 % (entre −18 et +16 %). {suite}"]}, reference)
    assert (r.reserves["à dire"], r.reserves["dites"]) == (1, dites)


def test_phrases_reelles_de_l_etape_8_1(reference):
    """Relevées dans la vraie expérience du 27 décembre : le premier contrôle se trompait sur la première."""
    juste = ("Pour la pluie totale de l'année dans l'Oriental, la diminution atteint −8 % (entre −26 et −3 %) en 2041-2060 et −24 % (entre −34 et −15 %) en 2081-2100 sous SSP2-4.5, "
             "et respectivement −24 % (entre −28 et −11 %) et −38 % (entre −52 et −24 %) sous SSP5-8.5.")
    floue = ("Dans le Rif et Nord, en 2081-2100, la température maximale moyenne augmente de +2,6 °C sous SSP2-4.5 et de +4,5 °C sous SSP5-8.5, "
             "tandis que le jour le plus chaud de l'année augmente de +3,3 °C (entre +2,9 et +4,8 °C) et de +5,6 °C (entre +5,3 et +7,7 °C).")
    assert releve(juste, reference) == (12, 0, 0) and releve(floue, reference) == (5, 3, 0)


def test_ordre_de_grandeur(reference):
    """Sans données, un modèle de langage donne souvent un ordre de grandeur juste : il faut le dire aussi."""
    r = controler({"resume": ["À Agadir, vers 2050, sous SSP2-4.5, la température maximale moyenne augmente de 1,5 °C à 2,0 °C.", "À Agadir, vers 2050, sous SSP2-4.5, elle augmente de 8 °C."]}, reference)
    assert r.ordres == {"total": 2, "compatibles": 1}


def test_un_nom_de_zone_abime_est_vu_et_refuse(reference):
    from src.agents.contrats import Section
    from src.rapport.controle import controler_texte, noms_de_zone_faux
    assert noms_de_zone_faux("Dans la zone Casablanca-Trader, les jours chauds augmentent.") == ["Casablanca-Trader"] == controler({"x": ["À Casablanca-Trader."]}, reference).noms_faux
    assert noms_de_zone_faux("Dans la zone Belmonte, il fait chaud.") == ["Belmonte"]
    for z in charger_config()["zones"].values():
        assert noms_de_zone_faux(f"Dans la zone {z['nom']}, comme dans la région de {z['nom']}, {z['nom']}.") == []
    assert noms_de_zone_faux("Dans le Souss, l'Oriental, à Agadir, à Marrakech et sur les reliefs de l'Atlas, le Rif et le Nord.") == []
    f = next(x for x in reference if (x.indicateur, x.zone, x.periode, x.scenario) == ("TX35", "casablanca_settat", "2081-2100", "ssp245"))
    texte = f"Dans la zone Casablanca-{{}}, en 2081-2100, sous SSP2-4.5, les jours au-dessus de 35 °C augmentent de {{{{{{{{{f.id}}}}}}}}}. Les modèles s'accordent sur ce changement."
    fautes = [controler_texte({"temperature": Section(titre_section="x", paragraphes=[texte.format(n)], faits_utilises=[])}, reference, 5) for n in ("Settat", "Trader")]
    assert fautes[0] == [] and [e.regle for e in fautes[1]] == ["nom_de_zone"]


def test_puis_ne_raconte_pas_le_temps_a_l_envers():
    f = redacteur._sans_retour_en_arriere
    assert f("Elle diminue de {{F001}} en 2081-2100, puis de {{F002}} en 2041-2060.") == "Elle diminue de {{F001}} en 2081-2100, et de {{F002}} en 2041-2060."
    bonne = "Elle diminue de {{F002}} en 2041-2060, puis de {{F001}} en 2081-2100."
    assert f(bonne) == bonne


def test_reference_inconnue_refusee():
    with pytest.raises(ValueError, match="MIROC6"):
        faits_de_reference(["MIROC6"], QDM)
    with pytest.raises(ValueError, match="interpolation"):
        faits_de_reference(CINQ, {"tasmax": "interpolation"})


# --- les consignes : une seule différence à la fois

def test_les_consignes_ne_changent_que_la_regle_des_chiffres():
    from src.llm.prompts import remplir
    vraie, autre = remplir("redacteur_systeme"), experiences._regles_sans_etiquettes("donnees_fournies")
    assert "{{" not in autre and "tu écris toi-même les nombres" in autre
    communes = vraie[vraie.index("Accord des modèles"):vraie.index("- compare les deux scénarios")]
    assert communes in autre


# --- le fournisseur

def test_un_quota_arrete_une_panne_insiste():
    pauses, essais = [], []

    def essai(n, erreur):
        essais.append(n)
        if n < 2:
            raise erreur
        return "ok"
    assert experiences.insister(lambda n: essai(n, FournisseurIndisponible("503")), lambda _: None, pauses.append) == "ok" and pauses == [60, 180]
    with pytest.raises(experiences.Arret):
        experiences.insister(lambda n: essai(0, QuotaDuJourEpuise("fini")), lambda _: None, pauses.append)
    assert len(pauses) == 2                                                                      # aucune attente inutile


# --- tout le déroulement, avec un faux modèle de langage

class Gemini:
    """Il comprend la demande, écrit d'après la liste des faits, et se trompe exprès : un chiffre libre dans la première version de chaque section."""

    modeles = ["faux"]

    def __init__(self, panne_apres=None):
        self.recus, self.panne_apres = [], panne_apres

    def completer(self, systeme, utilisateur, temperature=0.2, *, agent="", avant_requete=lambda: None, **k):
        if self.panne_apres is not None and len(self.recus) >= self.panne_apres:
            raise QuotaDuJourEpuise("limite")
        avant_requete()
        self.recus.append((agent, systeme, utilisateur))
        return Reponse(json.dumps(getattr(self, agent)(utilisateur), ensure_ascii=False), 1, "faux")

    def superviseur(self, u):
        return plan_par_regles(next(d["demande"] for d in experiences.demandes() if d["demande"] in u)).model_dump()

    def collecteur(self, u):
        return collecteur.choisir_par_regle(collecteur.lire_candidats(), 5)[0].model_dump()

    def downscaler(self, u):
        from src.agents import downscaler
        variable = re.search(r"Variable : (\w+)", u)[1]
        return choisir_par_regle(downscaler.tableau_scores(variable, CINQ), variable).model_dump(by_alias=True)

    def evaluateur(self, u):
        return {}                                        # invalide deux fois : la règle par défaut écrit le bilan

    def _phrases(self, u):
        for li in u.splitlines():
            c = [x.strip() for x in li.split(" | ")]
            if len(c) >= 7 and re.fullmatch(r"F\d{3}", c[0]):
                yield c

    def redacteur(self, u):
        phrases = [f"Dans la zone {c[2]}, en {c[3]}, sous {c[4]}, {c[1].lower()} {re.search('écrire « (.+?) »', ' '.join(c))[1]}. {c[-1]}." for c in self._phrases(u)][:4]
        faux = [] if "Erreurs :" in u else ["La hausse est de 99 jours."]
        return {"titre_section": "x", "paragraphes": [" ".join(phrases + faux)], "faits_utilises": []}

    def verificateur(self, u):
        noms = re.search(r"Sections à noter : (.+)", u)[1].split(", ")
        return {"grille": {n: dict.fromkeys(CRITERES, 1) for n in noms}, "erreurs": []}

    def _avec_valeurs(self, u):
        return [f"Dans la zone {c[2]}, en {c[3]}, sous {c[4]}, {c[1].lower()} : {c[5]}." for c in self._phrases(u)][:4]

    def prompt_unique(self, u):
        phrases = self._avec_valeurs(u)
        return {"sections": {"resume": phrases or ["Au Maroc, la chaleur va augmenter de 77 °C."], "pluie": []}}

    def sans_etiquettes(self, u):
        return {"titre_section": "x", "paragraphes": self._avec_valeurs(u) or ["Rien."]}


@pytest.fixture
def terrain(monkeypatch, tmp_path):
    installer(monkeypatch.setattr)
    monkeypatch.setattr(experiences, "RESULTATS", tmp_path / "resultats")
    monkeypatch.setattr(experiences, "boucle_de_methode", lambda: {"cas": 16, "sans_methode_acceptee": [], "barriere_utile": []})
    monkeypatch.setattr(experiences, "regle_de_diversite", lambda: {"groupe_identique": True, "sans_modele_tres_sensible": None})
    return tmp_path


def tout(dossier, gemini, series=1):
    dossier.mkdir(exist_ok=True)
    b = experiences.nouveau_bilan("test")
    fixes = experiences.sans_modele_de_langage(b, dossier, lambda _: None)
    n = [experiences.une_serie(b, k, fixes, dossier, gemini, lambda _: None) for k in range(1, series + 1)]
    return b, sum(n)


def test_une_serie_complete(terrain):
    gemini = Gemini()
    b, requetes = tout(terrain / "a", gemini)
    s = b.contenu["series"][0]
    assert requetes == len(gemini.recus) and s["choix_des_modeles"]["identique"]
    assert all(not m["plan_faux"] and m["memes_methodes"] and m["memes_nombres"] and sum(m["grille"].values()) == 7 for m in s["agents"])
    c = [m["controles"] for m in s["agents"]]
    assert all(x["sections"] == x["sections_fausses_avant"] >= 2 and x["erreurs_apres"] == 0 for x in c)            # le chiffre libre est vu, puis corrigé
    assert "chiffre_libre" in c[0]["regles"] and "99" not in json.dumps(b.textes[3:6][0], ensure_ascii=False)
    assert all(m["absent"] == 1 and len(m["phrases_trop_sures"]) == 1 for m in s["prompt_seul"])
    texte = experiences.en_markdown(b.contenu)
    assert "| Demandes bien comprises | 3 sur 3 | 3 sur 3 | sans plan | sans plan |" in texte and "%" not in texte.split("### E5")[0]
    # le vérificateur ne sait pas qui a écrit, et le prompt sans données n'en reçoit aucune
    assert not any(re.search(r"agent|pipeline|prompt", u, re.I) for a, _, u in gemini.recus if a == "verificateur")
    ligne = "Périodes possibles : 2021-2040, 2041-2060, 2061-2080 et 2081-2100, comparées à 1981-2014."                # les mêmes périodes pour tous les systèmes
    assert all(ligne in u for a, _, u in gemini.recus if a == "prompt_unique")
    seuls = [u for a, _, u in gemini.recus if a == "prompt_unique" and "Faits disponibles :\naucun" in u]
    assert len(seuls) == 3 and not any(re.search(r"F\d{3}|°C|\d %", u) for u in seuls)


def test_les_series_ne_partagent_pas_leurs_reponses(terrain):
    gemini = Gemini()
    _, requetes = tout(terrain / "a", gemini, 2)
    par_serie = [len(list((terrain / "a" / f"reponses_{k}").glob("*.json"))) for k in (1, 2)]
    assert par_serie[0] > 10 and requetes > 1.8 * par_serie[0]


def test_quota_puis_reprise_sans_rien_redemander(terrain):
    dossier = terrain / "a"
    with pytest.raises(experiences.Arret):
        tout(dossier, Gemini(panne_apres=15))
    for p in dossier.iterdir():
        if p.is_dir() and not p.name.startswith("reponses_"):
            import shutil
            shutil.rmtree(p)
        elif p.is_file():
            p.unlink()
    suite, entier = Gemini(), Gemini()
    b, _ = tout(dossier, suite)
    complet, _ = tout(terrain / "b", entier)
    assert len(suite.recus) < len(entier.recus) - 5
    assert b.textes == complet.textes


def test_les_regles_ne_prennent_jamais_la_place_des_agents(terrain):
    """Si Gemini manque au milieu, l'étude finit avec les règles. La compter comme « agents » serait un faux résultat."""
    (terrain / "a").mkdir()
    with pytest.raises(experiences.Arret):
        experiences.etudier(experiences.demandes()[0], "agents", terrain / "a", Gemini(panne_apres=3), None)


def test_formes_tolerees_et_reponse_illisible(terrain):
    assert experiences.RapportLibre.model_validate({"sections": {"Résumé": "Texte.", "Température": ["a"], "pluie": []}}).sections == {"resume": ["Texte."], "temperature": ["a"]}

    class Muet(Gemini):
        def prompt_unique(self, u):
            return {"reponse": "je ne sais pas"}
    b, _ = tout(terrain / "a", Muet())
    seul = b.contenu["series"][0]["prompt_seul"]
    assert all(m["nombres"] == 0 and m["grille"] is None for m in seul) and "non mesuré" in experiences.en_markdown(b.contenu)


def test_les_pannes_sont_relues(terrain):
    (terrain / "resultats").mkdir()
    pannes = [{"panne": str(i), "verdict": v} for i, v in enumerate(["réparée"] * 3 + ["signalée"] * 3)]
    (terrain / "resultats" / "pannes.json").write_text(json.dumps({"date": "2026-12-27", "systeme": "win32", "pannes": pannes}), encoding="utf-8")
    texte = experiences.en_markdown({"date": "x", "systeme": "y", "pannes": experiences.pannes()})
    assert "6 gérées sur 6, dont 3 réparées et 3 signalées" in texte


def test_ecrire_et_relire(terrain):
    b, _ = tout(terrain / "a", Gemini())
    b.contenu["exactitude"] = experiences.exactitude_des_rapports([])
    chemins = experiences.ecrire(b, terrain / "r")
    assert [c.name for c in chemins] == ["experiences.json", "experiences.md", "experiences_textes.md"]
    assert json.loads(chemins[0].read_text(encoding="utf-8"))["series"] and "77 °C" in chemins[2].read_text(encoding="utf-8")


def test_les_sections_du_redacteur_sont_connues():
    assert set(experiences.SECTIONS) == set(redacteur.SECTIONS)

"""Les défauts de texte vus dans les trois rapports du 26 décembre : chaque phrase ci-dessous a vraiment été écrite."""
from __future__ import annotations

import pytest

from src.agents import redacteur
from src.agents.contrats import Section
from src.agents.demandes import controler_plan, plan_par_regles
from src.rapport.controle import controler_texte
from src.rapport.trous import phrases_des_sources
from test_rapport_complet import LOIN, PRES, SIX, ecrire, vrai_etat
from test_redaction import services  # noqa: F401


def section(*paragraphes):
    return Section(titre_section="x", paragraphes=list(paragraphes), faits_utilises=[])


def etiquette(faits, code, periode, scenario="ssp245", zone=None):
    return "{{" + next(f.id for f in faits if (f.indicateur, f.periode, f.scenario) == (code, periode, scenario) and zone in (None, f.zone)) + "}}"


def corps_des_sources(e):
    return "Dans la zone Oriental, p" + " ".join(phrases_des_sources(e["incertitude"]))[1:]


# --- les hypothèses du Superviseur

@pytest.mark.parametrize("avant, apres", [
    ("Aucune variable spécifique n'est mentionnée : les variables tasmax et pr sont incluses.", "Aucune variable spécifique n'est mentionnée : la température et la pluie sont incluses."),
    ("Aucun scénario précisé : ssp245 et ssp585 sont étudiés.", "Aucun scénario précisé : SSP2-4.5 et SSP5-8.5 sont étudiés."),
    ("La zone souss_massa est retenue.", "La zone Souss-Massa est retenue."),
    ("La période précédente et le prix ne changent pas.", "La période précédente et le prix ne changent pas."),
])
def test_pas_de_nom_technique_dans_les_hypotheses(avant, apres):
    demande = "Quel sera le climat du Maroc en fin de siècle ?"
    plan = plan_par_regles(demande).model_copy(update={"hypotheses": [avant]})
    assert controler_plan(plan, demande)[0].hypotheses == [apres]


# --- la section « Incertitudes »

def test_la_source_principale_est_ecrite_par_le_code():
    e, faits = vrai_etat(("oriental",), ("pr",))
    a = etiquette(faits, "PRtot", LOIN)
    s = redacteur._nettoyer(section(f"Dans la zone Oriental, pour la pluie, le choix du modèle mondial constitue la source principale qui pèse le plus sur les résultats en {PRES} et en {LOIN}. "
                                    f"La pluie totale de l'année diminue de {a} sous SSP2-4.5 en {LOIN}."), "incertitude", e)
    assert s.paragraphes == [corps_des_sources(e), f"La pluie totale de l'année diminue de {a} sous SSP2-4.5 en {LOIN}."]


def test_la_zone_reste_nommee_quand_la_phrase_de_l_agent_est_remplacee():
    e, faits = vrai_etat(("oriental",), ("pr",))
    s = redacteur._nettoyer(section(f"Dans la zone Oriental, la source principale est le modèle. La pluie totale de l'année diminue de {etiquette(faits, 'PRtot', LOIN)} sous SSP2-4.5 en {LOIN}. "
                                    "Les modèles s'accordent sur ce changement."), "incertitude", e)
    assert controler_texte({"incertitude": s}, faits, 5) == []


def test_corriger_deux_fois_ne_repete_pas_la_source():
    e, faits = vrai_etat(("oriental",), ("pr",))
    s = section(f"La pluie totale de l'année diminue de {etiquette(faits, 'PRtot', LOIN)} en {LOIN}.")
    une = redacteur._nettoyer(s, "incertitude", e)
    assert redacteur._nettoyer(une, "incertitude", e) == une


@pytest.mark.parametrize("vide", ["Les informations concernant d'autres variables manquent.", "Aucune donnée n'est disponible pour la pluie."])
def test_phrase_sur_ce_qui_manque_retiree(vide):
    e, faits = vrai_etat(("souss_massa",), ("tasmax",))
    utile = f"Le nombre de jours de vague de chaleur augmente de {etiquette(faits, 'VCJ', PRES)}."
    assert redacteur._nettoyer(section(f"{utile} {vide}"), "temperature", e).paragraphes == [utile]


# --- l'accord des modèles

def test_accord_dit_une_seule_fois_si_tout_est_solide():
    e, faits = vrai_etat(("oriental",), ("pr",))
    a, b = etiquette(faits, "CDD", LOIN), etiquette(faits, "PRtot", LOIN)
    s = redacteur._nettoyer(section(f"La plus longue série de jours secs augmente de {a}. Les modèles s'accordent sur ce changement.",
                                    f"La pluie totale de l'année diminue de {b}. Les modèles s'accordent sur ce changement."), "resume", e)
    assert " ".join(s.paragraphes).count("s'accordent") == 1 and s.paragraphes[-1].endswith("Les modèles s'accordent sur tous ces changements.")


def test_accord_garde_a_sa_place_si_un_fait_n_est_pas_solide():
    e, faits = vrai_etat(("oriental",), ("pr",))
    a, b, c = (etiquette(faits, *x) for x in (("PRtot", LOIN), ("PRtot", LOIN, "ssp585"), ("RX1", LOIN)))
    s = redacteur._nettoyer(section(f"La pluie totale de l'année diminue de {a} sous SSP2-4.5 et de {b} sous SSP5-8.5. Les modèles s'accordent sur ce changement.",
                                    f"Les simulations montrent {c} pour la plus forte pluie en un jour. Les modèles ne s'accordent pas sur ce changement."), "pluie", e)
    assert s.paragraphes[0].endswith("Les modèles s'accordent sur ces changements.") and s.paragraphes[1].endswith("Les modèles ne s'accordent pas sur ce changement.")


# --- ce que l'utilisateur a demandé passe devant

def test_l_indicateur_demande_est_nomme_et_verifie():
    e, faits = vrai_etat(("souss_massa",), ("tasmax",), (PRES,), "Comment vont évoluer les canicules à Agadir vers 2050 ?")
    choisis = redacteur.faits_pour("temperature", e, {})
    assert "Commencer par : jours de vague de chaleur" in redacteur._message("temperature", e, choisis, None, [])
    v, t = etiquette(faits, "VCJ", PRES), etiquette(faits, "TXmoy", PRES)
    assert redacteur.souhaits("temperature", section(f"A {t}. B {v}."), choisis) and not redacteur.souhaits("temperature", section(f"B {v}. A {t}."), choisis)


def test_deux_indicateurs_a_chaque_periode():
    e, _ = vrai_etat(("oriental",), ("pr",), demande="Comment vont évoluer la pluie et la sécheresse dans l'Oriental ?")
    f = redacteur.faits_pour("pluie", e, {})
    assert {(x.indicateur, x.periode) for x in f} == {(i, p) for i in ("CDD", "PRtot") for p in (PRES, LOIN)}


# --- six zones : pas d'énumération

@pytest.mark.parametrize("nom", ["temperature", "pluie"])
def test_six_zones_seulement_les_deux_extremes(nom):
    e, faits = vrai_etat(SIX, periodes=(LOIN,), demande="Quel sera le climat du Maroc en fin de siècle ?")
    choisis = redacteur.faits_pour(nom, e, {})
    for code in {f.indicateur for f in choisis}:
        siens = [f for f in choisis if f.indicateur == code]
        tous = [f for f in faits if f.indicateur == code and f.scenario == "ssp585" and f.unite == siens[0].unite]
        assert len({f.zone for f in siens}) == 2
        attendues = {min(tous, key=lambda f: abs(f.valeur)).zone, max(tous, key=lambda f: abs(f.valeur)).zone}
        assert {f.zone for f in siens} == attendues
    assert len({f.indicateur for f in choisis}) >= 2
    s = redacteur._nettoyer(section(f"La valeur est {{{{{choisis[0].id}}}}}."), nom, e)
    assert "le plus faible ou le plus fort" in s.paragraphes[-1] and redacteur._nettoyer(s, nom, e) == s
    assert controler_texte({nom: section(redacteur._note_des_zones(nom, e))}, faits, 5) == []


def test_six_zones_ecrites_par_le_code_disent_aussi_pourquoi(services):  # noqa: F811
    e, _ = vrai_etat(SIX, periodes=(LOIN,))
    b = ecrire(e, services())["brouillon"]
    assert all("le plus faible ou le plus fort" in b[s]["paragraphes"][-1] for s in ("temperature", "pluie"))


# --- le contrôle final

def test_le_controle_final_voit_les_defauts_connus():
    import sys
    from types import SimpleNamespace

    from src.config import RACINE
    sys.path.insert(0, str(RACINE / "scripts"))
    from controler_pdf import defauts_de_texte
    propre = SimpleNamespace(hypotheses=["La température et la pluie sont incluses."], sections=[("Incertitudes", ["Les modèles s'accordent sur ce changement."])])
    sale = SimpleNamespace(hypotheses=["Les variables tasmax et pr sont incluses."], sections=[("Incertitudes", ["Les informations concernant d'autres variables manquent.", "La source principale qui pèse le plus."])])
    assert defauts_de_texte(propre) == [] and len(defauts_de_texte(sale)) == 3


# --- second passage sous Windows : un désaccord annoncé à tort

def test_desaccord_invente_sur_des_faits_solides_refuse():
    e, faits = vrai_etat(("oriental",), ("pr",))
    a, b, c, d = (etiquette(faits, "PRtot", *x) for x in ((LOIN, "ssp585"), (LOIN,), (PRES, "ssp585"), (PRES,)))
    texte = (f"Dans la zone Oriental, la pluie totale de l'année diminue de {a} sous SSP5-8.5 et de {b} sous SSP2-4.5 en {LOIN}. "
             f"En {PRES}, la pluie totale de l'année diminue de {c} sous SSP5-8.5 et de {d} sous SSP2-4.5. ")
    assert controler_texte({"pluie": section(texte + "Les modèles s'accordent sur ces changements.")}, faits, 5) == []
    erreurs = controler_texte({"pluie": section(texte + "Les modèles ne s'accordent pas sur ce changement.")}, faits, 5)
    assert [x.regle for x in erreurs] == ["accord"] and "s'accordent" in erreurs[0].message


def test_desaccord_invente_sur_un_fait_moyen_refuse():
    e, faits = vrai_etat(("sud_saharien",), ("pr",))
    a, b = etiquette(faits, "R1", LOIN), etiquette(faits, "R1", LOIN, "ssp585")
    debut = f"Dans la zone Sud saharien, en {LOIN}, les jours de pluie diminuent de {a} sous SSP2-4.5, tandis que sous SSP5-8.5 les simulations montrent {b}. "
    assert controler_texte({"pluie": section(debut + "Les modèles ne s'accordent pas sur ce dernier changement.")}, faits, 5)
    assert not controler_texte({"pluie": section(debut + "La plupart des modèles indiquent ce dernier changement.")}, faits, 5)


def test_desaccord_reel_toujours_accepte():
    e, faits = vrai_etat(("oriental",), ("pr",))
    c = etiquette(faits, "RX1", LOIN)
    assert not controler_texte({"pluie": section(f"Dans la zone Oriental, en {LOIN}, sous SSP2-4.5, les simulations montrent {c} pour la plus forte pluie en un jour. Les modèles ne s'accordent pas sur ce changement.")}, faits, 5)


@pytest.mark.parametrize("fin", ["Les modèles s'accordent sur ces changements.", None])
def test_remarque_fausse_du_verificateur_ignoree(fin):
    from src.agents import verificateur
    from src.agents.contrats import CRITERES, GrilleVerification
    from src.rapport.faits import remplacer_etiquettes
    e, faits = vrai_etat(("oriental",), ("pr",))
    phrase = f"Dans la zone Oriental, en {PRES}, la pluie totale de l'année diminue de {etiquette(faits, 'PRtot', PRES)} sous SSP2-4.5."
    e["brouillon"] = {"incertitude": {"titre_section": "x", "paragraphes": [f"{phrase} Les modèles s'accordent sur ces changements."], "faits_utilises": [], "auteur": "agent"}}
    remarque = {"section": "incertitude", "critere": "incertitude_dite", "phrase": fin or remplacer_etiquettes(phrase, faits), "correction": "Dis que ce résultat est fragile."}
    gardees, ignorees = verificateur.controler_remarques(GrilleVerification(grille={"incertitude": {**dict.fromkeys(CRITERES, 1), "incertitude_dite": 0}}, erreurs=[remarque]), e)
    assert gardees == [] and len(ignorees) == 1


def test_rien_de_fragile_rien_a_dire():
    e, faits = vrai_etat(("souss_massa",), ("tasmax",), (PRES,))
    utile = f"Le nombre de jours de vague de chaleur augmente de {etiquette(faits, 'VCJ', PRES)}. Les modèles indiquent un accord sur ce changement."
    vide = "Les résultats concernant les autres indicateurs thermiques affichent également une forte robustesse. En revanche, les informations manquent pour identifier des résultats fragiles dans les simulations disponibles."
    s = redacteur._nettoyer(section(utile, vide), "incertitude", e)
    assert len(s.paragraphes) == 2 and s.paragraphes[1].endswith("Les modèles s'accordent sur ce changement.")
    assert "Aucun résultat de la liste n'est fragile" in redacteur._message("incertitude", e, redacteur.faits_pour("incertitude", e, {}), None, [])


# --- le rapport sur la pluie à Marrakech, 27 décembre : +9 jours est « moyen » sous SSP2-4.5, +14 jours est « solide » sous SSP5-8.5

@pytest.fixture(scope="module")
def marrakech():
    e, faits = vrai_etat(("marrakech_haut_atlas",), ("pr",), (PRES,))
    assert [next(f.etiquette for f in faits if (f.indicateur, f.scenario) == ("CDD", s)) for s in ("ssp245", "ssp585")] == ["moyen", "solide"]
    return e, faits, etiquette(faits, "CDD", PRES), etiquette(faits, "CDD", PRES, "ssp585")


SERIE = f"Dans la zone Marrakech-Haut Atlas, en {PRES}, la plus longue série de jours secs"


@pytest.mark.parametrize("texte, juste", [
    ("{S} montre un changement de {A} sous SSP2-4.5, tandis que la plupart des modèles indiquent que cet indicateur augmente de {B} sous SSP5-8.5.", False),
    ("{S} montre un changement de {A} sous SSP2-4.5 et augmente de {B} sous SSP5-8.5. La plupart des modèles indiquent ce changement pour la première tendance.", False),
    ("{S} montre, selon la plupart des modèles, un changement de {A} sous SSP2-4.5, tandis que cet indicateur augmente de {B} sous SSP5-8.5.", True),
    ("{S} montre un changement de {A} sous SSP2-4.5. La plupart des modèles indiquent ce changement. Cet indicateur augmente de {B} sous SSP5-8.5.", True),
    ("{S} montre un changement de {A} sous SSP2-4.5 et augmente de {B} sous SSP5-8.5. La plupart des modèles indiquent ces changements.", True),
])
def test_la_plupart_des_modeles_porte_sur_le_bon_nombre(marrakech, texte, juste):
    _, faits, a, b = marrakech
    erreurs = controler_texte({"pluie": section(texte.replace("{S}", SERIE).replace("{A}", a).replace("{B}", b))}, faits, 5)
    assert ([x.regle for x in erreurs] == []) if juste else ([x.regle for x in erreurs] == ["accord"] and "concerne seulement" in erreurs[0].message)


def test_montre_que_les_simulations_montrent(marrakech):
    e, _, a, _ = marrakech
    s = redacteur._nettoyer(section(f"La plus longue série de jours secs montre que les simulations montrent un changement de {a} en {PRES} sous SSP2-4.5."), "pluie", e)
    assert s.paragraphes == [f"Pour la plus longue série de jours secs, les simulations montrent un changement de {a} en {PRES} sous SSP2-4.5."]


def test_deux_faits_fragiles_un_pluriel(marrakech):
    e, faits, a, b = marrakech
    x, y = etiquette(faits, "RX1", PRES), etiquette(faits, "RX1", PRES, "ssp585")
    fin = "Les modèles ne s'accordent pas sur ce changement."
    s = redacteur._nettoyer(section(f"La plus forte pluie en un jour change de {x} puis de {y}. {fin}", f"Elle change de {x}. {fin}"), "pluie", e)
    assert s.paragraphes[0].endswith("ne s'accordent pas sur ces changements.") and s.paragraphes[1].endswith(fin)

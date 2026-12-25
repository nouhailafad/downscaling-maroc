"""Le gardien : une bonne phrase passe, une phrase fausse est attrapée, avec la bonne règle."""
import pytest

from src.agents.contrats import Fait, Section, chiffres_libres
from src.rapport.controle import controler_texte, limites_absentes, phrases
from src.rapport.faits import FORMULES
from src.rapport.limites import LIMITES, UN_SEUL_MODELE


def fait(numero, code, zone, periode, scenario, valeur, basse, haute, unite, accord, etiquette):
    return Fait(id=f"F{numero:03d}", indicateur=code, zone=zone, periode=periode, scenario=scenario, valeur=valeur, borne_basse=basse,
                borne_haute=haute, unite=unite, accord=accord, etiquette=etiquette, formule_autorisee=FORMULES[etiquette])


LOIN, PRES = "2081-2100", "2041-2060"
FAITS = [
    fait(1, "TXmoy", "marrakech_haut_atlas", LOIN, "ssp585", 5.2, 3.9, 7.0, "°C", "5/5", "solide"),
    fait(2, "TXmoy", "marrakech_haut_atlas", LOIN, "ssp245", 2.8, 2.0, 3.8, "°C", "5/5", "solide"),
    fait(3, "TX35", "oriental", LOIN, "ssp585", 60.0, 40.0, 90.0, "jours", "5/5", "solide"),
    fait(4, "PRtot", "souss_massa", LOIN, "ssp585", -38.0, -62.0, -20.0, "%", "5/5", "solide"),
    fait(5, "PRtot", "souss_massa", LOIN, "ssp245", -6.0, -19.0, 8.0, "%", "3/5", "fragile"),
    fait(6, "PRtot", "souss_massa", PRES, "ssp585", -12.0, -30.0, 4.0, "%", "4/5", "moyen"),
    fait(7, "CDD", "rif_nord", LOIN, "ssp585", 20.0, 5.0, 50.0, "jours", "5/5", "solide"),
    fait(8, "PRtot", "sud_saharien", LOIN, "ssp585", -9.0, -15.0, -2.0, "mm", "5/5", "solide"),
    fait(9, "PRtot", "oriental", LOIN, "ssp585", -30.0, -50.0, -3.0, "%", "4/5", "solide"),
]
M = "Dans la zone Marrakech-Haut Atlas, sous le scénario SSP5-8.5, "
S = "Dans le Souss-Massa, sous le scénario SSP5-8.5, "


def regles(*paragraphes, faits=FAITS):
    s = Section(titre_section="t", paragraphes=list(paragraphes), faits_utilises=[])
    return {e.regle for e in controler_texte({"temperature": s}, faits)}


BONNES = [
    M + "la température maximale moyenne augmente de {{F001}} en 2081-2100. Les modèles s'accordent sur ce réchauffement.",
    "Vers la fin du siècle, à Marrakech, la température augmente de {{F002}} sous SSP2-4.5 et de {{F001}} sous SSP5-8.5.",
    "À Marrakech, en 2081-2100, sous SSP5-8.5 puis SSP2-4.5, la hausse de la température est de {{F001}} et de {{F002}}.",
    "Dans l'Oriental, sous SSP5-8.5, les simulations indiquent {{F003}} de plus au-dessus de 35 °C à la fin du siècle.",
    "À Oujda, le nombre de jours au-dessus de 35 °C augmente de {{F003}} en 2081-2100, sous le scénario d'émissions très fortes.",
    S + "la pluie totale diminue de {{F004}} en 2081-2100.",
    "À Agadir, la pluie baisse davantage. En 2081-2100, sous SSP5-8.5, la réduction atteint {{F004}}.",
    "Dans le Souss-Massa, sous SSP2-4.5, en 2081-2100, les simulations de la pluie montrent {{F005}}. Les modèles ne s'accordent pas sur ce changement.",
    S + "pour 2041-2060, la plupart des modèles indiquent {{F006}} de la pluie.",
    "Dans le Rif, sous SSP5-8.5, en 2081-2100, la plus longue série de jours secs s'allonge de {{F007}}.",
    "Dans la zone Sud saharien, sous SSP5-8.5, la pluie perd {{F008}} en 2081-2100.",
    "Une vague de chaleur dure au moins trois jours. ERA5 et CMIP6 servent de base, entre 1981 et 2014.",
    "Les deux scénarios décrivent des futurs possibles. L'environnement et l'opéra ne sont pas des verbes.",
    "Les simulations indiquent que la température augmentera de {{F001}} à Marrakech, sous SSP5-8.5, en 2081-2100.",
    "Selon les modèles, les canicules seront plus longues.",
    "Dans l'Oriental et à Marrakech, sous SSP5-8.5, en 2081-2100, la chaleur progresse : {{F003}} au-dessus de 35 °C, et {{F001}} pour la température.",
]


@pytest.mark.parametrize("texte", BONNES)
def test_bonnes_phrases(texte):
    assert regles(texte) == set()


MAUVAISES = [
    # étiquettes
    ("La température augmente de {{F999}}.", "etiquette"), ("La température augmente de {F001}.", "etiquette"), ("Voir F001.", "etiquette"),
    # chiffres et calculs
    (M + "la température augmente de 5,2 °C.", "chiffre_libre"), ("La pluie diminue de 30 %.", "chiffre_libre"), ("Il y aura 35 °C de plus.", "chiffre_libre"),
    ("La chaleur est deux fois plus forte.", "calcul_en_mots"), ("Le nombre de canicules double.", "calcul_en_mots"), ("La pluie perd la moitié de son total.", "calcul_en_mots"),
    ("La pluie recule d'un tiers.", "calcul_en_mots"), ("La température gagne cinq degrés.", "calcul_en_mots"), ("La saison dure vingt jours de plus.", "calcul_en_mots"),
    # sens
    (M + "la température diminue de {{F001}} en 2081-2100.", "sens"), (S + "la pluie augmente de {{F004}} en 2081-2100.", "sens"),
    (S + "la pluie est de {{F004}} en 2081-2100.", "sens"), (S + "en 2081-2100, il y a {{F004}} de pluie en plus.", "sens"),
    ("Dans le Souss, sous SSP2-4.5, en 2081-2100, la pluie diminue de {{F005}}. Les modèles ne s'accordent pas.", "sens"),
    (S + "la pluie ne diminue pas de {{F004}} en 2081-2100.", "sens"),
    # contexte : un bon nombre au mauvais endroit
    ("Dans l'Oriental, sous SSP5-8.5, la température augmente de {{F001}} en 2081-2100.", "contexte"),
    ("À Agadir, sous SSP5-8.5, la température augmente de {{F001}} en 2081-2100.", "contexte"),
    ("À Marrakech, sous SSP2-4.5, la température augmente de {{F001}} en 2081-2100.", "contexte"),
    ("À Marrakech, sous SSP5-8.5, la température augmente de {{F001}} vers 2050.", "contexte"),
    ("À Marrakech, en fin de siècle, la température augmente de {{F002}} sous SSP5-8.5 et de {{F001}} sous SSP2-4.5.", "contexte"),
    ("La température augmente de {{F001}}.", "contexte"), ("À Marrakech, en 2081-2100, la température augmente de {{F001}}.", "contexte"),
    (M + "les canicules augmentent de {{F001}} en 2081-2100.", "contexte"),
    ("Dans toutes les zones, sous SSP5-8.5, en 2081-2100, la pluie diminue de {{F004}}.", "contexte"),
    # accord des modèles
    ("Dans le Souss, sous SSP2-4.5, en 2081-2100, les simulations de la pluie montrent {{F005}}.", "accord"),
    ("Dans le Souss, sous SSP2-4.5, en 2081-2100, la pluie montre {{F005}}. Les modèles s'accordent sur ce résultat.", "accord"),
    (S + "pour 2041-2060, les simulations de la pluie montrent {{F006}}.", "accord"),
    (S + "pour 2041-2060, tous les modèles montrent {{F006}} de la pluie.", "accord"),
    ("Dans l'Oriental, sous SSP5-8.5, en 2081-2100, la pluie diminue de {{F009}}. Tous les modèles vont dans ce sens.", "accord"),
    # certitude
    ("Il fera plus chaud à Marrakech.", "certitude"), ("La pluie va diminuer.", "certitude"), ("Le climat deviendra plus sec.", "certitude"),
    ("Les modèles indiquent que la chaleur augmentera inévitablement.", "certitude"), ("La sécheresse augmentera.", "certitude"),
    ("Une hausse est très probable.", "probabilite"), ("Il y a de fortes chances que la pluie diminue.", "probabilite"),
]


@pytest.mark.parametrize("texte, regle", MAUVAISES)
def test_mauvaises_phrases(texte, regle):
    assert regle in regles(texte)


def test_le_contexte_vient_de_la_phrase_d_avant_mais_pas_d_un_autre_paragraphe():
    avant = "Voici Marrakech à la fin du siècle, sous le scénario SSP5-8.5."
    assert regles(avant + " La température augmente de {{F001}}.") == set()
    assert regles(avant, "La température augmente de {{F001}}.") == {"contexte"}


def test_un_seul_modele():
    seul = [fait(1, "TXmoy", "oriental", LOIN, "ssp585", 7.4, None, None, "°C", None, "un_seul_modele")]
    debut = "Dans l'Oriental, sous SSP5-8.5, en 2081-2100, la température augmente de {{F001}}."
    assert regles(debut, faits=seul) == set()
    assert regles(debut + " Les modèles s'accordent sur ce changement.", faits=seul) == {"accord"}


def test_le_message_dit_comment_corriger():
    s = Section(titre_section="t", paragraphes=["Bonjour. " + S + "la pluie augmente de {{F004}} en 2081-2100."], faits_utilises=[])
    e = controler_texte({"pluie": s}, FAITS)[0]
    assert e.section == "pluie" and e.phrase.startswith("Dans le Souss-Massa") and "« diminue de {{F004}} »" in e.message


def test_decoupage_en_phrases():
    assert phrases("Sous SSP5-8.5, en 2081-2100. La pluie baisse ! {{F001}} suit.") == ["Sous SSP5-8.5, en 2081-2100.", "La pluie baisse !", "{{F001}} suit."]


def test_35_degres_permis_seulement_comme_seuil():
    assert chiffres_libres("jours au-dessus de 35 °C") == [] and chiffres_libres("jours dépassant 35 °C") == []
    assert chiffres_libres("augmente de 35 °C") == ["35"] and chiffres_libres("au-dessus de 40 °C") == ["40"]


def test_limites_obligatoires():
    texte = "\n".join(LIMITES)
    assert limites_absentes(texte, False) == [] and limites_absentes(texte, True) == [UN_SEUL_MODELE]
    assert limites_absentes(texte.replace("probabilité", "certitude"), False) == [LIMITES[4]]


@pytest.mark.parametrize("texte", ["Les scénarios sont des hypothèses, sans dire lequel arrivera.", "On ne sait pas lequel se réalisera.",
                                   "Les scénarios sont des hypothèses : on ne sait pas lequel se produira."])
def test_un_futur_presente_comme_inconnu_est_permis(texte):
    """Vraie erreur du 25 décembre : le gardien refusait la première phrase, et l'agent écrivait une phrase vide de sens à la place."""
    assert regles(texte) == set()


def test_une_seule_zone_nommee_une_fois_par_section():
    seule = [f for f in FAITS if f.zone == "marrakech_haut_atlas"]
    suite = "Sous SSP5-8.5, en 2081-2100, la température augmente de {{F001}}."
    assert regles("Voici la zone Marrakech-Haut Atlas.", suite, faits=seule) == set()
    assert regles(suite, faits=seule) == {"contexte"}                                       # jamais nommée
    assert regles("Voici la zone Marrakech-Haut Atlas.", suite) == {"contexte"}             # plusieurs zones dans le rapport

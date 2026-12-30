"""Le Rédacteur : il écrit le rapport, section par section, sans jamais écrire un nombre.

Pour chaque section : le modèle de langage écrit, le gardien contrôle, une correction est possible tout de suite.
Au retour du Vérificateur, seules les sections en erreur repartent. Le code garantit deux choses :
- une section correcte n'est jamais remplacée par une section fausse ;
- à la fin, une section qui garde une erreur de nombre est remplacée par le texte à trous.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from src.agents.contrats import Fait, Section
from src.agents.etat import Etat
from src.config import charger_config
from src.llm.client import ERREURS_LLM
from src.llm.prompts import remplir, systeme
from src.periodes import a_ecrire, en_liste, futurs
from src.rapport.controle import Erreur, controler_texte, parle_des_sources, phrases, source_mal_attribuee
from src.rapport.faits import ETIQUETTE, SCENARIOS, decrire_faits, faits_de_section, faits_par_theme, indicateurs_demandes, zones_extremes
from src.rapport.trous import A_EGALITE, TITRES, phrases_des_sources, resume_de_plusieurs_zones, section_a_trous
from src.science.indices import NOMS

if TYPE_CHECKING:
    from src.agents.superviseur import Services

FRAGILES = "Puis les résultats fragiles, et pourquoi ils le sont."
# nom → (mots, objectif, points obligatoires). « Données et méthode » est écrite par le code : src/rapport/methode.py.
SECTIONS = {
    "temperature": (130, "Donner les changements de température et de chaleur.",
                    "Pour chaque indicateur, commencer par la période la plus lointaine, puis donner la période plus proche."),
    "pluie": (130, "Donner les changements de pluie et de sécheresse.",
              "Pour chaque indicateur, commencer par la période la plus lointaine, puis donner la période plus proche. Dire où les modèles ne s'accordent pas."),
    "incertitude": (110, "Dire quels résultats sont solides et lesquels sont fragiles.",
                    "La source principale des différences est déjà écrite au début de la section : n'en parle pas. "
                    f"Commencer, en peu de mots, par un résultat solide. {FRAGILES}"),
    "resume": (90, "Répondre directement à la demande de l'utilisateur.",
               "Donner cet indicateur pour toutes les zones, puis les autres faits. Si un fait n'est pas partagé par tous les modèles, le dire."),
}
ORDRE_DU_RAPPORT = ("resume", "temperature", "pluie", "incertitude")
ZONES_POUR_UNE_SYNTHESE = 4                              # à partir de quatre zones, le résumé est une synthèse écrite par le code
RIEN_A_DIRE = re.compile(r"^Les (?:résultats|changements) (?:concernant|pour|sur) les autres indicateurs\b|^(?:[\w' ]+, )?(?:Les|Des|Aucune?|Il n'y a (?:pas|aucune?)) .*\b(?:informations?|données?|faits?)\b.*(?:\bmanqu\w+|\bdisponibles?\b|\bfournie?s?\b|\babsente?s?\b)", re.I)
ACCORD_SEUL = re.compile(r"^Les modèles (?:s'accordent|sont d'accord|convergent|(?:indiquent|montrent) un accord) sur (?:ce changement|(?:tous )?ces changements)\.$")
ACCORD_PARTIEL = {"fragile": re.compile(r"^(Les modèles ne s'accordent pas sur) ce changement\.$"), "moyen": re.compile(r"^(La plupart des modèles indiquent) ce changement\.$")}
MONTRE_DEUX_FOIS = re.compile(r"^(L[ae]s? [^{},]{3,60}?) (?:montre|indique)(?:nt)? que (les simulations (?:montrent|indiquent)) ", re.I)
ZONES_CITEES = "Les zones citées sont celles où le changement est le plus faible ou le plus fort sous "
PERIODES_CITEES = "Cette section donne aussi, en tableau, les résultats de "
ZONES_EN_TABLEAU = "Cette section donne toutes les zones en tableau."
PHRASE_VIDE = re.compile(r"^(?:(?:Les |Ces )(?:simulations|modèles|résultats) (?:indiquent|montrent) (?:ces|cette|ce|cet) (?:évolutions?|changements?|résultats?|tendances?)|"
                         r"L'accord des modèles n'est pas une preuve|Les scénarios sont des hypothèses\b.*)\.$", re.I)          # déjà dit ailleurs par le code
TIC = re.compile(r"^(?:En effet|Par ailleurs|De plus|En outre|Enfin|Ainsi|De même|En résumé|En conclusion|En somme|Il (?:est important|convient|faut|est à) (?:de |à )?(?:noter|souligner|rappeler) que),?\s+", re.I)
PUIS = re.compile(r",?\s+puis\s+", re.I)
ESSAIS_IMMEDIATS = 2                                     # une version, puis une correction


def sections_utiles(etat: Etat) -> list[str]:
    """Une section sans objet n'est pas écrite."""
    variables = etat["plan"]["variables"]
    absentes = {s for s, v in (("temperature", "tasmax"), ("pluie", "pr")) if v not in variables}
    return [s for s in SECTIONS if s not in absentes]


def _faits(etat: Etat) -> list[Fait]:
    return [Fait.model_validate(f) for f in etat["faits"]]


def _modeles(etat: Etat) -> list[str]:
    return [m["modele"] for m in etat["selection"]["retenus"]]


def sources_attendues(etat: Etat) -> dict[tuple[str, str], str]:
    return {(x["variable"], x["periode"]): x["dominante"] for x in etat.get("incertitude") or []}


def _faits_du_bilan(etat: Etat, tous: list[Fait]) -> list[Fait]:
    """Les faits choisis par l'Évaluateur : au plus deux solides, déjà donnés plus haut dans le rapport, puis quatre fragiles. Message par message, pour garder les scénarios ensemble."""
    connus, bilan, choisis = {f.id: f for f in tous}, etat.get("bilan") or {}, []
    for nom, maximum in (("messages_solides", 2), ("messages_fragiles", 4)):
        cites = dict.fromkeys(i for m in bilan.get(nom) or [] for i in m["faits"] if i in connus)
        choisis += [connus[i] for i in list(cites)[:maximum]]
    return choisis


def faits_pour(nom: str, etat: Etat, brouillon: dict) -> list[Fait]:
    """Assez de faits pour comparer les zones, pas trop pour rester lisible."""
    tous, zones, premiers = _faits(etat), len(etat["plan"]["zones"]), indicateurs_demandes(etat["demande"])
    if nom == "incertitude":
        return _faits_du_bilan(etat, tous) or faits_de_section(tous, nom, 6)
    if nom != "resume" and zones >= ZONES_POUR_UNE_SYNTHESE:
        tous = zones_extremes(tous)                      # énumérer six zones serait illisible : le tableau les donne toutes
    return faits_par_theme(tous, nom, min(12, max(8, 4 * zones)), premiers)


def controler_section(nom: str, section: Section, faits: list[Fait], autorises: list[Fait], n_modeles: int, sources: dict | None = None) -> list[Erreur]:
    """Le gardien, plus quatre règles propres à une section : assez de résultats, bons faits, bonne longueur, bonne source d'incertitude."""
    erreurs = controler_texte({nom: section}, faits, n_modeles)
    texte = " ".join(section.paragraphes)
    cites, permis, mots = set(ETIQUETTE.findall(texte)), {f.id for f in (faits if nom == "resume" else autorises)}, SECTIONS[nom][0]
    if len(cites & permis) < min(2, len(permis)):
        erreurs.append(Erreur(nom, "resultats", "", f"La section doit citer au moins {min(2, len(permis))} faits de la liste, avec leurs étiquettes."))
    if hors := sorted(cites - permis):
        erreurs.append(Erreur(nom, "etiquette", "", f"Faits absents de la liste de cette section : {', '.join(hors)}."))
    n = len(texte.split())
    for p in (p for x in section.paragraphes for p in phrases(x)):
        if sources and (message := source_mal_attribuee(p, sources)):
            erreurs.append(Erreur(nom, "source", p, message))
    if n > 1.8 * mots:
        erreurs.append(Erreur(nom, "longueur", "", f"Section trop longue : {n} mots, vise {mots}."))
    elif n < 0.2 * mots:
        erreurs.append(Erreur(nom, "longueur", "", f"Section trop courte : {n} mots, vise {mots}."))
    return erreurs


def souhaits(nom: str, section: Section, autorises: list[Fait]) -> list[Erreur]:
    """Un défaut d'ordre mérite une seconde version, jamais un refus."""
    cites = ETIQUETTE.findall(" ".join(section.paragraphes))
    connus = {f.id: f.indicateur for f in autorises}
    if nom == "incertitude" or not autorises or not cites or connus.get(cites[0]) == autorises[0].indicateur:
        return []
    return [Erreur(nom, "ordre", "", f"Commence par ce que l'utilisateur demande : {NOMS[autorises[0].indicateur].lower()}.")]


def _contexte(nom: str, etat: Etat) -> str:
    """Ce que l'agent peut savoir en plus des faits, sans aucun nombre."""
    lignes = [f"Demande de l'utilisateur : {etat['demande'].replace('<', '‹').replace('>', '›')}"]
    return "\n".join([*lignes, "Scénarios : SSP2-4.5 suppose des émissions moyennes de gaz à effet de serre, SSP5-8.5 des émissions très fortes"])


def _avertissements(etat: Etat) -> list[str]:
    return list((etat.get("bilan") or {}).get("avertissements", []))


def _pour_le_code(etat: Etat) -> list[str]:
    """Les premières phrases de la section « incertitude » écrite par le code."""
    return [*phrases_des_sources(etat.get("incertitude") or []), *_avertissements(etat)]


def _extrait_du_bilan(etat: Etat) -> str:
    """Ce que l'Évaluateur a retenu. Le code l'a déjà contrôlé."""
    b = etat.get("bilan") or {}
    lignes = [f"Solide ({', '.join(m['faits'])}) : {m['message']}" for m in b.get("messages_solides") or []]
    lignes += [f"Fragile ({', '.join(m['faits'])}) : {m['message']} {m['pourquoi']}" for m in b.get("messages_fragiles") or []]
    return "\n".join([*lignes, *_avertissements(etat)])


def _retour(ancienne: dict | None, erreurs: list[dict]) -> str:
    if not erreurs:
        return "aucune"
    lignes = [f"- {'« ' + e['phrase'] + ' » : ' if e['phrase'] else ''}{e['correction']}" for e in erreurs]
    return "Version précédente :\n" + "\n".join((ancienne or {}).get("paragraphes", [])) + "\nErreurs :\n" + "\n".join(lignes)


def _message(nom: str, etat: Etat, autorises: list[Fait], ancienne: dict | None, erreurs: list[dict]) -> str:
    mots, objectif, points = SECTIONS[nom]
    if nom == "incertitude" and not any(f.etiquette in ("fragile", "moyen") for f in autorises):
        points = points.replace(FRAGILES, "Aucun résultat de la liste n'est fragile : n'en parle pas.")
    if nom != "incertitude" and autorises:
        points = f"Commencer par : {NOMS[autorises[0].indicateur].lower()}. {points}"
        if len({f.zone for f in autorises}) > 1:
            points += " Comparer les zones à la même période."
        if _note_des_zones(nom, etat):
            points += " N'écris pas quelle zone change le plus ou le moins : le code l'ajoute."
    return remplir("redacteur_utilisateur", nom_section=TITRES[nom], objectif=objectif, n_mots=mots, contexte=_contexte(nom, etat),
                   faits_section=decrire_faits(autorises) or "aucun : n'écris aucune étiquette", points_obligatoires=points,
                   extrait_bilan=(_extrait_du_bilan(etat) if nom == "incertitude" else "") or "aucun", retour_verificateur=_retour(ancienne, erreurs))


def _sans_tic(phrase: str) -> str:
    """« Par ailleurs, la pluie diminue. » → « La pluie diminue. » ; « La pluie montre que les simulations montrent » → « Pour la pluie, les simulations montrent »."""
    reste = MONTRE_DEUX_FOIS.sub(lambda m: f"Pour {m[1][0].lower()}{m[1][1:]}, {m[2]} ", TIC.sub("", phrase))
    return reste[:1].upper() + reste[1:]


def _sans_retour_en_arriere(phrase: str) -> str:
    """« diminue de A en 2081-2100, puis de B en 2041-2060 » : « puis » raconte le temps à l'envers. Le code écrit « et »."""
    motif = re.compile("|".join(map(re.escape, futurs())))
    for m in reversed(list(PUIS.finditer(phrase))):
        avant, apres = phrase[:m.start()], phrase[m.end():]
        derniere, suivante = next(iter(motif.findall(avant)[-1:]), ""), next(iter(motif.findall(apres)), "")
        if derniere and suivante and suivante < derniere:
            phrase = f"{avant}, et {apres}"
    return phrase


def _debut_des_incertitudes(etat: Etat) -> str:
    """La source principale, d'après le calcul. S'il n'y a qu'une zone, elle est nommée ici, pour toute la section."""
    texte, zones = " ".join(phrases_des_sources(etat.get("incertitude") or [])), etat["plan"]["zones"]
    if texte and len(zones) == 1:
        texte = f"Dans la zone {charger_config()['zones'][zones[0]]['nom']}, {texte[0].lower()}{texte[1:]}"
    return texte


def _note_des_zones(nom: str, etat: Etat) -> str:
    """À partir de quatre zones, le lecteur doit savoir pourquoi certaines seulement sont citées."""
    if nom not in ("temperature", "pluie") or len(etat["plan"]["zones"]) < ZONES_POUR_UNE_SYNTHESE:
        return ""
    reserve = ", parmi les zones qui ont la même unité" if nom == "pluie" and any(f["unite"] == "mm" for f in etat["faits"]) else ""
    return f"{ZONES_CITEES}{SCENARIOS[max(etat['plan']['scenarios'])]}{reserve}. {ZONES_EN_TABLEAU}"


def _note_des_periodes(nom: str, etat: Etat) -> str:
    """Au-delà de deux périodes, le texte compare la plus proche et la plus lointaine. Le lecteur doit savoir où sont les autres."""
    autres = [p for p in futurs() if p in etat["plan"]["periodes"] and p not in a_ecrire(etat["plan"]["periodes"])]
    return f"{PERIODES_CITEES}{en_liste(autres)}." if autres and nom in ("temperature", "pluie") else ""


def _au_pluriel(phrase: str, precedente: str, etiquettes: dict[str, str]) -> str:
    """Deux faits fragiles dans la phrase d'avant : « Les modèles ne s'accordent pas sur ces changements. »"""
    citees = [etiquettes.get(i) for i in ETIQUETTE.findall(precedente)]
    for nom, forme in ACCORD_PARTIEL.items():
        if len(citees) > 1 and set(citees) == {nom}:
            phrase = forme.sub(r"\1 ces changements.", phrase)
    return phrase


def _accord_une_fois(paragraphes: list[str], etiquettes: dict[str, str]) -> list[str]:
    """« Les modèles s'accordent sur ce changement » : une seule fois si tous les faits cités sont solides, sinon à sa place et au bon nombre."""
    coupes, solides = [phrases(p) for p in paragraphes], {i for i, e in etiquettes.items() if e == "solide"}
    if sum(bool(ACCORD_SEUL.match(p)) for x in coupes for p in x) > 1 and set(ETIQUETTE.findall(" ".join(paragraphes))) <= solides:
        restes = [" ".join(p for p in x if not ACCORD_SEUL.match(p)) for x in coupes]
        restes = [x for x in restes if x]
        return [*restes[:-1], f"{restes[-1]} Les modèles s'accordent sur tous ces changements."]
    sortie = []
    for x in coupes:
        nombre, ecrites = 0, []
        for p in x:
            if ACCORD_SEUL.match(p):
                p, nombre = f"Les modèles s'accordent sur {'ces changements' if nombre > 1 else 'ce changement'}.", 0
            nombre += len(ETIQUETTE.findall(p))
            ecrites.append(_au_pluriel(p, ecrites[-1] if ecrites else "", etiquettes))
        sortie.append(" ".join(ecrites))
    return sortie


def _nettoyer(s: Section, nom: str, etat: Etat | None = None) -> Section:
    """Ce que le code sait écrire sans erreur vient du code : titre, liste des faits, source principale, accord des modèles, choix des zones."""
    cites = sorted(set(ETIQUETTE.findall(" ".join(s.paragraphes))))

    def inutile(p: str) -> bool:
        if ETIQUETTE.search(p):
            return False
        ajoutee = nom == "incertitude" and etat is not None and (parle_des_sources(p) or f"viennent {A_EGALITE}" in p) or p.startswith((ZONES_CITEES, PERIODES_CITEES)) or p == ZONES_EN_TABLEAU
        return bool(ajoutee or PHRASE_VIDE.match(p) or RIEN_A_DIRE.match(p))
    utiles = [" ".join(_sans_retour_en_arriere(_sans_tic(p)) for p in phrases(x) if not inutile(p)) for x in s.paragraphes]
    paragraphes = [x for x in utiles if x] or s.paragraphes
    if etat is not None:
        paragraphes = _accord_une_fois(paragraphes, {f["id"]: f["etiquette"] for f in etat["faits"]})
        if nom == "incertitude" and (sources := _debut_des_incertitudes(etat)):
            paragraphes = [sources, *(p for p in paragraphes if p != sources)]
        for note in filter(None, (_note_des_zones(nom, etat), _note_des_periodes(nom, etat))):
            paragraphes = [*paragraphes[:-1], f"{paragraphes[-1]} {note}"]
    return Section(titre_section=TITRES[nom], paragraphes=paragraphes, faits_utilises=cites)


def _par_le_code(nom: str, etat: Etat, autorises: list[Fait]) -> Section:
    return _nettoyer(section_a_trous(nom, autorises, _modeles(etat), _pour_le_code(etat), len(etat["plan"]["zones"]) == 1), nom, etat)


def ecrire_section(nom: str, etat: Etat, services: Services, brouillon: dict, retours: list[dict]) -> tuple[Section, list[Erreur], str]:
    """(section, erreurs de code restantes, auteur). Auteur : « agent » ou « code »."""
    autorises, faits, n = faits_pour(nom, etat, brouillon), _faits(etat), len(_modeles(etat))
    a_trous = _par_le_code(nom, etat, autorises)
    if nom == "resume" and len({f.zone for f in faits}) >= ZONES_POUR_UNE_SYNTHESE:
        return resume_de_plusieurs_zones(faits, indicateurs_demandes(etat["demande"])), [], "code"
    if services.client is None:
        return a_trous, [], "code"
    ancienne, erreurs_dites = brouillon.get(nom), retours
    meilleure: tuple[Section, list[Erreur]] | None = None
    defauts = 0
    for _ in range(ESSAIS_IMMEDIATS):
        s = _nettoyer(services.client.appeler("redacteur", systeme("redacteur"), _message(nom, etat, autorises, ancienne, erreurs_dites), Section), nom, etat)
        erreurs = controler_section(nom, s, faits, autorises, n, sources_attendues(etat))
        a_revoir = souhaits(nom, s, autorises)
        if meilleure is None or (len(erreurs), len(a_revoir)) < (len(meilleure[1]), defauts):
            meilleure, defauts = (s, erreurs), len(a_revoir)
        if not (erreurs or a_revoir):
            break
        erreurs = [*erreurs, *a_revoir]
        services.journal.ecrire("redacteur", "boucle", f"section {nom} refusée par le gardien", [e.en_dict() for e in erreurs])
        ancienne, erreurs_dites = s.model_dump(), [*retours, *({"phrase": e.phrase, "correction": e.message} for e in erreurs)]
    return *meilleure, "agent"


def rediger(etat: Etat, services: Services) -> dict:
    """Le nœud Rédacteur."""
    brouillon, retours = dict(etat.get("brouillon") or {}), etat.get("a_corriger") or []
    dernier_passage = (etat.get("essais") or {}).get("redaction", 0) >= charger_config()["limites"]["essais_redaction"]
    faits, n, alertes = _faits(etat), len(_modeles(etat)), []
    for nom in sections_utiles(etat):
        siens = [r for r in retours if r["section"] in (nom, "*")]
        if nom in brouillon and not siens:
            continue
        ancienne = brouillon.get(nom)
        autorises = faits_pour(nom, etat, brouillon)
        try:
            section, erreurs, auteur = ecrire_section(nom, etat, services, brouillon, siens)
        except ERREURS_LLM as e:
            if ancienne is not None and not controler_section(nom, Section.model_validate(ancienne), faits, autorises, n, sources_attendues(etat)):
                alertes.append(f"Section « {TITRES[nom]} » non corrigée, le modèle de langage ne répond pas ({e.raison}).")
                continue
            section, erreurs, auteur = _par_le_code(nom, etat, autorises), [], "code"
            alertes.append(f"Section « {TITRES[nom]} » écrite par le code, sans modèle de langage ({e.raison}).")
        if erreurs and ancienne is not None and not controler_section(nom, Section.model_validate(ancienne), faits, autorises, n, sources_attendues(etat)):
            continue                                     # l'ancienne version n'avait que des défauts de style : elle reste
        if erreurs and dernier_passage:
            section, auteur = _par_le_code(nom, etat, autorises), "code"
            alertes.append(f"Section « {TITRES[nom]} » écrite par le code : le texte du modèle de langage gardait {len(erreurs)} erreur(s).")
        brouillon[nom] = {**section.model_dump(), "auteur": auteur}
    return {"brouillon": brouillon, "a_corriger": None, "alertes": alertes}

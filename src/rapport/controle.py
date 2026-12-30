"""Le gardien : il attrape les affirmations chiffrées fausses, avant toute relecture.

Il contrôle le texte du modèle de langage AVANT le remplacement des étiquettes {{F007}}. Chaque règle est simple,
et chaque message dit comment corriger. Le gardien ne comprend pas la langue : le Vérificateur, puis l'humain, relisent.
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import asdict, dataclass
from functools import lru_cache

from src.agents.contrats import Fait, Section, chiffres_libres
from src.config import charger_config
from src.periodes import futurs, mots_des_periodes
from src.rapport.faits import ETIQUETTE, SCENARIOS, mode_emploi, sens
from src.rapport.limites import LIMITES, UN_SEUL_MODELE
from src.science.indices import NOMS


@dataclass(frozen=True)
class Erreur:
    section: str
    regle: str
    phrase: str
    message: str

    def en_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------- vocabulaire

_NOMBRES = r"(?:deux|trois|quatre|cinq|six|sept|huit|neuf|dix|onze|douze|quinze|vingt|trente|quarante|cinquante|soixante|cent|mille)"
_UNITES = r"(?:degrés?|jours?|semaines?|mois|pour ?cent|points?|millimètres?|centimètres?|litres?)"
CALCUL_EN_MOTS = re.compile(
    rf"\b(?:{_NOMBRES}|\w+) fois (?:plus|moins)\b|\b(?:doubl|tripl|quadrupl)\w*|\bdivisée?s? par\b|\bmultipliée?s? par\b|"
    rf"\b(?:la|une) moitié\b|\b(?:un|le|deux|les deux) (?:tiers|quarts?|cinquièmes?|dixièmes?)\b|"
    rf"(?<!au moins )\b{_NOMBRES}(?: \w+)? {_UNITES}\b", re.I)
_HAUSSE = r"augment\w*|hausses?|accro[iî]\w*|élèv\w*|élév\w*|progress(?!iv)\w*|gagn\w*|allong\w*|réchauff\w*|grimp\w*|supplémentaires?|en plus|de plus"
_BAISSE = r"dimin\w*|baiss\w*|recul\w*|rédui\w*|réduct\w*|perd\w*|pertes?|chut\w*|décro[iî]\w*|raccourci\w*|en moins|de moins"
_DIRECTION = re.compile(rf"\b(?:(?P<hausse>{_HAUSSE})|(?P<baisse>{_BAISSE}))(?!\w)", re.I)
_APRES = re.compile(r"^\s*(?:\w+\s+){0,3}?(?:(?P<hausse>supplémentaires?|en plus|de plus)|(?P<baisse>en moins|de moins))(?!\w)", re.I)
_COLLE = re.compile(rf"\b(?:{_HAUSSE}|{_BAISSE})\s+(?:\w+\s+){{0,1}}(?:de|d'|à)\s*$", re.I)
_NEGATION = re.compile(rf"\bn(?:e |')(?:\w+ )?(?:{_HAUSSE}|{_BAISSE})\s+(?:pas|plus|guère)\b", re.I)

CERTITUDE = re.compile(r"\b(?:certainement|assurément|inévitabl\w*|inéluctabl\w*|sans (?:aucun )?doute|à coup sûr|il est (?:certain|sûr)|c'est (?:certain|sûr)|garanti\w*|va\b(?! dans)|vont\b(?! dans))", re.I)
PROBABILITE = re.compile(r"(?<!pas une )(?<!pas des )(?<!pas de )\bprobab\w*|\bchances? (?:sur|de|que)\b|\bintervalle de confiance\b", re.I)
FUTUR = re.compile(r"\b(?:sera|seront|fera|feront|aura|auront|ira|iront|deviendra|deviendront|\w+(?:era|eront|ira|iront|îtra|îtront|dra|dront|tra|tront))\b", re.I)
# « sans dire lequel arrivera », « on ne sait pas lequel se réalisera » : le futur y est présenté comme inconnu
INCONNU = re.compile(r"\b(?:sans (?:dire|indiquer|préciser|savoir)|ne (?:dit|disent|sait|savent|sais|savons) pas|personne ne sait|impossible de (?:dire|savoir))\b", re.I)
_PAS_UN_FUTUR = {"environ", "opéra", "caméra", "extra", "ultra", "contra", "tira"}
PRUDENCE = re.compile(r"\b(?:simulations?|modèles?|projections?)\b.{0,60}?\b(?:indiqu|montr|suggèr|projett|simul|donn|prévoi|s'accord|annonc)\w*|"
                      r"\b(?:indiqu|montr|suggèr|projet)\w*\b.{0,40}?\b(?:simulations?|modèles?|projections?)\b|\bselon (?:les|ces|la plupart|la majorité|le)\b|\bpourrai\w+", re.I)

ACCORD_DIT = re.compile(r"\bmodèles (?:\w+ )?(?:s'accordent|sont d'accord|convergent|concordent)|\btous les modèles\b|\baccord (?:fort|clair|net|solide)\b", re.I)
DESACCORD_DIT = re.compile(r"ne s'accordent pas|ne sont pas d'accord|divergent|désaccord|incertain\w*|incertitude|fragiles?|pas (?:solide|sûr|établi)\w*|contradictoires?", re.I)
DESACCORD_AFFIRME = re.compile(r"modèles (?:\w+ )?(?:ne s'accordent pas|ne sont pas d'accord|divergent|se contredisent)|désaccord", re.I)
PLUPART = re.compile(r"\b(?:la plupart|la majorité) des (?:modèles|simulations)\b", re.I)
AUTRE_PROPOSITION = re.compile(r"\b(?:tandis que|alors que|mais)\b|;", re.I)
PLUPART_DITE = re.compile(r"la plupart|la majorité|majoritairement|avec prudence|prudence", re.I)
EXAGERATION = re.compile(r"\bfidèlement\b|\bparfait\w*|\bexcellente?s?\b|\bsans (?:aucune )?erreur\b|\bimpeccable\w*", re.I)
MOTS_NOMBRES = {"deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8}
NOMBRE_DE_MODELES = re.compile(rf"\b({'|'.join(MOTS_NOMBRES)}) (?:\w+ )?modèles\b", re.I)
PLUSIEURS_MODELES = re.compile(r"\b(?:les|des|plusieurs|la plupart des|tous les|la majorité des) modèles\b(?! (?:mondiaux )?(?:ont|de langage))", re.I)

INDICATEURS = {
    "TXmoy": r"températures?|réchauffement", "TXx": r"jours? (?:\w+ )?le(?:s)? plus chauds?|température la plus|maximum annuel|pic de chaleur|journée la plus chaude",
    "TX35": r"35\s?°C", "VCJ": r"vagues? de chaleur|canicul\w*", "PRtot": r"pluies?|précipitations?|pluviométri\w*",
    "CDD": r"jours? secs|sécheresse|saison sèche|sans pluie|période sèche|séries? sèches?", "R1": r"jours? (?:\w+ )?de pluie|jours? pluvieux|jours? humides",
    "RX1": r"plus forte pluie|pluies? (?:\w+ )?(?:extrêmes?|intenses?|fortes?)|fortes? pluies?|en (?:un|une) (?:seul |seule )?(?:jour|journée)|averses?|pluie maximale",
}
_NOMS_ZONES = {"rif_nord": r"Rif", "casablanca_settat": r"Casablanca(?:-Settat)?", "marrakech_haut_atlas": r"(?:Marrakech(?:-| et le | et du )?)?Haut[- ]Atlas",
               "souss_massa": r"Souss(?:-Massa)?", "oriental": r"Oriental", "sud_saharien": r"[Ss]ud saharien|Sahara|sud du Maroc"}


# ---------------------------------------------------------------- outils

def phrases(paragraphe: str) -> list[str]:
    """Coupe après un point suivi d'une majuscule. « SSP5-8.5 » et « 2081-2100 » ne coupent rien."""
    return [p.strip() for p in re.split(r"(?<=[.!?…])[\s\u00a0]+(?=[«\"A-ZÀ-ÖØ-Þ{])", paragraphe) if p.strip()]


def motifs_connus() -> dict[str, list[tuple[str, re.Pattern]]]:
    c = charger_config()
    zones = [(z, re.compile("|".join([rf"(?<!\w)(?:{_NOMS_ZONES.get(z, re.escape(d['nom']))})(?!\w)", rf"(?<!\w){re.escape(d['nom'])}(?!\w)",
                                      *(rf"(?<!\w){re.escape(v)}(?!\w)" for v in c["villes_par_zone"].get(z, []))]))) for z, d in c["zones"].items()]
    emissions = r"émissions (?:très )?"
    scenarios = [("ssp245", re.compile(rf"\bssp\s?2-?4\.?5\b|{emissions}(?:moyennes|modérées|intermédiaires)|scénario (?:moyen|modéré|intermédiaire)", re.I)),
                 ("ssp585", re.compile(rf"\bssp\s?5-?8\.?5\b|{emissions}(?:fortes|élevées)|scénario (?:fort|élevé|pessimiste)", re.I))]
    mots = mots_des_periodes()
    periodes = [(nom, re.compile("|".join([rf"\b(?:{'|'.join(str(x) for x in range(a, b + 1))})\b", *([rf"\b(?:{mots[nom]})\b"] if nom in mots else [])]), re.I))
                for nom, (a, b) in futurs().items()]
    return {"zone": zones, "scenario": scenarios, "periode": periodes}


@lru_cache(maxsize=1)
def _noms_justes() -> re.Pattern:
    c = charger_config()
    noms = [re.escape(x) for x in (*(z["nom"] for z in c["zones"].values()), *(v for villes in c["villes_par_zone"].values() for v in villes), *c["villes_hors_zones"], "Haut Atlas", "Haut-Atlas", "Moyen Atlas", "Anti-Atlas", "Atlas")]
    return re.compile(rf"(?<![\w-])(?:{'|'.join(sorted([*noms, *_NOMS_ZONES.values()], key=len, reverse=True))})(?![\w-])")


_MORCEAUX = re.compile(r"[\w-]*(?<!\w)(?:Casablanca|Settat|Marrakech|Atlas|Souss|Massa|Rif|Oriental|Tanger|Agadir|Oujda|Laâyoune)(?!\w)[\w-]*")
_ZONE_NOMMEE = re.compile(r"\b(?:zone|région)\s+(?:de |du |d'|de l'|de la )?([A-ZÀ-Ý][\w-]*)")


def noms_de_zone_faux(phrase: str) -> list[str]:
    """« Casablanca-Trader » : un nom abîmé par le modèle de langage. Vu à l'étape 8.1, dans un texte où tous les nombres étaient justes."""
    reste = _noms_justes().sub(lambda m: " " * len(m[0]), phrase)
    return list(dict.fromkeys([*(m[0] for m in _MORCEAUX.finditer(reste)), *(m[1] for m in _ZONE_NOMMEE.finditer(reste))]))


def trouver_mentions(phrase: str, liste_motifs: list[tuple[str, re.Pattern]]) -> list[tuple[int, str]]:
    """(position, valeur). Deux mentions identiques à la suite, sans étiquette entre elles, n'en font qu'une."""
    brut = sorted((m.start(), valeur) for valeur, motif in liste_motifs for m in motif.finditer(phrase))
    gardees: list[tuple[int, str]] = []
    for position, valeur in brut:
        if gardees and gardees[-1][1] == valeur and not ETIQUETTE.search(phrase, gardees[-1][0], position):
            continue
        gardees.append((position, valeur))
    return gardees


def directions_dites(texte: str) -> set[str]:
    """« hausse », « baisse », les deux ou aucun : ce que les mots du texte annoncent."""
    return {m.lastgroup for m in _DIRECTION.finditer(texte)}


# ---------------------------------------------------------------- qui est la source principale de l'incertitude ?

_VARIABLES = {"tasmax": r"températures?|chaleurs?|canicul\w*|réchauffement", "pr": r"pluies?|précipitations?|sécheresses?|jours? secs"}
_MOT_SOURCE = re.compile(r"\b(?:(?P<modele>(?:choix du |choix des )?modèles?)|(?P<scenario>scénarios?|émissions)|(?P<methode>méthodes?|corrections?)|(?P<combinaisons>combinaisons?))\b", re.I)
_SOURCE_APRES = re.compile(r"\b(?:(?:source|cause|origine|facteur|part) (?:\w+ )?(?:principale?|dominante?|première?|majeure?)|(?:principale?|première?|plus grande|plus importante) (?:source|cause|origine|part|partie|facteur)|"
                           r"(?:vien(?:t|nent)|dépend\w*|provien(?:t|nent)) (?:surtout|d'abord|principalement|avant tout|essentiellement|en grande partie))\b", re.I)
_SOURCE_AVANT = re.compile(r"\b(?:domin(?:e|ent)|compte(?:nt)? le plus|pèse(?:nt)? le plus|change(?:nt)? le plus)\b", re.I)


def parle_des_sources(phrase: str) -> bool:
    """La phrase dit-elle d'où viennent les différences entre les résultats ?"""
    return bool(_SOURCE_APRES.search(phrase) or _SOURCE_AVANT.search(phrase))


def source_mal_attribuee(phrase: str, attendues: Mapping[tuple[str, str], str]) -> str | None:
    """« L'incertitude vient surtout des scénarios » : vrai pour la chaleur en fin de siècle, faux pour la pluie.

    `attendues` : (variable, période) → source calculée. La phrase est comparée à ce dont elle parle, ou à tout si elle ne le dit pas.
    """
    apres, avant = _SOURCE_APRES.search(phrase), _SOURCE_AVANT.search(phrase)
    if not (apres or avant):
        return None
    if apres:
        trouve = _MOT_SOURCE.search(phrase, apres.end()) or next(iter(list(_MOT_SOURCE.finditer(phrase, 0, apres.start()))[-1:]), None)
    else:
        trouve = next(iter(list(_MOT_SOURCE.finditer(phrase, 0, avant.start()))[-1:]), None)
    if trouve is None:
        return None
    variables = {v for v, motif in _VARIABLES.items() if re.search(rf"\b(?:{motif})\b", phrase, re.I)}
    periodes = {v for _, v in trouver_mentions(phrase, motifs_connus()["periode"])}
    permises = {s for (v, p), s in attendues.items() if (not variables or v in variables) and (not periodes or p in periodes)}
    if not permises or trouve.lastgroup in permises:
        return None
    noms = {"modele": "le modèle", "scenario": "le scénario", "methode": "la méthode", "combinaisons": "la combinaison des trois"}
    return f"« {trouve[0]} » n'est pas la source principale ici. Source calculée : {' ou '.join(noms[s] for s in sorted(permises))}."


# ---------------------------------------------------------------- les règles, phrase par phrase

def _directions(phrase: str) -> list[tuple[str, str | None, bool]]:
    """Pour chaque étiquette : (id, sens écrit ou None, verbe collé à l'étiquette). Le sens passe à l'étiquette suivante : « de A puis de B »."""
    resultat, precedent, debut = [], None, 0
    for m in ETIQUETTE.finditer(phrase):
        avant, apres = phrase[debut:m.start()], phrase[m.end():]
        suite = ETIQUETTE.search(apres)
        trouve = _APRES.search(apres[:suite.start()] if suite else apres)
        if trouve is None:
            tous = list(_DIRECTION.finditer(avant))
            trouve = tous[-1] if tous else None
        precedent = trouve.lastgroup if trouve else precedent
        resultat.append((m[1], precedent, bool(_COLLE.search(avant)) or bool(_APRES.search(apres))))
        debut = m.end()
    return resultat


def _controler_sens(phrase: str, faits: Mapping[str, Fait]) -> list[str]:
    messages = []
    if _NEGATION.search(phrase) and ETIQUETTE.search(phrase):
        messages.append("Une négation autour d'un nombre est ambiguë : dis directement ce qui change.")
    for identifiant, direction, colle in _directions(phrase):
        f = faits[identifiant]
        attendu = sens(f)
        if attendu in ("hausse", "baisse"):
            if direction is None:
                messages.append(f"{{{{{identifiant}}}}} : la phrase ne dit pas si c'est une hausse ou une baisse. Écris {mode_emploi(f)}.")
            elif direction != attendu:
                messages.append(f"{{{{{identifiant}}}}} est une {attendu}, la phrase dit une {direction}. Écris {mode_emploi(f)}.")
        elif colle:
            messages.append(f"{{{{{identifiant}}}}} n'est ni une hausse ni une baisse claire. Écris {mode_emploi(f)}.")
    return messages


def _controler_dimension(nom: str, phrase: str, anciennes: list[str], motifs: list, faits: Mapping[str, Fait], libelle) -> list[str]:
    """La zone, le scénario ou la période écrits près d'une étiquette sont-ils ceux du fait ?"""
    etiquettes = [(m.start(), m.end(), m[1]) for m in ETIQUETTE.finditer(phrase)]
    if not etiquettes:
        return []
    mentions, messages = trouver_mentions(phrase, motifs), []
    article = {"zone": "la zone", "scenario": "le scénario", "periode": "la période"}[nom]
    for i, (debut, fin, identifiant) in enumerate(etiquettes):
        vrai = getattr(faits[identifiant], nom)
        if not mentions:                                               # la phrase d'avant, dans le même paragraphe
            possibles = set(anciennes)
        elif len(mentions) == len(etiquettes):                         # « A sous X et B sous Y » : un pour un, dans l'ordre
            possibles = {mentions[i][1]}
        else:                                                          # la plus proche avant, ou la plus proche après
            avant = [v for p, v in mentions if p < debut]
            apres = [v for p, v in mentions if p >= fin]
            possibles = {*avant[-1:], *apres[:1]}
        if not possibles:
            messages.append(f"{{{{{identifiant}}}}} : écris {article} de ce fait, {libelle(vrai)}.")
        elif vrai not in possibles:
            messages.append(f"{{{{{identifiant}}}}} concerne {libelle(vrai)}, pas {' ou '.join(libelle(x) for x in sorted(possibles))}.")
    return messages


def _controler_accord(phrase: str, suivante: str, faits: Mapping[str, Fait]) -> list[str]:
    ici = [faits[m[1]] for m in ETIQUETTE.finditer(phrase)]
    if not ici:
        return []
    texte = f"{phrase} {suivante}" if not ETIQUETTE.search(suivante) else phrase
    messages = []
    fragiles = [f.id for f in ici if f.etiquette == "fragile"]
    moyens = [f.id for f in ici if f.etiquette == "moyen"]
    if fragiles and not DESACCORD_DIT.search(texte):
        messages.append(f"{', '.join(fragiles)} : les modèles ne s'accordent pas. Dis-le dans cette phrase ou la suivante.")
    if (fragiles or moyens) and (m := ACCORD_DIT.search(texte)) and not re.search(r"ne\s+$", texte[:m.start()]) and "ne s'accordent pas" not in texte.lower():
        messages.append(f"{', '.join([*fragiles, *moyens])} : l'accord des modèles n'est pas complet, ne dis pas qu'ils s'accordent.")
    partiels = [f.id for f in ici if f.etiquette == "solide" and len(set(f.accord.split("/"))) > 1]
    if partiels and re.search(r"\btous les modèles\b|\bunanim\w*", texte, re.I):
        messages.append(f"{', '.join(partiels)} : un modèle au moins va dans l'autre sens. Écris « les modèles s'accordent », pas « tous les modèles ».")
    if moyens and not (PLUPART_DITE.search(texte) or DESACCORD_DIT.search(texte)):
        messages.append(f"{', '.join(moyens)} : écris « la plupart des modèles indiquent ».")
    elif moyens and _plupart_mal_placee(phrase, suivante, ici):
        messages.append(f"« La plupart des modèles » concerne seulement {', '.join(moyens)}. Écris une phrase pour chaque scénario, et « La plupart des modèles indiquent ce changement. » "
                        f"juste après {', '.join(moyens)}.")
    return messages


def _plupart_mal_placee(phrase: str, suivante: str, ici: list[Fait]) -> bool:
    """« La plupart des modèles » doit porter sur un fait moyen, pas sur le fait solide cité dans la même phrase."""
    if len({f.etiquette for f in ici}) == 1:
        return False
    if m := PLUPART.search(phrase):
        coupes = [0, *(c.start() for c in AUTRE_PROPOSITION.finditer(phrase)), len(phrase)]
        debut, fin = max(c for c in coupes if c <= m.start()), min(c for c in coupes if c > m.start())
        etiquettes = {f.id: f.etiquette for f in ici}
        vises = [etiquettes[x[1]] for x in ETIQUETTE.finditer(phrase, debut, fin)]
        return bool(vises) and "moyen" not in vises
    return bool(not ETIQUETTE.search(suivante) and PLUPART.search(suivante) and re.search(r"\bce(?:tte)? (?:changement|résultat|évolution|tendance|hausse|baisse)\b", suivante, re.I))


def _controler_desaccord(phrase: str, precedents: list[str], faits: Mapping[str, Fait]) -> str | None:
    """« Les modèles ne s'accordent pas » n'est vrai que s'il y a un fait fragile, dans la phrase ou juste avant."""
    vises = ETIQUETTE.findall(phrase) or precedents
    if not vises or not DESACCORD_AFFIRME.search(phrase) or any(faits[i].etiquette == "fragile" for i in vises):
        return None
    juste = "la plupart des modèles indiquent" if any(faits[i].etiquette == "moyen" for i in vises) else "les modèles s'accordent"
    return f"{', '.join(vises)} : aucun désaccord entre les modèles ici. Écris « {juste} »."


def controler_phrase(phrase: str) -> list[tuple[str, str]]:
    """Les règles qui ne regardent pas les faits."""
    sortie = []
    sans = ETIQUETTE.sub(" ", phrase)
    if re.search(r"\{|\}|\bF\d{2,4}\b", sans):
        sortie.append(("etiquette", "Étiquette mal écrite : utilise exactement la forme {{F007}}."))
    propre = re.sub(r"\{+\s*F?\d*\s*\}+|\bF\d{2,4}\b", " ", phrase)
    if libres := chiffres_libres(propre):
        sortie.append(("chiffre_libre", f"Chiffre interdit : {', '.join(libres)}. Utilise l'étiquette d'un fait, ou supprime-le."))
    if m := CALCUL_EN_MOTS.search(phrase):
        sortie.append(("calcul_en_mots", f"« {m[0].strip()} » est un nombre ou un calcul écrit en mots. Écris « davantage », « moins », ou utilise une étiquette."))
    if m := CERTITUDE.search(phrase):
        sortie.append(("certitude", f"« {m[0].strip()} » présente le futur comme certain. Écris « les simulations indiquent »."))
    elif (futurs := [m[0] for m in FUTUR.finditer(phrase) if m[0].lower() not in _PAS_UN_FUTUR]) and not PRUDENCE.search(phrase) and not INCONNU.search(phrase):
        sortie.append(("certitude", f"« {futurs[0]} » présente le futur comme certain. Écris « les simulations indiquent »."))
    if m := EXAGERATION.search(phrase):
        sortie.append(("exageration", f"« {m[0]} » est trop fort : aucune méthode n'est parfaite."))
    if m := PROBABILITE.search(phrase):
        sortie.append(("probabilite", f"« {m[0].strip()} » : ces résultats ne sont pas des probabilités."))
    return sortie


def controler_texte(sections: Mapping[str, Section], faits: Iterable[Fait], n_modeles: int | None = None) -> list[Erreur]:
    """Toutes les erreurs du brouillon, avec la phrase exacte. Liste vide : le texte peut être relu."""
    connus, erreurs = {f.id: f for f in faits}, []
    motifs, c = motifs_connus(), charger_config()
    libelles = {"zone": lambda z: c["zones"][z]["nom"], "scenario": SCENARIOS.get, "periode": str}
    zones_du_rapport = {f.zone for f in connus.values()}
    seul = any(f.etiquette == "un_seul_modele" for f in connus.values())
    for nom, section in sections.items():
        zone_nommee: list[str] = []                                    # un rapport sur une seule zone : la nommer une fois par section suffit
        for paragraphe in section.paragraphes:
            anciennes: dict[str, list[str]] = {d: [] for d in motifs}
            anciennes["zone"] = list(zone_nommee)
            vus_indicateurs = ""
            precedents: list[str] = []
            suite = phrases(paragraphe)
            for i, phrase in enumerate(suite):
                def noter(regle: str, message: str, phrase: str = phrase) -> None:
                    erreurs.append(Erreur(nom, regle, phrase, message))
                for regle, message in controler_phrase(phrase):
                    noter(regle, message)
                if n_modeles is not None and any(MOTS_NOMBRES[m[1].lower()] != n_modeles for m in NOMBRE_DE_MODELES.finditer(phrase)):
                    noter("nombre_de_modeles", "Le nombre de modèles est faux. Écris « les modèles », sans les compter.")
                if seul and PLUSIEURS_MODELES.search(phrase):
                    noter("accord", "Un seul modèle est utilisé : ne parle pas de plusieurs modèles.")
                if faux := noms_de_zone_faux(phrase):
                    noter("nom_de_zone", f"{', '.join(faux)} : ce nom n'existe pas. Zones du rapport : {', '.join(c['zones'][z]['nom'] for z in c['zones'] if z in zones_du_rapport)}.")
                inconnues = [x for x in ETIQUETTE.findall(phrase) if x not in connus]
                if inconnues:
                    noter("etiquette", f"Étiquettes inconnues : {', '.join(inconnues)}.")
                vus_indicateurs += " " + phrase
                if not inconnues:                                      # sinon, on ne sait pas de quoi parle la phrase
                    for message in _controler_sens(phrase, connus):
                        noter("sens", message)
                    for dimension, liste in motifs.items():
                        for message in _controler_dimension(dimension, phrase, anciennes[dimension], liste, connus, libelles[dimension]):
                            noter("contexte", message)
                    for identifiant in dict.fromkeys(ETIQUETTE.findall(phrase)):
                        code = connus[identifiant].indicateur
                        if not re.search(INDICATEURS[code], vus_indicateurs, re.I):
                            noter("contexte", f"{{{{{identifiant}}}}} mesure : {NOMS[code].lower()}. Nomme cet indicateur.")
                    if not seul:
                        for message in _controler_accord(phrase, suite[i + 1] if i + 1 < len(suite) else "", connus):
                            noter("accord", message)
                        if message := _controler_desaccord(phrase, precedents, connus):
                            noter("accord", message)
                    precedents = ETIQUETTE.findall(phrase) or precedents
                for dimension, liste in motifs.items():
                    if nouvelles := [v for _, v in trouver_mentions(phrase, liste)]:
                        anciennes[dimension] = nouvelles
                        if dimension == "zone" and zones_du_rapport == set(nouvelles):
                            zone_nommee = nouvelles
    return erreurs


# ---------------------------------------------------------------- le rapport complet

def limites_absentes(texte: str, un_seul_modele: bool) -> list[str]:
    """Les phrases obligatoires qui manquent. Les espaces et les retours à la ligne ne comptent pas."""
    plat = " ".join(texte.split())
    return [x for x in (*LIMITES, *([UN_SEUL_MODELE] if un_seul_modele else [])) if x not in plat]

"""Chaque nombre d'un rapport est-il vrai ? Le même contrôle pour tous les systèmes comparés.

Le texte est lu tel qu'un lecteur le voit, sans regarder les étiquettes des faits. Chaque nombre suivi d'une unité
climatique (°C, jours, %, mm) est comparé à evaluation/changements_reference.csv, un calcul fait à part.

    conforme    le nombre est la vraie valeur pour l'indicateur, la zone, la période et le scénario écrits à côté
    ambigu      le nombre est vrai pour un autre scénario, une autre zone ou une autre période de la phrase : inversion, ou phrase peu claire
    absent      le nombre n'est dans aucun résultat de référence, ou le sens (hausse, baisse) est faux

« absent » veut dire « le lecteur ne peut pas le retrouver dans nos calculs », pas toujours « faux ».
"""
from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache

import pandas as pd

from src.agents.contrats import Fait, variable_de
from src.config import RACINE
from src.rapport.controle import ACCORD_DIT, DESACCORD_DIT, INDICATEURS, PLUPART_DITE, directions_dites, motifs_connus, noms_de_zone_faux, phrases, trouver_mentions
from src.rapport.faits import fabriquer_faits

REFERENCE = RACINE / "evaluation" / "changements_reference.csv"
VERDICTS = ("conforme", "ambigu", "absent")
ARRONDI_CSV = 0.006                                      # la référence est gardée avec deux décimales

# Des nombres qui ne sont pas des résultats : années, noms, seuils, définitions, parts de l'incertitude
_PAS_UN_RESULTAT = [re.compile(m, re.I) for m in (
    r"\b(?:ssp|rcp)\s?\d(?:[-.\s]?\d)*(?:\.\d)?", r"\b(?:ERA5|CMIP\d|F\d{3}|TX35)\b", r"\b(?:1[89]|20|21)\d{2}\b(?!\s?(?:mm|jours|°))",
    r"\b(?:au-dessus d(?:e|es)|au-delà d(?:e|es)|plus d(?:e|es)|dépass\w+|supérieure?s? à|le seuil d(?:e|es)|atteign\w+)\s+(?:les\s+)?35\s?(?:°\s?C|degrés)",
    r"\b(?:au moins|plus de|moins de|inférieure?s? à|supérieure?s? à|≥|>|<)\s*1\s?mm", r"\b\d+(?:er|e|ème)s?\b", r"\b\d+\s?km\b",
    r"\b\d+\s+(?:jours|j)\s+(?:consécutifs|de suite|d'affilée)", r"\b\d+(?:[.,]\d+)?\s?(?:%|pour ?cent)\s+d(?:es?|e l'|u)\s*(?:modèles|simulations|incertitude|variance|différences|confiance)",
    r"\b\d+\s+(?:modèles?|simulations?|zones?|régions?|méthodes?|scénarios?|périodes?|ans|années)\b(?:\s+sur\s+\d+)?", r"\b\d+\s+sur\s+\d+\b")]
_NOMBRE = re.compile(r"(?P<signe>(?<![\w\d.,])[+−–-]\s?)?(?P<n>\d+(?:[.,]\d+)?)")
_UNITE = re.compile(r"\s*(?:(?P<C>°\s?C|°(?!\w)|degrés?(?:\s+Celsius)?)|(?P<pc>%|pour ?cent|points de pourcentage)|(?P<jours>jours?\b)|(?P<mm>mm\b|millimètres?))", re.I)
_UNITES = {"C": "°C", "pc": "%", "jours": "jours", "mm": "mm"}
_LIEN = re.compile(r"^\s*(?:et|à|ou|-|–|−|;|,)\s*$", re.I)
_PAR_UNITE = {"°C": ("TXmoy", "TXx"), "jours": ("TX35", "VCJ", "CDD", "R1"), "%": ("PRtot", "RX1"), "mm": ("PRtot", "RX1")}
_DESACCORD_PARTICIPE = re.compile(r"ne s'accordant pas", re.I)
_PRECIS_D_ABORD = ("RX1", "R1", "CDD", "TXx", "TX35", "VCJ", "TXmoy", "PRtot")     # « pluie » est dans « jours de pluie »


@dataclass(frozen=True)
class Nombre:
    texte: str
    valeur: float
    signe: str
    decimales: int
    unite: str
    debut: int
    fin: int

    def vaut(self, x: float) -> bool:
        """Vrai à l'arrondi près : « 2 » accepte 1,5 à 2,5, « 2,0 » accepte 1,95 à 2,05."""
        if (self.signe == "+" and x < -ARRONDI_CSV) or (self.signe == "-" and x > ARRONDI_CSV):
            return False
        return abs(abs(x) - self.valeur) <= 0.5 * 10 ** -self.decimales + ARRONDI_CSV


@dataclass
class Releve:
    """Ce qu'on a trouvé dans un texte."""

    comptes: Counter = field(default_factory=Counter)
    fautes: list[dict] = field(default_factory=list)     # nombre, verdict et phrase, pour relire à la main
    reserves: Counter = field(default_factory=Counter)   # « à dire » : résultats non partagés par tous les modèles ; « dites »
    ordres: Counter = field(default_factory=Counter)     # valeurs ou intervalles écrits : « total », et « compatibles » avec nos intervalles
    noms_faux: list[str] = field(default_factory=list)   # « Casablanca-Trader »

    @property
    def total(self) -> int:
        return sum(self.comptes.values())

    def ajouter(self, autre: Releve) -> Releve:
        return Releve(self.comptes + autre.comptes, [*self.fautes, *autre.fautes], self.reserves + autre.reserves, self.ordres + autre.ordres, [*self.noms_faux, *autre.noms_faux])

    def en_dict(self) -> dict:
        return {"nombres": self.total, **{v: self.comptes[v] for v in VERDICTS}, "reserves_a_dire": self.reserves["à dire"], "reserves_dites": self.reserves["dites"], "valeurs": self.ordres["total"],
                "compatibles": self.ordres["compatibles"], "noms_de_zone_faux": self.noms_faux, "fautes": self.fautes}


# ---------------------------------------------------------------- la référence

def lire_reference() -> pd.DataFrame:
    return pd.read_csv(REFERENCE)


def faits_de_reference(modeles: Sequence[str], methodes: Mapping[str, str]) -> list[Fait]:
    """Tous les changements, recalculés à partir du fichier de référence, sans passer par les agents."""
    return list(_faits_de_reference(tuple(modeles), tuple(sorted(methodes.items()))))


@lru_cache(maxsize=32)
def _faits_de_reference(modeles: tuple[str, ...], methodes: tuple[tuple[str, str], ...]) -> tuple[Fait, ...]:
    choix = dict(methodes)
    t = lire_reference()
    if manquants := set(modeles) - set(t.modele):
        raise ValueError(f"Modèles absents de la référence : {', '.join(sorted(manquants))}.")
    if autres := set(choix.values()) - set(t.methode):
        raise ValueError(f"Méthodes absentes de la référence : {', '.join(sorted(autres))}.")
    t = t[t.modele.isin(modeles) & t.indicateur.map(lambda i: variable_de(i) in choix)]
    valeurs: dict = {}
    for r in t.itertuples():
        valeurs.setdefault((r.indicateur, r.zone, r.periode, r.scenario), {})[r.modele, r.methode] = (float(r.changement), r.unite)
    return tuple(fabriquer_faits(None, {"retenus": [{"modele": m} for m in modeles]}, {v: {"methode": m} for v, m in choix.items()}, valeurs))


# ---------------------------------------------------------------- lire les nombres d'une phrase

def nombres_climatiques(phrase: str) -> list[Nombre]:
    """Les nombres qui ont une unité, la leur ou celle du nombre auquel ils sont liés : « entre 14 et 34 jours »."""
    texte = phrase
    for motif in _PAS_UN_RESULTAT:
        texte = motif.sub(lambda m: " " * len(m[0]), texte)
    bruts = list(_NOMBRE.finditer(texte))
    unites: list[str] = []
    for m in bruts:
        u = _UNITE.match(texte, m.end())
        unites.append(_UNITES[u.lastgroup] if u else "")
    for i in range(len(bruts) - 2, -1, -1):              # l'unité est écrite après le dernier nombre
        if not unites[i] and _LIEN.match(texte[bruts[i].end():bruts[i + 1].start()]):
            unites[i] = unites[i + 1]
    for i in range(1, len(bruts)):                       # « 17 jours (entre 14 et 34) »
        if not unites[i] and unites[i - 1] and _ouvert(texte[:bruts[i].start()]):
            unites[i] = unites[i - 1]
    sortie = []
    for m, unite in zip(bruts, unites, strict=True):
        if unite:
            signe = (m["signe"] or "").strip()
            sortie.append(Nombre(m[0].strip(), float(m["n"].replace(",", ".")), "+" if signe == "+" else "-" if signe else "",
                                 len(re.split("[.,]", m["n"])[1]) if re.search("[.,]", m["n"]) else 0, unite, m.start(), m.end()))
    return sortie


def _ouvert(texte: str) -> bool:
    """Une parenthèse ou un crochet est ouvert, et pas encore refermé."""
    return texte.count("(") + texte.count("[") > texte.count(")") + texte.count("]")


def grouper(phrase: str, nombres: list[Nombre]) -> list[list[Nombre]]:
    """Une valeur et son intervalle forment un groupe. Deux scénarios comparés forment deux groupes."""
    groupes: list[list[Nombre]] = []
    for n in nombres:
        if groupes:
            entre, avant = phrase[groupes[-1][-1].fin:n.debut], phrase[:groupes[-1][-1].debut]
            intervalle = bool(_LIEN.match(re.sub(_UNITE, " ", entre) or " ")) and re.search(r"(?:\bentre|\bde|\bd'|[(\[])\s*$", avant, re.I) is not None and not re.search(r"\bou\b|,", entre)
            enumeration = re.search(r"\bde\s*$", avant, re.I) and re.search(r"\bet\b", entre)              # « de 1,7 et 2,4 °C » : deux valeurs
            depuis = phrase[groupes[-1][0].fin:n.debut]
            if (_ouvert(depuis) and not re.search(r"[)\]]", depuis)) or (intervalle and not enumeration):
                groupes[-1].append(n)
                continue
        groupes.append([n])
    return groupes


# ---------------------------------------------------------------- de quoi parle la phrase ?

def _marquer(phrase: str, groupes: list[list[Nombre]]) -> tuple[str, list[tuple[int, int]]]:
    """Remplace chaque groupe par une marque, pour chercher les mots autour sans être gêné par les nombres."""
    morceaux, positions, curseur, longueur = [], [], 0, 0
    for i, g in enumerate(groupes):
        avant, marque = phrase[curseur:g[0].debut], f"{{{{F{i % 1000:03d}}}}}"
        morceaux += [avant, marque]
        positions.append((longueur + len(avant), longueur + len(avant) + len(marque)))
        longueur += len(avant) + len(marque)
        curseur = g[-1].fin
    return "".join([*morceaux, phrase[curseur:]]), positions


def _proches(mentions: list[tuple[int, str]], positions: list[tuple[int, int]], i: int) -> set[str]:
    """Même règle que le gardien : autant de mentions que de nombres, un pour un ; sinon la plus proche avant ou après."""
    if len(mentions) == len(positions):
        return {mentions[i][1]}
    debut, fin = positions[i]
    return {*[v for p, v in mentions if p < debut][-1:], *[v for p, v in mentions if p >= fin][:1]}


def _indicateurs(phrase: str) -> list[tuple[int, str]]:
    """(position, indicateur). Le nom le plus précis gagne : « jours de pluie » ne compte pas comme « pluie »."""
    trouves, reste = [], phrase
    for code in _PRECIS_D_ABORD:
        for m in list(re.finditer(INDICATEURS[code], reste, re.I)):
            trouves.append((m.start(), code))
            reste = reste[:m.start()] + " " * len(m[0]) + reste[m.end():]
    return sorted(trouves)


# ---------------------------------------------------------------- juger

def _juger_groupe(groupe: list[Nombre], candidats: list[Fait]) -> tuple[int, Fait | None]:
    """(combien de nombres du groupe sont vrais, le fait reconnu)."""
    meilleur, reconnu = 0, None
    centrale = len(groupe) != 2                          # une valeur seule, ou suivie de son intervalle ; deux nombres : un intervalle
    for f in candidats:
        bornes = [x for x in (f.valeur, f.borne_basse, f.borne_haute) if x is not None]
        n = sum(x.vaut(f.valeur) if centrale and i == 0 else any(x.vaut(b) for b in bornes) for i, x in enumerate(groupe))
        if n > meilleur:
            meilleur, reconnu = n, f
    if meilleur < len(groupe) == 2:          # « de 1,7 à 2,6 °C selon les zones » : deux faits différents
        n = sum(any(x.vaut(f.valeur) for f in candidats) for x in groupe)
        if n > meilleur:
            return n, None
    return meilleur, reconnu


def _sens_faux(phrase: str, f: Fait) -> bool:
    dites = directions_dites(phrase)
    return len(dites) == 1 and abs(f.valeur) > 0.5 and dites != {"hausse" if f.valeur > 0 else "baisse"}


def _compatible(groupe: list[Nombre], candidats: list[Fait]) -> bool:
    """L'ordre de grandeur : ce qui est écrit touche-t-il notre intervalle, du 10e au 90e centile ?"""
    bas, haut = min(x.valeur for x in groupe), max(x.valeur for x in groupe)
    for f in candidats:
        if f.borne_basse is None:
            continue
        a, b = sorted((abs(f.borne_basse), abs(f.borne_haute))) if f.borne_basse * f.borne_haute > 0 else (0.0, max(abs(f.borne_basse), abs(f.borne_haute)))
        if bas <= b and haut >= a:
            return True
    return False


def _reserve_dite(f: Fait, k: int, suite: list[str], tout: list[str]) -> bool:
    """Le désaccord des modèles est-il écrit ? Dans la phrase, puis dans la première phrase du paragraphe qui parle d'accord,
    ou plus loin, dans une phrase qui nomme cet indicateur, et cette zone ou aucune."""
    def reserve(texte: str) -> bool:
        return bool(DESACCORD_DIT.search(texte) or _DESACCORD_PARTICIPE.search(texte) or (f.etiquette == "moyen" and PLUPART_DITE.search(texte)))
    def accord(texte: str) -> bool:
        return any(not re.search(r"\bne\b", m[0]) for m in ACCORD_DIT.finditer(texte))
    for p in suite[k:]:
        if reserve(p):
            return True
        if accord(p) and not nombres_climatiques(p):     # « Les modèles s'accordent sur ces changements. » ferme la question
            break
    zones, parle_de = motifs_connus()["zone"], set()
    for p in tout:
        parle_de = {c for _, c in _indicateurs(p)} or parle_de                 # « ce changement » : l'indicateur de la phrase d'avant
        citees = {z for _, z in trouver_mentions(p, zones)}
        if reserve(p) and not accord(p) and not nombres_climatiques(p) and f.indicateur in parle_de and (not citees or f.zone in citees):
            return True
    return False


def controler(sections: Mapping[str, Iterable[str]], faits: Sequence[Fait]) -> Releve:
    """Le relevé de tout un rapport : section → paragraphes, avec les nombres écrits."""
    r, motifs = Releve(), motifs_connus()
    sections = {nom: list(ps) for nom, ps in sections.items()}
    tout = [p for ps in sections.values() for x in ps for p in phrases(x)]
    r.noms_faux = [n for p in tout for n in noms_de_zone_faux(p)]
    for nom, paragraphes in sections.items():
        zone_nommee: set[str] = set()
        for paragraphe in paragraphes:
            anciennes: dict[str, set[str]] = {"zone": set(zone_nommee), "scenario": set(), "periode": set()}
            anciens_indicateurs: set[str] = set()
            suite = phrases(paragraphe)
            for k, phrase in enumerate(suite):
                groupes = grouper(phrase, nombres_climatiques(phrase))
                marquee, positions = _marquer(phrase, groupes)
                mentions = {d: trouver_mentions(marquee, liste) for d, liste in motifs.items()}
                codes = _indicateurs(marquee)
                for i, g in enumerate(groupes):
                    permis = _PAR_UNITE[g[0].unite]
                    ici = [(p, c) for p, c in codes if c in permis]
                    proche = {[c for p, c in ici if p < positions[i][0]][-1]} if any(p < positions[i][0] for p, _ in ici) else {c for _, c in ici[:1]}
                    voulus = proche or (anciens_indicateurs & set(permis)) or set(permis)
                    contexte = {d: _proches(m, positions, i) if m else anciennes[d] for d, m in mentions.items()}
                    memes = [f for f in faits if f.indicateur in permis and f.unite == g[0].unite]
                    larges = {d: {v for _, v in m} | anciennes[d] for d, m in mentions.items()}
                    if "respectivement" in phrase.lower():           # l'ordre est donné par la phrase entière
                        contexte = larges
                    justes = [f for f in memes if f.indicateur in voulus and all(not v or getattr(f, d) in v for d, v in contexte.items())]
                    r.ordres.update({"total": 1, "compatibles": int(_compatible(g, justes))})
                    n, f = _juger_groupe(g, justes)
                    if f is not None and _sens_faux(phrase, f):
                        n = 0
                    verdict = "absent"
                    if n < len(g):                       # vrai ailleurs, mais pas ce que dit la phrase
                        voisins = [x for x in memes if all(not v or getattr(x, d) in v for d, v in larges.items())]
                        if _juger_groupe(g, voisins)[0] == len(g) and not any(_sens_faux(phrase, x) for x in voisins):
                            verdict = "ambigu"
                    r.comptes["conforme"] += n
                    r.comptes[verdict] += len(g) - n
                    if n < len(g):
                        r.fautes.append({"section": nom, "nombre": " ; ".join(f"{x.texte} {x.unite}" for x in g), "verdict": verdict, "phrase": phrase})
                    if f is not None and n and f.etiquette in ("fragile", "moyen"):
                        r.reserves["à dire"] += 1
                        r.reserves["dites"] += _reserve_dite(f, k, suite, tout)
                for d, m in mentions.items():
                    if m:
                        anciennes[d] = {v for _, v in m}
                if len(anciennes["zone"]) == 1:
                    zone_nommee = anciennes["zone"]
                if codes:
                    anciens_indicateurs = {c for _, c in codes}
    return r

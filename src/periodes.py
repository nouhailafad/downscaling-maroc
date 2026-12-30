"""Les périodes étudiées, et les mots qui les désignent. Une seule règle pour la demande, le plan et le contrôle du texte."""
from __future__ import annotations

import re

from src.config import charger_config

# Une année au milieu de la période → les mots qu'on emploie pour en parler. Avec ou sans accents.
_MOTS = {
    2030: r"(?:les |des |ces )?prochaines? ann[eé]es|(?:la )?prochaine d[eé]cennie|(?:la )?d[eé]cennie prochaine|bient[oô]t|(?:futur|avenir|horizon) proche",
    2050: r"milieu (?:du|de) si[eè]cle",
    2100: r"fin (?:du|de) si[eè]cle",
}
_INTERVALLE = re.compile(r"\b(?:entre|de|depuis) (20\d\d|2100) (?:et|[aà]|jusqu'(?:en|[aà])) (20\d\d|2100)\b|(?<![\d-])(20\d\d|2100) ?[-–] ?(20\d\d|2100)(?![\d-])", re.I)
MAX_DANS_LE_TEXTE = 2


def futurs() -> dict[str, tuple[int, int]]:
    """{"2041-2060": (2041, 2060), ...}, de la plus proche à la plus lointaine."""
    return {nom: tuple(bornes) for nom, bornes in charger_config()["periodes"]["futurs"].items()}


def periode_de(annee: int) -> str | None:
    return next((nom for nom, (a, b) in futurs().items() if a <= annee <= b), None)


def mots_des_periodes() -> dict[str, str]:
    """Période → expression. « fin du siècle » désigne la période qui contient 2100."""
    return {nom: motif for annee, motif in _MOTS.items() if (nom := periode_de(annee))}


def expression_sans_periode(texte: str) -> str | None:
    """« bientôt », si aucune période étudiée ne contient les prochaines années."""
    for annee, motif in _MOTS.items():
        if periode_de(annee) is None and (m := re.search(rf"\b(?:{motif})\b", texte, re.I)):
            return m[0]
    return None


def periodes_citees(texte: str) -> list[str]:
    """Les périodes dont parle un texte : par une année, par un intervalle (« entre 2030 et 2080 ») ou par des mots."""
    annees = [int(a) for a in re.findall(r"(?<!\d)(2[01]\d\d)(?!\d)", texte)]
    intervalles = [sorted(int(x) for x in m.groups() if x) for m in _INTERVALLE.finditer(texte)]
    mots = mots_des_periodes()
    return [nom for nom, (a, b) in futurs().items()
            if any(a <= x <= b for x in annees) or any(debut <= b and fin >= a for debut, fin in intervalles)
            or (nom in mots and re.search(rf"\b(?:{mots[nom]})\b", texte, re.I))]


def a_ecrire(periodes: list[str]) -> list[str]:
    """Les périodes citées dans le texte, la plus lointaine d'abord. Au-delà de deux : la fin et le début, le tableau donne le reste."""
    tri = sorted(set(periodes), reverse=True)
    return tri if len(tri) <= MAX_DANS_LE_TEXTE else [tri[0], tri[-1]]


def en_liste(noms: list[str]) -> str:
    return noms[0] if len(noms) == 1 else f"{', '.join(noms[:-1])} et {noms[-1]}"

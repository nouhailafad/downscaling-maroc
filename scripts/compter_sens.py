"""Un texte dit-il « augmente » ou « diminue » quand le signe du changement est incertain ?

python scripts/compter_sens.py               lit evaluation/resultats/experiences_textes.md
python scripts/compter_sens.py autre.md      lit un autre fichier de textes

Le signe est incertain quand l'intervalle contient zéro : « entre −13 et +8 % ». Aucun appel à Gemini.
"""
from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

import _commun  # noqa: F401

from src.config import RACINE

TEXTES = RACINE / "evaluation" / "resultats" / "experiences_textes.md"
_NOMBRE = r"[+−-]?\d+(?:,\d+)?"
_MORCEAU = re.compile(rf"\b(?P<sens>augment\w*|diminu\w*|baiss\w*|hausse)|(?P<neutre>\bchangement|\bchange\b)|"
                      rf"{_NOMBRE} ?(?:°C|jours?|%|mm)? \(entre (?P<bas>{_NOMBRE}) et (?P<haut>{_NOMBRE})", re.I)


def compter(texte: str) -> Counter:
    """Valeurs avec un intervalle, signes incertains, et signes incertains écrits comme une hausse ou une baisse."""
    c = Counter(valeurs=0, incertains=0, affirmes=0)
    for phrase in re.split(r"(?<=[^\W\d]|[%)])\.\s", re.sub(r"[\u00a0\u202f]", " ", texte)):
        sens = False
        for m in _MORCEAU.finditer(phrase):
            if m["sens"] or m["neutre"]:
                sens = bool(m["sens"])
                continue
            bas, haut = (float(m[b].replace("−", "-").replace(",", ".")) for b in ("bas", "haut"))
            incertain = bas < 0 < haut
            c.update(valeurs=1, incertains=incertain, affirmes=incertain and sens)
    return c


def par_systeme(contenu: str) -> dict[str, Counter]:
    """Les textes d'un même système sont réunis : « Agents, série 2, demande 1 » va dans « Agents »."""
    comptes: dict[str, Counter] = {}
    for bloc in re.split(r"^## ", contenu, flags=re.M)[1:]:
        titre, _, texte = bloc.partition("\n")
        if ", demande" in titre:
            comptes.setdefault(re.split(r", (?:série|demande)", titre)[0], Counter(valeurs=0, incertains=0, affirmes=0)).update(compter(texte))
    return comptes


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    chemin = Path(sys.argv[1]) if len(sys.argv) > 1 else TEXTES
    if not chemin.exists():
        print(f"[ERREUR] {chemin} n'existe pas. Lance d'abord : python scripts/experiences.py")
        return 1
    print("Signe incertain écrit comme une hausse ou une baisse")
    for nom, c in par_systeme(chemin.read_text(encoding="utf-8")).items():
        print(f"  {nom:36} {c['affirmes']:3} sur {c['incertains']:3} | valeurs avec un intervalle : {c['valeurs']}")
    print("COMPTE TERMINÉ")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

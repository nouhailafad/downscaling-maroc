"""D'où viennent les différences entre les résultats, et à quel point les croire.

Pour un même changement (un indicateur, une zone, une période), on a 5 modèles × 2 scénarios × 3 méthodes = 30 valeurs.
On partage leur dispersion entre quatre sources : le modèle, le scénario, la méthode, et leurs combinaisons.
Cinq modèles ne sont pas un échantillon au hasard : ces parts décrivent CET ensemble, pas une probabilité.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping

import numpy as np

SOURCES = ("modele", "scenario", "methode", "combinaisons")
NOMS_SOURCES = {"modele": "le modèle", "scenario": "le scénario", "methode": "la méthode de correction", "combinaisons": "les combinaisons des trois"}
NEGLIGEABLE = 1e-9
MARGE_NETTE = 0.10                    # 10 points d'avance : la première source est nettement devant

Cle = tuple[str, str, str, str]        # indicateur, zone, période, scénario
Valeurs = Mapping[Cle, Mapping[tuple[str, str], tuple[float, str]]]


def parts_de_variance(cube: np.ndarray) -> dict[str, float] | None:
    """`cube` : modèle × scénario × méthode. Parts entre 0 et 1, de somme 1. None si toutes les valeurs sont égales.

    La part d'une source est la dispersion de ses moyennes. Exemple : si les moyennes des deux scénarios
    sont très différentes et tout le reste égal, la part « scénario » vaut 1.
    """
    x = np.asarray(cube, dtype=float)
    if x.ndim != 3 or not np.isfinite(x).all():
        raise ValueError("Il faut un tableau modèle × scénario × méthode, sans vide.")
    totale = float(((x - x.mean()) ** 2).mean())
    if totale <= NEGLIGEABLE:
        return None
    parts = {s: float(((x.mean(axis=tuple(a for a in range(3) if a != axe)) - x.mean()) ** 2).mean()) / totale for axe, s in enumerate(SOURCES[:3])}
    return {**parts, "combinaisons": max(0.0, 1.0 - sum(parts.values()))}


def cube(valeurs: Valeurs, indicateur: str, zone: str, periode: str, modeles: list[str], scenarios: list[str], methodes: list[str]) -> np.ndarray:
    return np.array([[[valeurs[indicateur, zone, periode, s][m, k][0] for k in methodes] for s in scenarios] for m in modeles])


def parts_moyennes(valeurs: Valeurs, indicateurs: Iterable[str], zones: Iterable[str], periode: str, modeles: list[str], scenarios: list[str],
                   methodes: list[str]) -> dict[str, float] | None:
    """Moyenne des parts sur les indicateurs et les zones. Une part n'a pas d'unité : on peut mélanger des °C et des jours."""
    zones = list(zones)
    toutes = [p for i in indicateurs for z in zones if (p := parts_de_variance(cube(valeurs, i, z, periode, modeles, scenarios, methodes)))]
    return {s: float(np.mean([p[s] for p in toutes])) for s in SOURCES} if toutes else None


def source_dominante(parts: Mapping[str, float]) -> str:
    return max(SOURCES, key=lambda s: parts[s])


def nettement_devant(parts: Mapping[str, float]) -> bool:
    premiere, deuxieme = sorted(parts.values(), reverse=True)[:2]
    return premiere - deuxieme >= MARGE_NETTE


def en_pourcents(parts: Mapping[str, float]) -> dict[str, int]:
    """Entiers dont la somme fait exactement 100 : le reste va aux plus grandes décimales."""
    bruts = {s: 100 * parts[s] for s in SOURCES}
    bas = {s: int(v) for s, v in bruts.items()}
    for s in sorted(SOURCES, key=lambda s: bas[s] - bruts[s])[:100 - sum(bas.values())]:
        bas[s] += 1
    return bas


def bilan_des_parts(valeurs: Valeurs, variables: Iterable[str], indicateurs: Iterable[str], zones: Iterable[str], periodes: Iterable[str],
                    modeles: list[str], scenarios: list[str]) -> list[dict]:
    """Une ligne par variable et par période. Vide s'il manque un modèle, un scénario ou une méthode pour comparer."""
    from src.agents.contrats import variable_de           # ici, pour éviter un import en boucle
    lignes, zones, indicateurs = [], list(zones), list(indicateurs)
    if len(modeles) < 2 or len(scenarios) < 2:
        return []
    for v in variables:
        siens = [i for i in indicateurs if variable_de(i) == v]
        for p in periodes:
            cles = [(i, z, p, s) for i in siens for z in zones for s in scenarios]
            if not cles or any(c not in valeurs for c in cles):
                continue
            methodes = sorted({k for c in cles for _, k in valeurs[c]})
            methodes = [k for k in methodes if all((m, k) in valeurs[c] for c in cles for m in modeles)]
            if len(methodes) < 2 or not (parts := parts_moyennes(valeurs, siens, zones, p, modeles, scenarios, methodes)):
                continue
            sans = [k for k in methodes if k != "EQM"]
            parts_sans = parts_moyennes(valeurs, siens, zones, p, modeles, scenarios, sans) if "EQM" in methodes and len(sans) > 1 else None
            lignes.append({"variable": v, "periode": p, "methodes": methodes, "parts": parts, "dominante": source_dominante(parts), "nette": nettement_devant(parts),
                           "parts_sans_eqm": parts_sans, "dominante_sans_eqm": source_dominante(parts_sans) if parts_sans else None})
    return lignes

"""La section « Données et méthode » et les références. Écrites par le code : ce texte décrit exactement ce que le programme a fait."""
from __future__ import annotations

from src.agents.etat import Etat
from src.config import charger_config
from src.science.indices import JOURS_CANICULE

NOMS_VARIABLES = {"tasmax": "Température", "pr": "Pluie"}
CITATIONS = {"QDM": "Cannon et al., 2015", "EQM": "Cannon et al., 2015", "BCSD": "Wood et al., 2004"}
REFERENCES = {
    "Cannon": "Cannon A. J., Sobie S. R., Murdock T. Q. (2015). Bias correction of GCM precipitation by quantile mapping: how well do methods preserve changes in quantiles and extremes? "
              "<i>Journal of Climate</i>, 28, 6938-6959.",
    "Eyring": "Eyring V. et al. (2016). Overview of the Coupled Model Intercomparison Project Phase 6 (CMIP6) experimental design and organization. <i>Geoscientific Model Development</i>, 9, 1937-1958.",
    "Hawkins": "Hawkins E., Sutton R. (2009). The potential to narrow uncertainty in regional climate predictions. <i>Bulletin of the American Meteorological Society</i>, 90, 1095-1107.",
    "Hersbach": "Hersbach H. et al. (2020). The ERA5 global reanalysis. <i>Quarterly Journal of the Royal Meteorological Society</i>, 146, 1999-2049.",
    "O'Neill": "O'Neill B. C. et al. (2016). The Scenario Model Intercomparison Project (ScenarioMIP) for CMIP6. <i>Geoscientific Model Development</i>, 9, 3461-3482.",
    "Wood": "Wood A. W., Leung L. R., Sridhar V., Lettenmaier D. P. (2004). Hydrologic implications of dynamical and statistical approaches to downscaling climate model outputs. "
            "<i>Climatic Change</i>, 62, 189-216.",
}
_LETTRES = ("zéro", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit")


def _liste(noms: list[str]) -> str:
    return noms[0] if len(noms) == 1 else f"{', '.join(noms[:-1])} et {noms[-1]}"


def texte_methode(etat: Etat) -> list[str]:
    """Trois paragraphes : les simulations, la correction, la lecture des nombres."""
    c, plan = charger_config(), etat["plan"]
    modeles, zones = [m["modele"] for m in etat["selection"]["retenus"]], [c["zones"][z]["nom"] for z in plan["zones"]]
    a, b = c["periodes"]["passe"]
    noms = _liste([f"{m} ({c['modeles_candidats'][m]['institut']})" for m in modeles])
    seul = len(modeles) == 1
    p1 = (f"Les projections viennent {'d’un modèle climatique mondial' if seul else f'de {_LETTRES[len(modeles)]} modèles climatiques mondiaux'} de l'ensemble CMIP6 (Eyring et al., 2016) : {noms}. "
          "Deux scénarios d'émissions sont utilisés (O'Neill et al., 2016) : SSP2-4.5, avec des émissions moyennes de gaz à effet de serre, et SSP5-8.5, avec des émissions très élevées. "
          "Un scénario est une hypothèse, pas une prévision.")
    methodes = {v: etat["choix_methodes"][v]["methode"] for v in plan["variables"]}
    corrigees = {v: k for v, k in methodes.items() if k in CITATIONS}
    p2 = (f"La maille de ces modèles, de 80 à 250 km, est trop grossière pour une région. Leurs sorties quotidiennes sont donc corrigées sur une grille de 0,25° avec la réanalyse ERA5 "
          f"(Hersbach et al., 2020) comme référence. La correction est apprise sur {a}-{b}, puis appliquée aux périodes futures. ")
    if corrigees:
        p2 += "Plusieurs méthodes ont été comparées sur des années absentes de l'apprentissage. Le tableau 1 donne la méthode retenue pour chaque variable et sa note. "
    if absentes := [NOMS_VARIABLES[v].lower() for v in methodes if v not in corrigees]:
        p2 += f"Aucune correction n'a été acceptée pour la {_liste(absentes)} : le modèle est seulement interpolé. "
    p3 = f"Les résultats sont des moyennes sur {'la zone' if len(zones) == 1 else 'chaque zone'} et sur vingt ans, comparées à {a}-{b}. Le futur est toujours comparé au passé du même modèle. "
    if not seul:
        n = max((len(x["methodes"]) for x in etat.get("incertitude") or []), default=1)
        quoi = f"des {len(modeles) * n} combinaisons de modèles et de méthodes de correction" if n > 1 else "des modèles"
        p3 += (f"La valeur donnée est la médiane des modèles. L'intervalle va du 10e au 90e centile {quoi}. Un changement est dit solide si au moins 80 % des modèles ont le même sens "
               "et si l'intervalle ne contient pas zéro. ")
    if "VCJ" in plan["indicateurs"]:
        p3 += f"Une vague de chaleur est une série d'au moins {JOURS_CANICULE} jours, chacun plus chaud que 90 % des jours de mai à septembre de la période {a}-{b}. "
    if "CDD" in plan["indicateurs"]:
        p3 += "Un jour sec reçoit moins de 1 mm de pluie. "
    return [p1.strip(), p2.strip(), p3.strip()]


def references(etat: Etat) -> list[str]:
    """Seulement les travaux cités dans ce rapport."""
    methodes = {etat["choix_methodes"][v]["methode"] for v in etat["plan"]["variables"]}
    cles = {"Eyring", "Hersbach", "O'Neill", *({"Hawkins"} if etat.get("incertitude") else set()), *(CITATIONS[k].split()[0] for k in methodes if k in CITATIONS)}
    return [REFERENCES[k] for k in sorted(cles)]

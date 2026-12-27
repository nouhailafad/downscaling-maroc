"""Le Downscaler : choisir une méthode de correction par variable, en lisant les scores, et l'expliquer.

Le code calcule les scores et applique les barrières. Le modèle de langage lit le tableau et décide.
Si aucune méthode ne passe, il choisit UN réglage à essayer ; le Superviseur compte les essais.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

import pandas as pd
import yaml

from src.agents.collecteur import fichiers_absents
from src.agents.contrats import ChoixMethode, reglages_permis
from src.agents.controles import nombres_absents, nombres_du_texte
from src.agents.etat import Etat
from src.config import charger_config
from src.llm.client import ERREURS_LLM
from src.llm.prompts import remplir, systeme
from src.science.choix import EGALITE, choisir_par_regle, methodes_acceptees
from src.science.validation import REFERENCE, barrieres, lignes_affichables, tableau_scores, valider

if TYPE_CHECKING:
    from src.agents.superviseur import Services

UNITES_SIGNAL = {"tasmax": "°C", "pr": "points de pourcentage"}
TOLERANCE_SCORE = 0.01
ESSAIS_LLM = 2                                          # une proposition, puis une correction


# ---------------------------------------------------------------- les scores

def lire_reglage(reglage: str | None) -> dict | None:
    """« n_quantiles=30 » → {"n_quantiles": 30}."""
    if reglage is None:
        return None
    nom, valeur = reglage.split("=", 1)
    return {nom: yaml.safe_load(valeur)}


def modeles_en_panne(modeles: list[str], variable: str, reglages: dict | None) -> list[str]:
    """Après une erreur : quels modèles ne peuvent pas être calculés ? Ce qui est déjà en cache n'est pas refait."""
    en_panne = []
    for m in modeles:
        try:
            if fichiers_absents(m):
                raise FileNotFoundError(m)
            valider(m, variable, "QDM", reglages)
        except MemoryError:
            raise                                        # c'est l'ordinateur qui manque de mémoire, pas le modèle
        except Exception:
            en_panne.append(m)
    return en_panne


# ---------------------------------------------------------------- le contrôle du sens

def dominee(methode: str, t: pd.DataFrame) -> str | None:
    """Une autre méthode acceptée est-elle nettement meilleure ET aussi fidèle au changement futur ?"""
    lignes = t.set_index("methode")
    c = lignes.loc[methode]
    for m in methodes_acceptees(t):
        a = lignes.loc[m]
        if m != methode and a["global"] > c["global"] + EGALITE and a.ecart_signal <= c.ecart_signal:
            return m
    return None


def controler_choix(choix: ChoixMethode, t: pd.DataFrame, variable: str, essayes: list[str], n_modeles: int = 1) -> list[str]:
    """Toutes les erreurs d'un coup, pour une seule demande de correction."""
    lignes, bonnes, erreurs = t.set_index("methode"), methodes_acceptees(t), []
    if choix.variable != variable:
        erreurs.append(f"variable : {choix.variable} au lieu de {variable}.")
    if choix.methode not in lignes.index:
        return [*erreurs, f"{choix.methode} n'est pas dans le tableau. Possibles : {', '.join(lignes.index)}."]
    if bonnes:
        if choix.action == "reessayer":
            erreurs.append(f"action : {', '.join(bonnes)} passe toutes les barrières, mets « choisir ».")
        elif choix.methode not in bonnes:
            erreurs.append(f"{choix.methode} ne peut pas être choisie : {lignes.barrieres[choix.methode]}. Acceptées : {', '.join(bonnes)}.")
        elif autre := dominee(choix.methode, t):
            erreurs.append(f"{choix.methode} : {autre} a un meilleur score global et ne déforme pas plus le changement futur.")
    elif choix.action == "choisir":
        erreurs.append("action : aucune méthode ne passe les barrières, mets « reessayer » avec un réglage.")
    elif choix.reglage in essayes:
        erreurs.append(f"reglage : {choix.reglage} a déjà été essayé. Restants : {', '.join(r for r in reglages_permis() if r not in essayes)}.")
    vrai = lignes.loc[choix.methode]
    for nom, cite in (("global", choix.scores_cites.global_), ("ecart_signal", choix.scores_cites.ecart_signal)):
        if abs(cite - vrai[nom]) > TOLERANCE_SCORE:
            erreurs.append(f"scores_cites.{nom} : {cite} au lieu de {vrai[nom]:.2f} pour {choix.methode}.")
    connus = _nombres_connus(t, variable, n_modeles)
    textes = {"raison": choix.raison, "reserve": choix.reserve, **{f"methodes_ecartees, {m.methode}": m.raison for m in choix.methodes_ecartees}}
    noms = [*charger_config()["modeles_candidats"], *charger_config()["indicateurs_par_variable"][variable], *reglages_permis(), "ERA5"]
    for champ, texte in textes.items():
        if faux := nombres_absents(texte, connus, noms):
            erreurs.append(f"{champ} : {', '.join(faux)} n'est pas dans le tableau. Ne calcule rien toi-même.")
    return erreurs


def _nombres_connus(t: pd.DataFrame, variable: str, n_modeles: int) -> list[float]:
    colonnes = ["biais", "distribution", "extremes", "global", "ecart_signal"]
    valeurs = [abs(float(v)) for c in colonnes if c in t for v in t[c]]
    seuils = [float(v) for v in charger_config()["validation"]["seuils"][variable].values()]
    return [*valeurs, *(abs(float(d["ecart_signal"])) for d in t.attrs.get("detail", [])), *seuils, EGALITE, 0, 1, 4, n_modeles,
            *(n for b in t.barrieres for n in nombres_du_texte(b))]


# ---------------------------------------------------------------- l'agent

def tableau_pour_llm(t: pd.DataFrame) -> str:
    """Une ligne par méthode. Le pire modèle est montré : une moyenne peut cacher un mauvais cas."""
    detail = pd.DataFrame(t.attrs.get("detail", []))
    lignes = ["methode | competence_biais | competence_distribution | competence_extremes | competence_globale | ecart_signal | "
              "pire modele pour le signal | barrieres"]
    for r in t.to_dict("records"):
        pire = "-"
        if len(detail) and r["methode"] != REFERENCE:
            d = detail[detail.methode == r["methode"]]
            p = d.loc[d.ecart_signal.idxmax()]
            pire = f"{p.modele} : {p.ecart_signal:.2f}"
        nombres = " | ".join(f"{r[c] + 0.0:.2f}" for c in ("biais", "distribution", "extremes", "global", "ecart_signal"))
        lignes.append(f"{r['methode']} | {nombres} | {pire} | {r['barrieres']}")
    return "\n".join(lignes)


def demander_choix(services: Services, t: pd.DataFrame, variable: str, n_modeles: int, essayes: list[str]) -> ChoixMethode | None:
    """La décision du modèle de langage, si elle passe tous les contrôles. Sinon None."""
    seuils = ", ".join(f"{k} = {v}" for k, v in charger_config()["validation"]["seuils"][variable].items())
    demande = remplir("downscaler_utilisateur", variable=variable, unite=UNITES_SIGNAL[variable], seuils=seuils, n_modeles=n_modeles,
                      tableau_scores=tableau_pour_llm(t), reglages=", ".join(r for r in reglages_permis() if r not in essayes) or "aucun",
                      essais=", ".join(essayes) or "aucun")
    message = demande
    for _ in range(ESSAIS_LLM):
        choix = services.client.appeler("downscaler", systeme("downscaler"), message, ChoixMethode)
        erreurs = controler_choix(choix, t, variable, essayes, n_modeles)
        if not erreurs:
            return choix
        services.journal.ecrire("downscaler", "boucle", f"{variable} : décision refusée par le code", erreurs)
        message = demande + "\n\nTa décision précédente a été refusée par le code :\n" + "\n".join(f"- {e}" for e in erreurs)
    return None


def decider(services: Services, t: pd.DataFrame, variable: str, n_modeles: int, essayes: list[str]) -> tuple[ChoixMethode | None, str | None, list[str]]:
    """(méthode choisie, réglage à essayer, alertes). L'un des deux premiers est None ; les deux si rien ne marche plus."""
    accepte = bool(methodes_acceptees(t))
    restants = [r for r in reglages_permis() if r not in essayes]
    if not accepte and (not restants or len(essayes) >= charger_config()["limites"]["essais_methode"]):
        return None, None, []
    choix, alertes = None, []
    if services.client is not None:
        try:
            choix = demander_choix(services, t, variable, n_modeles, essayes)
            if choix is None:
                alertes.append(f"{variable} : règle par défaut, la décision du modèle de langage a été refusée deux fois.")
        except ERREURS_LLM as e:
            alertes.append(f"{variable} : règle par défaut, sans modèle de langage ({e.raison}).")
    if accepte:
        return choix or choisir_par_regle(t, variable), None, alertes
    return None, choix.reglage if choix else restants[0], alertes


def point_faible(t: pd.DataFrame, methode: str) -> str:
    """La compétence la plus basse, trouvée par le code : un modèle de langage s'y est trompé avec de vrais nombres."""
    ligne = t.set_index("methode").loc[methode]
    noms = {"biais": "le biais moyen", "distribution": "la distribution des valeurs", "extremes": "les extrêmes"}
    pire = min(noms, key=lambda c: ligne[c])
    return f"Point le moins bien corrigé par {methode} : {noms[pire]}, compétence {f'{ligne[pire]:.2f}'.replace('.', ',')}."


def _alertes_par_modele(t: pd.DataFrame, methode: str, variable: str) -> list[str]:
    """La barrière porte sur la moyenne. On dit si la méthode échoue pour un modèle pris seul."""
    faibles = [f"{d['modele']} ({' ; '.join(b)})" for d in t.attrs.get("detail", [])
               if d["methode"] == methode and (b := barrieres(d, variable))]
    return [f"{variable}, {methode} : acceptée en moyenne, mais pas pour {', '.join(faibles)}."] if faibles else []


def _alerte_autre_methode(t: pd.DataFrame, methode: str, variable: str) -> list[str]:
    """Une autre méthode que celle du calcul complet change les nombres : le lecteur doit le savoir."""
    habituelle = charger_config()["methodes_du_calcul_complet"][variable]
    if methode == habituelle:
        return []
    lignes, nom = t.set_index("methode"), {"tasmax": "Température", "pr": "Pluie"}[variable]
    if habituelle not in lignes.index:
        cause = "absente de la comparaison"
    elif (b := lignes.barrieres[habituelle]) != "OK":
        cause = f"refusée ({b})"
    else:
        cause = "écartée"
    return [f"{nom} : méthode {habituelle} {cause}. {methode} est utilisée à la place, les nombres peuvent différer des autres rapports."]


def corriger(etat: Etat, services: Services) -> dict:
    """Le nœud Downscaler. Une variable sans méthode reste absente de `choix_methodes` : le Superviseur décide de la suite."""
    modeles = [m["modele"] for m in etat["selection"]["retenus"]]
    choix, scores = dict(etat.get("choix_methodes") or {}), dict(etat.get("scores") or {})
    essayes = {v: list(r) for v, r in (etat.get("reglages_essayes") or {}).items()}
    alertes: list[str] = []
    for variable in etat["plan"]["variables"]:
        if variable in choix:
            continue
        deja = essayes.get(variable, [])
        reglages = lire_reglage(deja[-1] if deja else None)
        try:
            t = tableau_scores(variable, modeles, reglages=reglages)
        except MemoryError:
            raise
        except Exception as e:
            en_panne = modeles_en_panne(modeles, variable, reglages)
            if not en_panne or (len(en_panne) == len(modeles) and not any(fichiers_absents(m) for m in modeles)):
                raise                                    # le problème ne vient pas d'un modèle précis
            return {"modeles_casses": en_panne, "choix_methodes": choix, "reglages_essayes": essayes,
                    "alertes": [*alertes, f"Calcul impossible pour {', '.join(en_panne)} : {type(e).__name__}."]}
        scores[variable] = lignes_affichables(t)
        alertes += t.attrs["alertes"]
        decision, a_essayer, nouvelles = decider(services, t, variable, len(modeles), deja)
        alertes += nouvelles
        if decision is not None:
            retenu = deja[-1] if deja and decision.methode != "BCSD" else None       # BCSD n'utilise pas ces réglages
            decision = decision.model_copy(update={"reglage": retenu, "reserve": decision.reserve if decision.methode == REFERENCE else point_faible(t, decision.methode)})
            choix[variable] = decision.model_dump(by_alias=True)
            services.journal.ecrire("downscaler", "decision", f"{variable} : {decision.methode}", decision.raison)
            alertes += [*_alerte_autre_methode(t, decision.methode, variable), *_alertes_par_modele(t, decision.methode, variable)]
        elif a_essayer is not None:
            essayes[variable] = [*deja, a_essayer]
            services.journal.ecrire("downscaler", "decision", f"{variable} : aucune méthode acceptée", f"réglage à essayer : {a_essayer}")
    return {"choix_methodes": choix, "scores": scores, "reglages_essayes": essayes, "alertes": alertes}

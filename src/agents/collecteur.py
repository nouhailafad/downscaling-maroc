"""Le Collecteur : choisir 5 modèles mondiaux réalistes ET différents, et remplacer un modèle cassé.

Le modèle de langage propose et explique. Le code vérifie chaque règle et chaque nombre cité.
Une proposition refusée est renvoyée une fois avec ses erreurs ; ensuite, la règle par défaut décide.
"""
from __future__ import annotations

import datetime
import json
import re
from itertools import combinations
from typing import TYPE_CHECKING

import pandas as pd

from src.agents import regles
from src.agents.contrats import SelectionModeles
from src.agents.controles import TOLERANCE, nombres_absents, nombres_du_texte
from src.agents.demandes import simplifier
from src.agents.etat import MODELES_MINIMUM, Etat
from src.config import RACINE, charger_config, mode_demo
from src.donnees.manifeste import lire_manifeste
from src.donnees.notation import COLONNES_COLLECTEUR, lire_notation
from src.donnees.preparation import chemin_prepare
from src.llm.client import ERREURS_LLM
from src.llm.prompts import remplir, systeme

if TYPE_CHECKING:
    from src.agents.superviseur import Services

SENSIBILITE_FAIBLE, SENSIBILITE_FORTE = 2.7, 4.0        # « moins de 2,7 » et « plus de 4 »
SELECTION_FINALE = RACINE / "evaluation" / "selection_finale.json"
ESSAIS_LLM = 2                                          # une proposition, puis une correction


# ---------------------------------------------------------------- les candidats

def _periodes() -> list[tuple[str, int, int]]:
    c = charger_config()["periodes"]
    return [("historical", *c["passe"]), *((s, a, b) for s in charger_config()["scenarios"] for a, b in c["futurs"].values())]


def fichiers_absents(modele: str) -> list[dict]:
    """Séries préparées qui manquent sur le disque, écrites comme une demande d'extraction pour Colab. En démonstration, leurs résultats suffisent."""
    if mode_demo():
        return []
    return [{"modele": modele, "variable": v, "experience": e, "debut": a, "fin": b}
            for v in charger_config()["variables"] for e, a, b in _periodes() if not chemin_prepare(modele, v, e, a, b).exists()]


def lire_candidats(casses: list[str] | None = None) -> pd.DataFrame:
    """Le tableau des 8 candidats, avec l'état réel du disque et les modèles cassés pendant l'exécution."""
    t = lire_notation()[[*COLONNES_COLLECTEUR, "raisons"]].copy()
    manifeste = lire_manifeste()
    exploitable = manifeste.set_index(["source", "variable", "experience", "debut", "fin"]).exploitable
    for i, r in t.iterrows():
        absents = fichiers_absents(r.modele)
        if r.modele in (casses or []):
            t.loc[i, ["statut", "raisons"]] = ["casse", "cassé pendant cette exécution"]
        elif r.statut != "casse" and absents:
            # un fichier refusé au contrôle n'est pas préparé : il est « cassé », pas « absent »
            refuse = any(not exploitable.get(tuple([r.modele, *list(a.values())[1:]]), True) for a in absents) and r.statut != "absent"
            t.loc[i, ["statut", "raisons"]] = ["casse", _pourquoi_refuse(manifeste, r.modele)] if refuse else ["absent", _compter_absents(len(absents))]
        elif pd.isna(r.score_global):
            t.loc[i, "statut"] = "absent"
    return t


def _compter_absents(n: int) -> str:
    return "un fichier de données manque" if n == 1 else f"{n} fichiers de données manquent"


def _pourquoi_refuse(manifeste: pd.DataFrame, modele: str) -> str:
    """La raison du contrôle qualité, telle quelle : c'est elle que le lecteur du rapport doit voir."""
    refuses = manifeste[(manifeste.source == modele) & ~manifeste.exploitable]
    return f"fichier refusé au contrôle, {refuses.iloc[0].raisons}" if len(refuses) else "fichier refusé au contrôle"


def utilisables(t: pd.DataFrame, nombre: int) -> list[str]:
    """Modèles « ok ». Les « suspect » complètent seulement si les « ok » ne suffisent plus."""
    ok, suspects = list(t[t.statut == "ok"].modele), list(t[t.statut == "suspect"].modele)
    return ok if len(ok) >= nombre else [*ok, *suspects]


# ---------------------------------------------------------------- les règles métier

def regles_non_respectees(modeles: list[str], t: pd.DataFrame) -> list[str]:
    """Vide : le groupe est accepté. Les messages sont renvoyés tels quels au modèle de langage."""
    g, erreurs = t[t.modele.isin(modeles)], []
    doubles = g[g.institut.duplicated(keep=False)]
    if len(doubles):
        erreurs.append(f"Deux modèles du même institut : {', '.join(doubles.modele)}.")
    if len(modeles) > 1:
        if not (g.sensibilite < SENSIBILITE_FAIBLE).any():
            erreurs.append(f"Aucun modèle de sensibilité inférieure à 2,7. Candidats : {_noms(t[t.sensibilite < SENSIBILITE_FAIBLE])}.")
        if not (g.sensibilite > SENSIBILITE_FORTE).any():
            erreurs.append(f"Aucun modèle de sensibilité supérieure à 4. Candidats : {_noms(t[t.sensibilite > SENSIBILITE_FORTE])}.")
    derniers = g[(g.rang_tasmax == t.rang_tasmax.max()) & (g.rang_pr == t.rang_pr.max())]
    if len(derniers):
        erreurs.append(f"{', '.join(derniers.modele)} : dernier sur tasmax et sur pr, interdit.")
    return erreurs


def _fr(x: float, decimales: int) -> str:
    return f"{x:.{decimales}f}".replace(".", ",")


def _noms(t: pd.DataFrame) -> str:
    return ", ".join(f"{r.modele} ({r.statut})" for r in t.itertuples()) or "aucun"


def nombres_inventes(texte: str, t: pd.DataFrame) -> list[str]:
    """Nombres d'une raison qui ne sont nulle part dans le tableau des candidats."""
    vrais = [*t.score_global.dropna(), *t.sensibilite, SENSIBILITE_FAIBLE, SENSIBILITE_FORTE, *range(len(t) + 1),
             *(n for r in t.raisons for n in nombres_du_texte(r))]
    return nombres_absents(texte, vrais, t.modele)


def affirmations_fausses(modele: str, raison: str, groupe: list[str], t: pd.DataFrame) -> list[str]:
    """« Le seul modèle peu sensible », « le plus sensible », « le meilleur score » : est-ce vrai dans le groupe ?

    Seules ces tournures, simples et fréquentes, sont contrôlées. Le reste du texte est lu par l'humain.
    """
    texte, g = simplifier(raison), t[t.modele.isin([*groupe, modele])].set_index("modele")
    fautes = []
    for camp, mots, membres in (
            ("peu sensible", r"inferieure|faibles?|basse|peu sensibles?", list(g[g.sensibilite < SENSIBILITE_FAIBLE].index)),
            ("très sensible", r"superieure|elevee|fortes?|tres sensibles?", list(g[g.sensibilite > SENSIBILITE_FORTE].index))):
        if re.search(rf"\b(?:seule?|unique)\b(?:(?!\bscore\b).)*\b(?:{mots})\b", texte) and membres != [modele]:
            fautes.append(f"{modele} n'est pas le seul modèle {camp} du groupe : {', '.join(membres) or 'aucun'}.")
    for motif, colonne, extreme, nom in ((r"\ble plus sensible\b", "sensibilite", "idxmax", "le plus sensible"),
                                         (r"\ble moins sensible\b", "sensibilite", "idxmin", "le moins sensible"),
                                         (r"\b(?:le meilleur|meilleur) score\b", "score_global", "idxmax", "le meilleur score")):
        if re.search(motif, texte) and (vrai := getattr(g[colonne], extreme)()) != modele:
            fautes.append(f"{modele} : « {nom} » est faux, c'est {vrai}.")
    institut = t.set_index("modele").institut
    if re.search(r"\bmeme institut\b|\bpar institut\b|\bdeja representee?\b", texte) and (institut == institut[modele]).sum() == 1:
        fautes.append(f"{modele} : aucun autre candidat ne vient du même institut, ce n'est pas la raison.")
    return fautes


def controler_selection(s: SelectionModeles, t: pd.DataFrame, nombre: int) -> list[str]:
    """Contrôle du SENS. Toutes les erreurs d'un coup, pour une seule demande de correction."""
    bons, vrai = utilisables(t, nombre), t.set_index("modele")
    noms, erreurs = [m.modele for m in s.retenus], []
    if len(noms) != nombre:
        erreurs.append(f"retenus : {len(noms)} modèles au lieu de {nombre}.")
    for m in noms:
        if m not in bons:
            erreurs.append(f"{m} : statut « {vrai.statut[m]} », il ne peut pas être retenu.")
    erreurs += regles_non_respectees(noms, t)
    for m in s.retenus:
        if abs(m.score_cite - vrai.score_global[m.modele]) > TOLERANCE:
            erreurs.append(f"{m.modele} : score_cite {m.score_cite} au lieu de {vrai.score_global[m.modele]:.2f}.")
    for m in s.remplacants:
        if vrai.statut[m.modele] not in ("ok", "suspect"):
            erreurs.append(f"{m.modele} : statut « {vrai.statut[m.modele]} », il ne peut pas être remplaçant.")
    possibles = min(charger_config()["nombre_remplacants"], int(t.statut.isin(["ok", "suspect"]).sum()) - nombre)
    if len(s.remplacants) != possibles:
        erreurs.append(f"remplacants : {len(s.remplacants)} au lieu de {possibles}.")
    for m in (*s.retenus, *s.remplacants, *s.ecartes):
        if faux := nombres_inventes(m.raison, t):
            erreurs.append(f"{m.modele} : la raison cite {', '.join(faux)}, absent du tableau.")
    for m in (*s.retenus, *s.remplacants, *s.ecartes):
        erreurs += affirmations_fausses(m.modele, m.raison, noms, t)
    return erreurs


# ---------------------------------------------------------------- la règle par défaut

def choisir_par_regle(t: pd.DataFrame, nombre: int) -> tuple[SelectionModeles, list[str]]:
    """Meilleurs scores qui respectent les règles, parmi toutes les combinaisons. Renvoie (sélection, alertes)."""
    vrai, bons = t.set_index("modele"), utilisables(t, nombre)
    groupes = [list(g) for g in combinations(bons, min(nombre, len(bons)))]
    valides = [g for g in groupes if not regles_non_respectees(g, t)]
    alertes = []
    if not valides:                                     # la diversité est impossible : on le dit, on ne le cache pas
        fautes = min((regles_non_respectees(g, t) for g in groupes), key=len)
        alertes.append(f"Aucun groupe de modèles ne respecte toutes les règles. {' '.join(fautes)}")
        valides = [g for g in groupes if len(regles_non_respectees(g, t)) == len(fautes)]
    retenus = max(valides, key=lambda g: vrai.score_global[g].sum())
    retenus.sort(key=lambda m: -vrai.score_global[m])
    reste = t[~t.modele.isin(retenus) & t.statut.isin(["ok", "suspect"])]
    remplacants = list(reste.sort_values("score_global", ascending=False).modele[:charger_config()["nombre_remplacants"]])

    def raison(m: str) -> str:
        r = vrai.loc[m]
        return f"Score {_fr(r.score_global, 2)}, sensibilité {_fr(r.sensibilite, 1)}."
    s = SelectionModeles(
        retenus=[{"modele": m, "score_cite": round(float(vrai.score_global[m]), 2), "raison": raison(m)} for m in retenus],
        remplacants=[{"modele": m, "raison": raison(m)} for m in remplacants],
        ecartes=[{"modele": m, "raison": _pourquoi_ecarte(vrai.loc[m])} for m in t.modele if m not in (*retenus, *remplacants)],
        reserve="Un bon score sur le passé ne prouve pas un bon futur.")
    return s, alertes


def _pourquoi_ecarte(r: pd.Series) -> str:
    if r.statut in regles.INTERDITS:
        return f"Statut « {r.statut} » : {str(r.raisons).split(' | ')[0]}"
    return "Score plus faible, ou diversité déjà assurée."


# ---------------------------------------------------------------- l'agent

def tableau_pour_llm(t: pd.DataFrame) -> str:
    """Deux décimales suffisent, et le problème d'un modèle refusé est écrit : l'agent peut l'expliquer."""
    lignes = [f"{r.modele} | {r.institut} | {r.statut} | {'' if pd.isna(r.score_global) else f'{r.score_global:.2f}'} | "
              f"{r.rang_tasmax} | {r.rang_pr} | {r.sensibilite} | {str(r.raisons).split(' | ')[0] or 'aucun'}" for r in t.itertuples()]
    return "\n".join(lignes)


def demander_selection(services: Services, t: pd.DataFrame, nombre: int, casses: list[str]) -> SelectionModeles | None:
    """La proposition du modèle de langage, si elle passe tous les contrôles. Sinon None."""
    exclus, erreurs = ", ".join([*t[t.statut.isin(regles.INTERDITS)].modele]) or "aucun", []
    remplacants = min(charger_config()["nombre_remplacants"], int(t.statut.isin(["ok", "suspect"]).sum()) - nombre)
    for _ in range(ESSAIS_LLM):
        s = services.client.appeler(
            "collecteur", systeme("collecteur", nombre=nombre, nombre_remplacants=remplacants),
            remplir("collecteur_utilisateur", tableau_candidats=tableau_pour_llm(t), modeles_exclus=exclus,
                    erreur_precedente="\n".join(f"- {e}" for e in erreurs) or "aucun"), SelectionModeles)
        erreurs = controler_selection(s, t, nombre)
        if not erreurs:
            return s
        services.journal.ecrire("collecteur", "boucle", "sélection refusée par le code", erreurs)
    return None


def _completer(s: SelectionModeles, t: pd.DataFrame) -> dict:
    """Chaque candidat a une place. Un modèle oublié par l'agent est rangé dans les écartés."""
    d = s.model_dump()
    cites = {m["modele"] for liste in ("retenus", "remplacants", "ecartes") for m in d[liste]}
    d["ecartes"] += [{"modele": r.modele, "raison": f"{_pourquoi_ecarte(r)} (ajouté par le code)"}
                     for _, r in t.iterrows() if r.modele not in cites]
    return d


def remplacer(selection: dict, t: pd.DataFrame, casses: list[str]) -> tuple[dict, list[str]]:
    """Met un remplaçant à la place d'un modèle cassé. L'ordre choisi par l'agent est respecté, sauf si la diversité se perd."""
    vrai, alertes = t.set_index("modele"), []
    s = {c: list(v) if isinstance(v, list) else v for c, v in selection.items()}
    for casse in [m["modele"] for m in s["retenus"] if m["modele"] in casses]:
        s["retenus"] = [m for m in s["retenus"] if m["modele"] != casse]
        s["ecartes"].append({"modele": casse, "raison": "cassé pendant l'exécution"})
        gardes = [m["modele"] for m in s["retenus"]]
        possibles = [m for m in s["remplacants"] if vrai.statut[m["modele"]] in ("ok", "suspect")]
        if not possibles:
            alertes.append(f"{casse} est cassé et il n'y a plus de remplaçant : {len(gardes)} modèles restent.")
            continue
        choisi = min(possibles, key=lambda m: len(regles_non_respectees([*gardes, m["modele"]], t)))      # à égalité : le premier
        nom = choisi["modele"]
        s["remplacants"] = [m for m in s["remplacants"] if m["modele"] != nom]
        s["retenus"].append({"modele": nom, "score_cite": round(float(vrai.score_global[nom]), 2), "raison": f"Remplace {casse}. {choisi['raison']}"})
        alertes.append(f"Modèle remplacé : {casse} → {nom}. Raison : {str(vrai.raisons[casse]).split(' | ')[0] or 'calcul impossible'}.")
        if vrai.statut[nom] == "suspect":
            alertes.append(f"{nom} est « suspect » : {str(vrai.raisons[nom]).split(' | ')[0]}.")
    if perdues := regles_non_respectees([m["modele"] for m in s["retenus"]], t):
        alertes.append(f"Après remplacement, le groupe est moins varié. {' '.join(perdues)}")
    return s, alertes


def _demander_extraction(t: pd.DataFrame, services: Services) -> dict:
    """Écrit la liste des fichiers à extraire dans Colab. Renvoie la mise à jour de l'état, vide si rien ne manque."""
    manquants = [f for m in t[t.statut == "absent"].modele for f in fichiers_absents(m)]
    if not manquants:
        return {}
    chemin = services.journal.chemin.parent / "demande_extraction.json"
    chemin.write_text(json.dumps({"description": "Fichiers manquants, listes par le Collecteur.", "extractions": manquants},
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    return {"chemins": {"demande_extraction": chemin.name},
            "alertes": [f"{_compter_absents(len(manquants)).capitalize()}. Liste pour Colab : demande_extraction.json, dans le dossier de l'exécution."]}


# ---------------------------------------------------------------- le choix gelé

def geler_selection(selection: dict, origine: str) -> None:
    """Enregistre le choix final, une fois. Sans cela, une petite différence dans la réponse du modèle de langage changerait les résultats."""
    contenu = {"date": f"{datetime.date.today():%Y-%m-%d}", "origine": origine, "selection": selection}
    SELECTION_FINALE.write_text(json.dumps(contenu, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def selection_gelee() -> dict | None:
    """Le choix enregistré, ou None. Un fichier abîmé est une erreur : on ne choisit pas autre chose en silence."""
    if not SELECTION_FINALE.exists():
        return None
    d = json.loads(SELECTION_FINALE.read_text(encoding="utf-8"))
    d["selection"] = SelectionModeles.model_validate(d["selection"]).model_dump()
    return d


def _reprendre_choix_gele(t: pd.DataFrame, rechoisir: bool) -> tuple[dict, list[str]] | None:
    """La sélection finale, avec un remplacement si un de ses modèles n'est plus utilisable."""
    if rechoisir or (gelee := selection_gelee()) is None:
        return None
    s = gelee["selection"]
    perdus = [m["modele"] for m in s["retenus"] if t.set_index("modele").statut[m["modele"]] in regles.INTERDITS]
    return remplacer(s, t, perdus) if perdus else (s, [])


def collecter(etat: Etat, services: Services) -> dict:
    """Le nœud Collecteur. Des modèles imposés par l'humain sont respectés : dans ce cas, aucun choix à faire."""
    casses = etat.get("modeles_casses") or []
    if etat.get("options", {}).get("modeles"):
        return regles.collecter(etat, services)
    t = lire_candidats(casses)
    extraction = _demander_extraction(t, services)
    alertes = list(extraction.pop("alertes", []))

    if ancienne := etat.get("selection"):                               # deuxième passage : un modèle retenu a cassé
        selection, nouvelles = remplacer(ancienne, t, casses)
        restants, minimum = len(selection["retenus"]), min(MODELES_MINIMUM, len(ancienne["retenus"]))
        arret = {} if restants >= minimum else {
            "statut": "arrete", "message": f"Trop peu de modèles utilisables : {restants}, il en faut {minimum}. Cassés : {', '.join(casses)}."}
        return {**extraction, **arret, "selection": selection, "alertes": [*alertes, *nouvelles]}

    if gelee := _reprendre_choix_gele(t, bool(etat.get("options", {}).get("rechoisir"))):
        selection, nouvelles = gelee
        if len(selection["retenus"]) >= MODELES_MINIMUM:
            services.journal.ecrire("collecteur", "decision", "choix final déjà enregistré", [m["modele"] for m in selection["retenus"]])
            return {**extraction, "selection": selection, "alertes": [*alertes, *nouvelles]}

    voulu = charger_config()["nombre_modeles_retenus"]
    nombre = min(voulu, int(t.statut.isin(["ok", "suspect"]).sum()))
    if nombre == 0:
        return {**extraction, "statut": "arrete", "alertes": alertes,
                "message": "Aucun modèle mondial utilisable. Lance : python scripts/preparer_donnees.py"}
    if nombre == 1:
        alertes.append("Un seul modèle : l'incertitude entre modèles n'est pas mesurée.")
    elif nombre < voulu:
        alertes.append(f"Ensemble réduit : {nombre} modèles utilisables au lieu de {voulu}.")

    defaut, alertes_defaut = choisir_par_regle(t, nombre)
    selection = None
    if services.client is not None and nombre > 1 and not alertes_defaut:      # si les règles sont impossibles, le LLM ne peut rien
        try:
            selection = demander_selection(services, t, nombre, casses)
            if selection is None:
                alertes.append("Modèles choisis par la règle par défaut : la proposition du modèle de langage a été refusée deux fois.")
        except ERREURS_LLM as e:
            alertes.append(f"Modèles choisis par la règle par défaut, sans modèle de langage ({e.raison}).")
    if selection is None:
        selection, alertes = defaut, [*alertes, *alertes_defaut]
    suspects = [m.modele for m in selection.retenus if m.modele in set(t[t.statut == "suspect"].modele)]
    if suspects:
        alertes.append(f"Modèle « suspect » utilisé, faute de mieux : {', '.join(suspects)}.")
    return {**extraction, "selection": _completer(selection, t), "alertes": alertes}

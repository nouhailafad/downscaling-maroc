"""Le Superviseur : deux rôles séparés.

- le PLAN : le modèle de langage comprend la demande, le code contrôle ;
- le ROUTAGE : du code pur choisit l'étape suivante. Le modèle de langage ne choisit jamais le chemin.

Un troisième cas, rare : un nœud échoue sans que les règles l'aient prévu. Le modèle de langage répond alors
à une question fermée : continuer avec une alerte, réessayer, ou arrêter.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from src.agents.contrats import DecisionImprevu, Plan, zones_permises
from src.agents.demandes import LONGUEUR_MAX, annees_non_couvertes, controler_plan, plan_par_regles, refus, refus_annees
from src.agents.etat import MODELES_MINIMUM, STATUTS_FINAUX, Etat, appliquer, fusionner
from src.agents.regles import methode_de_repli
from src.config import charger_config
from src.journal import Journal
from src.llm.client import ERREURS_LLM, Budget, ClientLLM
from src.llm.prompts import remplir, systeme

FIN = "fin"
Agent = Callable[[Etat, "Services"], dict]


@dataclass
class Services:
    """Ce dont les nœuds ont besoin, et qui ne se sauvegarde pas : connexion au LLM, journal, agents."""

    journal: Journal
    agents: dict[str, Agent]                          # nom du nœud → fonction(etat, services) → mise à jour
    client: ClientLLM | None = None                   # None : règles par défaut seulement
    budget: Budget = field(default_factory=lambda: Budget(charger_config()["limites"]["appels_llm"]))
    secours: dict[str, Agent] = field(default_factory=dict)      # résultat possible si une étape échoue


# ---------------------------------------------------------------- le plan

def _liste_zones() -> str:
    c = charger_config()
    return "\n".join(f"  - {z} : {', '.join(c['villes_par_zone'].get(z, ['tout le pays']))}" for z in zones_permises())


def demander_plan(client: ClientLLM, demande: str) -> Plan:
    """Le plan du modèle de langage. La forme est garantie par le contrat, pas encore le sens."""
    c = charger_config()
    indicateurs = [i for codes in c["indicateurs_par_variable"].values() for i in codes]
    resume = (f"{len(c['modeles_candidats'])} modèles, variables {c['variables']}, scénarios {c['scenarios']}, "
              f"périodes {list(c['periodes']['futurs'])}")
    texte = demande.replace("<", "‹").replace(">", "›")          # la demande ne peut pas fermer la balise <donnees>
    return client.appeler("superviseur", systeme("superviseur", liste_zones=_liste_zones(), liste_indicateurs=", ".join(indicateurs)),
                          remplir("superviseur_utilisateur", demande=texte, resume_manifeste=resume), Plan)


def planifier(demande: str, client: ClientLLM | None) -> tuple[Plan, list[str]]:
    """(plan contrôlé, alertes). Renvoie toujours un plan : sans réponse du LLM, les règles décident."""
    if not demande.strip():
        return refus("La demande est vide. Exemple : « Comment vont évoluer les canicules à Agadir vers 2050 ? »"), []
    if len(demande) > LONGUEUR_MAX:
        return refus(f"La demande est trop longue : {len(demande)} caractères, {LONGUEUR_MAX} au plus."), []
    dehors, valable = annees_non_couvertes(demande)
    if dehors and not valable:                       # sûr et gratuit : pas besoin du modèle de langage
        return refus_annees(dehors), []
    if client is None:
        return plan_par_regles(demande), []
    try:
        return controler_plan(demander_plan(client, demande), demande)
    except ERREURS_LLM as e:
        return plan_par_regles(demande), [f"Plan fait par les règles par défaut, sans modèle de langage ({type(e).__name__})."]


# ---------------------------------------------------------------- le routage

@dataclass(frozen=True)
class Decision:
    destination: str
    raison: str
    maj: dict = field(default_factory=dict)


# Ce qui dépend des modèles retenus : à refaire si la liste change
_A_REFAIRE = {"choix_methodes": None, "scores": None, "reglages_essayes": {}, "faits": None, "incertitude": None, "bilan": None, "brouillon": None, "verification": None, "a_corriger": None, "pdf": None}


def _fin(statut: str, message: str, **maj) -> Decision:
    return Decision(FIN, message, {"statut": statut, "message": message, **maj})


def router(etat: Etat) -> Decision:
    """Étape suivante. Fonction pure : même état, même réponse. Aucun modèle de langage ici."""
    limites, essais = charger_config()["limites"], etat.get("essais") or {}
    plan, selection = etat["plan"], etat.get("selection")

    def encore(boucle: str, limite: str) -> dict | None:
        """La mise à jour du compteur s'il reste un essai, sinon None."""
        n = essais.get(boucle, 0)
        return {"essais": {boucle: n + 1}} if n < limites[limite] else None

    if etat.get("statut") in STATUTS_FINAUX:
        return Decision(FIN, etat.get("message", ""))
    if plan["hors_perimetre"]:
        return _fin("hors_perimetre", plan["raison_hors_perimetre"])
    if selection is None:
        return Decision("collecteur", "aucun modèle choisi")

    retenus = [m["modele"] for m in selection["retenus"]]
    casses = [m for m in retenus if m in (etat.get("modeles_casses") or [])]
    if casses:
        if compteur := encore("modele", "essais_modele"):
            return Decision("collecteur", f"modèle cassé, remplaçant demandé : {', '.join(casses)}", {**_A_REFAIRE, **compteur})
        valides = [m for m in selection["retenus"] if m["modele"] not in casses]
        if len(valides) < min(MODELES_MINIMUM, len(retenus)):
            return _fin("arrete", f"Trop peu de modèles utilisables : {len(valides)}. Cassés : {', '.join(casses)}.")
        reduite = {**selection, "retenus": valides,
                   "ecartes": [*selection["ecartes"], *({"modele": m, "raison": "cassé pendant l'exécution"} for m in casses)]}
        maj = {**_A_REFAIRE, "selection": reduite, "alertes": [f"Ensemble réduit à {len(valides)} modèles. Cassés : {', '.join(casses)}."]}
        suite = router(appliquer(etat, maj))
        return Decision(suite.destination, f"ensemble réduit, puis {suite.raison}", fusionner(maj, suite.maj))

    if etat.get("choix_methodes") is None:
        return Decision("downscaler", "aucune méthode choisie")
    manquantes = [v for v in plan["variables"] if v not in etat["choix_methodes"]]
    if manquantes:
        if compteur := encore("methode", "essais_methode"):
            return Decision("downscaler", f"méthode à revoir : {', '.join(manquantes)}", compteur)
        maj = {"choix_methodes": {**etat["choix_methodes"], **{v: methode_de_repli(v) for v in manquantes}},
               "alertes": [f"{v} : aucune méthode acceptée après {limites['essais_methode']} essais, interpolation sans correction." for v in manquantes]}
        suite = router(appliquer(etat, maj))
        return Decision(suite.destination, f"méthode de repli, puis {suite.raison}", fusionner(maj, suite.maj))

    for champ, noeud, raison in (("faits", "faits", "méthodes choisies"), ("bilan", "evaluateur", "faits prêts"),
                                 ("brouillon", "redacteur", "bilan fait"), ("verification", "verificateur", "brouillon à vérifier")):
        if etat.get(champ) is None:
            return Decision(noeud, raison)

    alertes = []
    if (erreurs := etat["verification"]["erreurs"]) and etat.get("decision_humaine") is None:
        if compteur := encore("redaction", "essais_redaction"):
            return Decision("redacteur", f"{len(erreurs)} erreur(s) dans le texte", {**compteur, "verification": None, "a_corriger": erreurs})
        alertes = [f"{len(erreurs)} erreur(s) restent dans le texte après {limites['essais_redaction']} corrections."]

    decision = etat.get("decision_humaine")
    if decision == "approuver":
        return Decision("publication", "approuvé par l'humain")
    if decision == "refuser":
        return _fin("refuse", "Rapport refusé par l'humain. Rien n'est publié.")
    if decision == "corriger":
        if compteur := encore("humain", "corrections_humaines"):
            demande = [{"section": "*", "critere": "humain", "phrase": "", "origine": "humain",
                        "correction": (etat.get("commentaire_humain") or "").replace("<", "‹").replace(">", "›") or "Rends le texte plus clair."}]
            return Decision("redacteur", "correction demandée par l'humain", {**compteur, "decision_humaine": None, "verification": None, "a_corriger": demande, "pdf": None})
        alertes = ["Correction refusée : le nombre de retours est atteint. Il faut approuver ou refuser."]
    if etat.get("pdf") is None:
        return Decision("mise_en_page", "texte prêt", {"alertes": alertes})
    return Decision("approbation", "à valider par un humain", {"statut": "attente", "decision_humaine": None, "alertes": alertes})


# ---------------------------------------------------------------- l'imprévu

def traiter_imprevu(etat: Etat, services: Services) -> Decision:
    """Un nœud a échoué. Trois issues seulement, et chacune se termine."""
    erreur, essais = etat["erreur"], (etat.get("essais") or {}).get("imprevu", 0)
    etape, restants = erreur["etape"], charger_config()["limites"]["essais_imprevu"] - essais
    secours = services.secours.get(etape)
    decision, alertes = None, []
    if services.client is not None:
        try:
            decision = services.client.appeler(
                "superviseur_imprevu", systeme("superviseur_imprevu"),
                remplir("superviseur_imprevu_utilisateur", etape=etape, probleme=f"{erreur['type']} : {erreur['message']}",
                        essais_restants=restants, secours="oui" if secours else "non"), DecisionImprevu)
        except ERREURS_LLM as e:
            alertes.append(f"Imprévu traité par les règles par défaut ({type(e).__name__}).")
    if decision is None:                              # règle par défaut : réessayer, puis secours, puis arrêt
        action = "reessayer_etape" if restants > 0 else "continuer_avec_alerte" if secours else "arreter"
        decision = DecisionImprevu(action=action, raison="règle par défaut",
                                   alerte_pour_le_rapport=f"L'étape « {etape} » a échoué, un résultat de secours est utilisé.")
    action = decision.action
    if action == "reessayer_etape" and restants <= 0:             # le code a le dernier mot
        action = "continuer_avec_alerte" if secours else "arreter"
    if action == "reessayer_etape":
        return Decision(etape, f"nouvel essai après une erreur : {erreur['type']}", {"erreur": None, "essais": {"imprevu": essais + 1}, "alertes": alertes})
    if action == "continuer_avec_alerte" and secours:
        texte = decision.alerte_pour_le_rapport or f"L'étape « {etape} » a échoué, un résultat de secours est utilisé."
        maj = fusionner({"erreur": None, "alertes": [*alertes, texte]}, secours(etat, services))
        suite = router(appliquer(etat, maj))
        return Decision(suite.destination, f"secours pour {etape}, puis {suite.raison}", fusionner(maj, suite.maj))
    return _fin("arrete", f"Arrêt à l'étape « {etape} » : {erreur['message']}", erreur=None, alertes=alertes)


def superviser(etat: Etat, services: Services) -> Decision:
    """Le nœud Superviseur : traite une erreur, ou fait le plan, puis choisit la suite."""
    if etat.get("erreur"):
        return traiter_imprevu(etat, services)
    maj: dict = {}
    if etat.get("plan") is None:
        plan, alertes = planifier(etat["demande"], services.client)
        maj = {"plan": plan.model_dump(), "alertes": alertes}
        for a in alertes:
            services.journal.ecrire("superviseur", "alerte", "plan", a)
    suite = router(appliquer(etat, maj))
    return Decision(suite.destination, suite.raison, fusionner(maj, suite.maj))

"""Le Rédacteur : il écrit le rapport, section par section, sans jamais écrire un nombre.

Pour chaque section : le modèle de langage écrit, le gardien contrôle, une correction est possible tout de suite.
Au retour du Vérificateur, seules les sections en erreur repartent. Le code garantit deux choses :
- une section correcte n'est jamais remplacée par une section fausse ;
- à la fin, une section qui garde une erreur de nombre est remplacée par le texte à trous.
"""
from __future__ import annotations

import re
from typing import TYPE_CHECKING

from src.agents.contrats import Fait, Section, variable_de
from src.agents.etat import Etat
from src.config import charger_config
from src.llm.client import ERREURS_LLM
from src.llm.prompts import remplir, systeme
from src.rapport.controle import Erreur, controler_texte, phrases, source_mal_attribuee
from src.rapport.faits import ETIQUETTE, decrire_faits, faits_de_section, indicateurs_demandes
from src.rapport.trous import TITRES, phrases_des_sources, section_a_trous

if TYPE_CHECKING:
    from src.agents.superviseur import Services

# nom → (mots, objectif, points obligatoires). Le résumé est écrit en dernier, avec les faits vraiment utilisés.
SECTIONS = {
    "temperature": (200, "Dire comment la chaleur et les canicules changent.",
                    "Seulement si tu cites un fait sur les vagues de chaleur, écris juste avant : « Une vague de chaleur dure au moins trois jours. » Comparer les deux scénarios et les deux périodes si les faits le permettent."),
    "pluie": (200, "Dire comment la pluie et les périodes sèches changent.",
              "Dire clairement ce que les modèles ne savent pas. Expliquer que la pluie est plus difficile à simuler que la température."),
    "incertitude": (150, "Aider le lecteur à savoir ce qui est solide et ce qui est fragile.",
                    "Commencer par dire d'où viennent surtout les différences entre les résultats, pour chaque variable, avec les sources du contexte. "
                    "Puis ce qui est solide. Puis ce qui est fragile, et pourquoi. Dire que l'accord des modèles n'est pas une preuve. Écrire : « Les scénarios sont des hypothèses : on ne sait pas lequel se réalisera. »"),
    "methode": (150, "Expliquer simplement comment les résultats sont obtenus.",
                "Expliquer : modèle mondial, ERA5, correction statistique. Aucun résultat chiffré ici, aucune étiquette."),
    "resume": (120, "Répondre directement à la demande de l'utilisateur, en quelques phrases.",
               "Commencer par l'indicateur du premier fait de la liste : c'est ce que l'utilisateur demande. "
               "Si un fait n'est pas partagé par tous les modèles, le dire. Sinon, terminer par : « L'accord des modèles n'est pas une preuve. »"),
}
ORDRE_DU_RAPPORT = ("resume", "temperature", "pluie", "incertitude", "methode")
PHRASE_VIDE = re.compile(r"^(?:Les |Ces )(?:simulations|modèles|résultats) (?:indiquent|montrent) (?:ces|cette|ce|cet) (?:évolutions?|changements?|résultats?|tendances?)\.$", re.I)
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
    """Les faits choisis par l'Évaluateur : au plus quatre solides, puis quatre fragiles. Message par message, pour garder les scénarios ensemble."""
    connus, bilan, choisis = {f.id: f for f in tous}, etat.get("bilan") or {}, []
    for nom in ("messages_solides", "messages_fragiles"):
        cites = dict.fromkeys(i for m in bilan.get(nom) or [] for i in m["faits"] if i in connus)
        choisis += [connus[i] for i in list(cites)[:4]]
    return choisis


def faits_pour(nom: str, etat: Etat, brouillon: dict) -> list[Fait]:
    """Assez de faits pour couvrir les zones, pas trop pour rester lisible."""
    tous, zones, premiers = _faits(etat), len(etat["plan"]["zones"]), indicateurs_demandes(etat["demande"])
    if nom == "methode":
        return []
    if nom == "resume":
        cites = {i for s in brouillon.values() for i in s["faits_utilises"]}
        loin = max(f.periode for f in tous)              # une seule période : la chaleur et la pluie restent comparables
        possibles = [f for f in tous if f.periode == loin]
        dits = [f for f in possibles if f.id in cites]
        if {variable_de(f.indicateur) for f in dits} == {variable_de(f.indicateur) for f in tous}:
            possibles = dits
        return faits_de_section(possibles, "resume", 6 if zones < 4 else 8, premiers)
    if nom == "incertitude" and (choisis := _faits_du_bilan(etat, tous)):
        return choisis
    return faits_de_section(tous, nom, 6 if nom == "incertitude" else 8 if zones < 5 else 12, () if nom == "incertitude" else premiers)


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
    elif n < 0.25 * mots:
        erreurs.append(Erreur(nom, "longueur", "", f"Section trop courte : {n} mots, vise {mots}."))
    return erreurs


def _niveau(note: float) -> str:
    return "bonne" if note >= 0.7 else "moyenne" if note >= 0.4 else "faible"


def _contexte(nom: str, etat: Etat) -> str:
    """Ce que l'agent peut savoir en plus des faits, sans aucun nombre."""
    c, lignes = charger_config(), [f"Demande de l'utilisateur : {etat['demande'].replace('<', '‹').replace('>', '›')}"]
    noms = {"tasmax": "température", "pr": "pluie"}
    if nom in ("methode", "incertitude", "pluie", "temperature"):
        for v, choix in etat["choix_methodes"].items():
            lignes.append(f"Correction de la {noms[v]} : méthode {choix['methode']}, qualité {_niveau(choix['scores_cites']['global'])}")
    if nom == "incertitude":
        lignes += phrases_des_sources(etat.get("incertitude") or [])
    lignes.append("Scénarios : SSP2-4.5 suppose des émissions moyennes de gaz à effet de serre, SSP5-8.5 des émissions très fortes")
    if nom == "methode":
        lignes += [f"Modèles mondiaux : {', '.join(_modeles(etat))}", "Référence du passé : ERA5, une reconstitution du climat faite avec des observations",
                   "QDM : corrige chaque niveau de la distribution, faible ou extrême, en gardant le changement prévu par le modèle",
                   f"Période de référence : {c['periodes']['passe'][0]}-{c['periodes']['passe'][1]}"]
    return "\n".join(lignes)


def _avertissements(etat: Etat) -> list[str]:
    return list((etat.get("bilan") or {}).get("avertissements", []))


def _pour_le_code(etat: Etat) -> list[str]:
    """Les premières phrases de la section « incertitude » écrite par le code."""
    return [*phrases_des_sources(etat.get("incertitude") or []), *_avertissements(etat)]


def _extrait_du_bilan(etat: Etat) -> str:
    """Ce que l'Évaluateur a retenu. Le code l'a déjà contrôlé."""
    b = etat.get("bilan") or {}
    lignes = [f"Source, {s['variable']} {s['periode']} : {s['explication']}" for s in b.get("sources") or []]
    lignes += [f"Solide ({', '.join(m['faits'])}) : {m['message']}" for m in b.get("messages_solides") or []]
    lignes += [f"Fragile ({', '.join(m['faits'])}) : {m['message']} {m['pourquoi']}" for m in b.get("messages_fragiles") or []]
    return "\n".join([*lignes, *_avertissements(etat)])


def _retour(ancienne: dict | None, erreurs: list[dict]) -> str:
    if not erreurs:
        return "aucune"
    lignes = [f"- {'« ' + e['phrase'] + ' » : ' if e['phrase'] else ''}{e['correction']}" for e in erreurs]
    return "Version précédente :\n" + "\n".join((ancienne or {}).get("paragraphes", [])) + "\nErreurs :\n" + "\n".join(lignes)


def _message(nom: str, etat: Etat, autorises: list[Fait], ancienne: dict | None, erreurs: list[dict]) -> str:
    mots, objectif, points = SECTIONS[nom]
    return remplir("redacteur_utilisateur", nom_section=TITRES[nom], objectif=objectif, n_mots=mots, contexte=_contexte(nom, etat),
                   faits_section=decrire_faits(autorises) or "aucun : n'écris aucune étiquette", points_obligatoires=points,
                   extrait_bilan=(_extrait_du_bilan(etat) if nom == "incertitude" else "") or "aucun", retour_verificateur=_retour(ancienne, erreurs))


def _nettoyer(s: Section, nom: str) -> Section:
    """Le titre et la liste des faits viennent du code : ils ne peuvent pas être faux."""
    cites = sorted(set(ETIQUETTE.findall(" ".join(s.paragraphes))))
    utiles = [" ".join(p for p in phrases(x) if not PHRASE_VIDE.match(p)) for x in s.paragraphes]
    return Section(titre_section=TITRES[nom], paragraphes=[x for x in utiles if x] or s.paragraphes, faits_utilises=cites)


def ecrire_section(nom: str, etat: Etat, services: Services, brouillon: dict, retours: list[dict]) -> tuple[Section, list[Erreur], str]:
    """(section, erreurs de code restantes, auteur). Auteur : « agent » ou « code »."""
    autorises, faits, n = faits_pour(nom, etat, brouillon), _faits(etat), len(_modeles(etat))
    a_trous = section_a_trous(nom, autorises, _modeles(etat), _pour_le_code(etat), len(etat["plan"]["zones"]) == 1)
    if services.client is None:
        return a_trous, [], "code"
    ancienne, erreurs_dites = brouillon.get(nom), retours
    meilleure: tuple[Section, list[Erreur]] | None = None
    for _ in range(ESSAIS_IMMEDIATS):
        s = _nettoyer(services.client.appeler("redacteur", systeme("redacteur"), _message(nom, etat, autorises, ancienne, erreurs_dites), Section), nom)
        erreurs = controler_section(nom, s, faits, autorises, n, sources_attendues(etat))
        if meilleure is None or len(erreurs) < len(meilleure[1]):
            meilleure = (s, erreurs)
        if not erreurs:
            break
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
                alertes.append(f"Section « {TITRES[nom]} » non corrigée, le modèle de langage ne répond pas ({type(e).__name__}).")
                continue
            section, erreurs, auteur = section_a_trous(nom, autorises, _modeles(etat), _pour_le_code(etat), len(etat["plan"]["zones"]) == 1), [], "code"
            alertes.append(f"Section « {TITRES[nom]} » écrite par le code, sans modèle de langage ({type(e).__name__}).")
        if erreurs and ancienne is not None and not controler_section(nom, Section.model_validate(ancienne), faits, autorises, n, sources_attendues(etat)):
            continue                                     # l'ancienne version n'avait que des défauts de style : elle reste
        if erreurs and dernier_passage:
            section, auteur = section_a_trous(nom, autorises, _modeles(etat), _pour_le_code(etat), len(etat["plan"]["zones"]) == 1), "code"
            alertes.append(f"Section « {TITRES[nom]} » écrite par le code : le texte du modèle de langage gardait {len(erreurs)} erreur(s).")
        brouillon[nom] = {**section.model_dump(), "auteur": auteur}
    return {"brouillon": brouillon, "a_corriger": None, "alertes": alertes}

"""Les agents servent-ils à quelque chose ? Cinq expériences, trois demandes.

    E1  les agents contre le pipeline fixe       même programme, avec et sans modèle de langage
    E2  les agents contre un seul prompt         sans données, puis avec les bons résultats donnés dans le prompt
    E3  les six pannes                           résultats de scripts/pannes.py
    E4  l'exactitude des chiffres                chaque nombre des rapports, comparé à un calcul fait à part
    E5  retirer une pièce                        contrôle du texte, boucle de méthode, règle de diversité, étiquettes

Le modèle de langage ne répond pas deux fois pareil : chaque série refait tout, avec ses propres réponses gardées.
Une expérience arrêtée par la limite du jour reprend où elle était : les réponses déjà reçues ne sont pas redemandées.

Utilisé par scripts/experiences.py et tests/test_experiences.py.
"""
from __future__ import annotations

import datetime
import json
import re
import statistics
import time
from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import cached_property
from itertools import combinations
from pathlib import Path
from typing import Any
from unittest import mock

import numpy as np
import yaml
from pydantic import Field, field_validator

from evaluation.exactitude import VERDICTS, Releve, controler, faits_de_reference, lire_reference
from src.agents import collecteur, redacteur
from src.agents.contrats import CRITERES, Contrat, Fait, GrilleVerification, Plan, Section
from src.agents.demandes import simplifier
from src.agents.lancement import demarrer, lire_plusieurs, preparer_services
from src.agents.verificateur import _messages_fragiles
from src.config import RACINE, charger_config
from src.journal import lire_trace
from src.llm.client import Budget, ClientLLM, SortieInvalide
from src.llm.fournisseur import CleRefusee, FournisseurIndisponible, QuotaDuJourEpuise
from src.llm.prompts import remplir, systeme
from src.periodes import en_liste, futurs
from src.rapport.assemblage import contenu, valeur_signee
from src.rapport.controle import controler_phrase, phrases
from src.rapport.faits import SCENARIOS, remplacer_etiquettes
from src.rapport.pdf import ecarts_du_pdf
from src.rapport.trous import phrases_des_sources
from src.science.choix import methodes_acceptees
from src.science.indices import NOMS

DOSSIER, RESULTATS = RACINE / "executions" / "experiences", RACINE / "evaluation" / "resultats"
PROMPTS = Path(__file__).parent / "prompts"
SERIES = 3
REQUETES_PAR_SERIE = 60                                  # mesuré : environ 50. Sert seulement à prévenir
BUDGET_LIBRE = 200                                       # garde-fou des appels hors agents
ATTENTES_S = (60, 180)                                   # fournisseur en panne : deux nouveaux essais
TROP_SUR = ("certitude", "probabilite", "exageration")
REGLES = {"contexte": "zone, période, scénario ou indicateur mal dit", "accord": "accord des modèles mal dit", "sens": "hausse ou baisse mal dite", "chiffre_libre": "nombre écrit sans étiquette",
          "certitude": "futur présenté comme certain", "nom_de_zone": "nom de zone abîmé", "etiquette": "étiquette mal employée", "calcul_en_mots": "calcul écrit en mots", "longueur": "longueur",
          "resultats": "trop peu de résultats", "source": "source d'incertitude fausse", "nombre_de_modeles": "nombre de modèles faux"}
SECTIONS = ("resume", "temperature", "pluie", "incertitude")
ETIQUETTES_CACHEES = "sens | mode d'emploi | formule autorisée"


class Arret(RuntimeError):
    """Gemini ne répond plus : on garde ce qui est fait et on s'arrête, sans remplacer les agents par les règles."""


class RapportLibre(Contrat):
    """Un rapport écrit d'un seul coup. Les nombres y sont permis : c'est ce qu'on mesure."""

    sections: dict[str, list[str]] = Field(min_length=1)

    @field_validator("sections", mode="before")
    @classmethod
    def _tolerer(cls, v: object) -> object:
        """La forme n'est pas ce qu'on mesure : « Résumé », ou un texte sans liste, sont acceptés."""
        if not isinstance(v, dict):
            return v
        return {simplifier(str(k)): [x] if isinstance(x, str) else x for k, x in v.items() if x}


class SectionLibre(Contrat):
    titre_section: str = ""
    paragraphes: list[str] = Field(min_length=1)


# ---------------------------------------------------------------- un client qui se souvient

class Carnet(ClientLLM):
    """Le client normal. Il note chaque réponse, et il retient si le fournisseur a manqué."""

    def __init__(self, *a, **k) -> None:
        super().__init__(*a, **k)
        self.notes: list[tuple[str, str, Any]] = []
        self.coupure: FournisseurIndisponible | None = None

    def appeler(self, agent, systeme, utilisateur, schema, temperature=None):
        try:
            objet = super().appeler(agent, systeme, utilisateur, schema, temperature)
        except FournisseurIndisponible as e:
            self.coupure = e
            raise
        self.notes.append((agent, utilisateur, objet))
        return objet


def insister(essai: Callable[[int], Any], dire: Callable[[str], None] = print, attendre: Callable[[float], None] = time.sleep) -> Any:
    """Un fournisseur surchargé mérite un nouvel essai. Une limite du jour ou une clé refusée, non."""
    for n, pause in enumerate((*ATTENTES_S, None)):
        try:
            return essai(n)
        except (QuotaDuJourEpuise, CleRefusee) as e:
            raise Arret(str(e)) from e
        except FournisseurIndisponible as e:
            if pause is None:
                raise Arret(str(e)) from e
            dire(f"      Gemini ne répond pas ({e.raison}). Nouvel essai dans {pause} s.")
            attendre(pause)
    raise AssertionError("impossible")


# ---------------------------------------------------------------- une étude, avec ou sans agents

@dataclass
class Etude:
    demande: str
    attendu: dict
    etat: dict
    dossier: Path
    carnet: Carnet | None = None
    duree_s: float = 0.0

    @property
    def nom(self) -> str:
        return self.etat["id_execution"]

    @cached_property
    def faits(self) -> list[Fait]:
        return [Fait.model_validate(f) for f in self.etat["faits"]]

    @cached_property
    def reference(self) -> list[Fait]:
        return reference_de(self.etat)

    @property
    def modeles(self) -> list[str]:
        return [m["modele"] for m in self.etat["selection"]["retenus"]]

    @property
    def methodes(self) -> dict[str, str]:
        return {v: c["methode"] for v, c in self.etat["choix_methodes"].items()}

    def textes(self) -> dict[str, list[str]]:
        """Ce que le lecteur voit : les étiquettes sont remplacées par les valeurs."""
        return {n: [remplacer_etiquettes(p, self.faits) for p in self.etat["brouillon"][n]["paragraphes"]] for n in SECTIONS if n in self.etat["brouillon"]}


def reference_de(etat: Mapping) -> list[Fait]:
    if any(c["reglage"] for c in etat["choix_methodes"].values()):
        raise ValueError("réglage particulier, absent de la référence")
    return faits_de_reference([m["modele"] for m in etat["selection"]["retenus"]], {v: c["methode"] for v, c in etat["choix_methodes"].items()})


def reference_complete(modeles: Sequence[str]) -> list[Fait]:
    """Pour un texte libre : il peut parler de chaleur quand la question porte sur l'eau. Les deux variables sont comparées."""
    return faits_de_reference(modeles, charger_config()["methodes_du_calcul_complet"])


def demandes() -> list[dict]:
    """Les trois demandes prévues dès le 24 décembre, avec ce qu'il faut comprendre."""
    return [d for d in yaml.safe_load((RACINE / "evaluation" / "demandes_test.yaml").read_text(encoding="utf-8")) if d.get("experience")]


def ecarts_du_plan(plan: Mapping, attendu: Mapping) -> list[str]:
    """Différences entre le plan et l'attente. L'ordre des listes ne compte pas."""
    return [f"{champ} : {plan[champ]} au lieu de {voulu}" for champ, voulu in attendu.items()
            if (set(plan[champ]) != set(voulu) if isinstance(voulu, list) else plan[champ] != voulu)]


def etudier(d: Mapping, nom: str, dossier: Path, fournisseur=None, cache: Path | None = None) -> Etude:
    """Une étude complète, jusqu'au brouillon PDF. Sans fournisseur : le pipeline fixe."""
    def essai(n: int) -> Etude:
        identifiant = f"{nom}_{n}" if n else nom
        services, _ = preparer_services(identifiant, True, dossier=dossier)
        carnet = None
        if fournisseur is not None:
            services.client = carnet = Carnet(fournisseur, services.budget, cache, services.journal)
        debut = time.monotonic()
        s = demarrer(d["demande"], id_execution=identifiant, sans_llm=fournisseur is None, services=services, chemin_memoire=dossier / "memoire.sqlite")
        if carnet is not None and carnet.coupure is not None:                  # les règles ont pris le relais : ce n'est plus l'étude des agents
            raise carnet.coupure
        if not s.attend_humain:
            raise RuntimeError(f"L'étude « {d['demande']} » n'arrive pas au brouillon : {s.etat.get('statut')}, {s.etat.get('message', '')}")
        return Etude(d["demande"], d["attendu"], s.etat, dossier, carnet, round(time.monotonic() - debut, 1))
    return insister(essai)


def mesure_une_fois(dossier: Path, cle: str, fraiche: dict | None) -> dict:
    """Durée et nombre de requêtes d'une étude. Quand tout est relu dans les réponses gardées, c'est la première mesure qui compte."""
    chemin = dossier / "mesures.json"
    connues = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {}
    if fraiche is not None and cle not in connues:
        connues[cle] = fraiche
        chemin.write_text(json.dumps(connues, indent=1), encoding="utf-8")
    return connues.get(cle, {"requetes": None, "duree_s": None})


# ---------------------------------------------------------------- les mesures communes à tous les systèmes

def trop_sur(textes: Mapping[str, Sequence[str]]) -> list[str]:
    """Phrases qui présentent le futur comme certain, comme une probabilité, ou qui exagèrent."""
    return [p for ps in textes.values() for x in ps for p in phrases(x) if any(regle in TROP_SUR for regle, _ in controler_phrase(p))]


def noter(client: ClientLLM, textes: Mapping[str, Sequence[str]], etat: Mapping) -> dict[str, int] | None:
    """La grille du Vérificateur, avec la même question pour tous les systèmes. Il ne sait pas qui a écrit le texte.

    Un critère vaut 1 s'il est respecté dans toutes les sections : 7 est la note la plus haute. None : pas de texte, ou réponse illisible.
    """
    if not textes:
        return None
    lisible = "\n\n".join(f"[{n}]\n" + "\n".join(ps) for n, ps in textes.items())
    message = remplir("verificateur_utilisateur", messages_fragiles=_messages_fragiles(etat), sections=", ".join(textes), rapport=lisible)
    try:
        g = insister(lambda _: client.appeler("verificateur", systeme("verificateur"), message, GrilleVerification))
    except SortieInvalide:
        return None
    return {c: int(all(s[c] for s in g.grille.values())) for c in CRITERES}


def mesurer(textes: Mapping[str, Sequence[str]], reference: Sequence[Fait]) -> dict:
    return {**controler(textes, reference).en_dict(), "mots": sum(len(p.split()) for ps in textes.values() for p in ps), "phrases_trop_sures": trop_sur(textes)}


# ---------------------------------------------------------------- E1 et E2 : les systèmes

def _regles_sans_etiquettes(nom: str) -> str:
    """Les consignes du Rédacteur, mot pour mot, sauf la partie sur les chiffres : une seule différence à la fois."""
    debut, fin = "Règle des chiffres, la plus importante :", "Accord des modèles :"
    texte = remplir("redacteur_systeme")
    if texte.count(debut) != 1 or texte.count(fin) != 1:
        raise ValueError("La consigne du Rédacteur a changé : l'expérience doit être revue.")
    texte = texte[:texte.index(debut)] + (PROMPTS / f"{nom}.md").read_text(encoding="utf-8").strip() + "\n\n" + texte[texte.index(fin):]
    texte = texte[:texte.index("Schéma :")].rstrip()
    return texte.replace("« de {{F001}} sous SSP2-4.5 et de {{F002}} sous SSP5-8.5 »", "« de … sous SSP2-4.5 et de … sous SSP5-8.5 »")


def decrire_avec_valeurs(faits: Sequence[Fait]) -> str:
    """Le tableau des faits, avec les valeurs. Le vrai Rédacteur ne les voit jamais."""
    zones = charger_config()["zones"]
    return "\n".join(f"{f.id} | {NOMS[f.indicateur]} | {zones[f.zone]['nom']} | {f.periode} | {SCENARIOS[f.scenario]} | {valeur_signee(f)} | {f.formule_autorisee}" for f in faits)


def rapport_direct(client: ClientLLM, demande: str, etat: Mapping | None) -> dict[str, list[str]]:
    """Un seul appel. `etat` : les bons résultats, déjà calculés, sont donnés dans le prompt."""
    regles = _regles_sans_etiquettes("donnees_fournies" if etat else "sans_donnees").replace("Tu écris une section d'une note", "Tu écris une note")
    commun = remplir("commun") if etat else "Tu réponds uniquement par un objet JSON conforme au schéma demandé, en français, sans texte autour."
    lignes = "aucun"
    if etat:
        faits = [Fait.model_validate(f) for f in etat["faits"]]
        lignes = "\n".join(["identifiant | indicateur | zone | période | scénario | valeur et intervalle | formule autorisée", decrire_avec_valeurs(faits), *phrases_des_sources(etat.get("incertitude") or [])])
    message = (PROMPTS / "rapport_direct_utilisateur.md").read_text(encoding="utf-8").strip()
    for cle, valeur in (("{demande}", demande), ("{zones}", ", ".join(z["nom"] for z in charger_config()["zones"].values())), ("{periodes}", en_liste(list(futurs()))), ("{faits}", lignes)):
        message = message.replace(cle, valeur)
    try:
        r = insister(lambda _: client.appeler("prompt_unique", f"{commun}\n\n{regles}", message, RapportLibre))
    except SortieInvalide:                               # deux réponses illisibles : un rapport vide, compté comme tel
        return {}
    return {n: r.sections[n] for n in SECTIONS if r.sections.get(n)}


def sans_etiquettes(client: ClientLLM, etat: Mapping) -> dict[str, list[str]]:
    """E5. Le vrai Rédacteur, les vraies sections, les mêmes faits. Seule différence : il voit les valeurs et les recopie."""
    regles = f"{remplir('commun')}\n\n{_regles_sans_etiquettes('donnees_fournies')}\n\nSchéma :\n" + '{"titre_section": str, "paragraphes": [str]}'
    textes = {}
    for nom in redacteur.sections_utiles(etat):
        if etat["brouillon"][nom]["auteur"] == "code" and nom == "resume" and len(etat["plan"]["zones"]) >= redacteur.ZONES_POUR_UNE_SYNTHESE:
            continue                                     # dans ce cas, le vrai Rédacteur n'écrit pas non plus cette section
        with mock.patch.object(redacteur, "decrire_faits", decrire_avec_valeurs):
            message = redacteur._message(nom, etat, redacteur.faits_pour(nom, etat, {}), None, [])
        if ETIQUETTES_CACHEES not in message:
            raise ValueError("Le message du Rédacteur a changé : l'expérience doit être revue.")
        message = message.replace(ETIQUETTES_CACHEES, "valeur et intervalle | formule autorisée").replace("aucun : n'écris aucune étiquette", "aucun")
        try:
            textes[nom] = insister(lambda _, message=message: client.appeler("sans_etiquettes", regles, message, SectionLibre)).paragraphes
        except SortieInvalide:
            continue
    return {n: textes[n] for n in SECTIONS if n in textes}


# ---------------------------------------------------------------- E5 : ce que les contrôles du texte ont changé

def effet_des_controles(e: Etude) -> dict:
    """Relit le carnet d'une étude. Première version de chaque section, puis texte final : combien d'erreurs ?

    Aucune requête de plus : la première version est la vraie première réponse, dans la vraie étude.
    """
    etat, n = e.etat, len(e.modeles)
    premieres: dict[str, Section] = {}
    for agent, message, objet in e.carnet.notes:
        if agent == "redacteur":
            nom = next(k for k in redacteur.SECTIONS if f"Section à écrire : {redacteur.TITRES[k]}\n" in message)
            premieres.setdefault(nom, objet)

    def erreurs(nom: str, s: Section) -> list:
        return redacteur.controler_section(nom, s, e.faits, redacteur.faits_pour(nom, etat, {}), n, redacteur.sources_attendues(etat))
    avant = {nom: erreurs(nom, redacteur._nettoyer(s, nom, etat)) for nom, s in premieres.items()}
    apres = {nom: erreurs(nom, Section.model_validate(etat["brouillon"][nom])) for nom in premieres if etat["brouillon"][nom]["auteur"] == "agent"}
    relecture = [x for x in lire_trace(e.nom, e.dossier) if x["agent"] == "verificateur" and x["type"] == "boucle"]
    return {"sections": len(avant), "sections_fausses_avant": sum(bool(x) for x in avant.values()), "erreurs_avant": sum(map(len, avant.values())),
            "regles": dict(Counter(x.regle for xs in avant.values() for x in xs)), "exemples": [{"section": nom, "phrase": x.phrase, "message": x.message} for nom, xs in avant.items() for x in xs][:4],
            "sections_fausses_apres": sum(bool(x) for x in apres.values()), "erreurs_apres": sum(map(len, apres.values())),
            "remarques_de_la_relecture": len(relecture), "sections_reprises_par_le_code": sum(etat["brouillon"][nom]["auteur"] == "code" for nom in premieres)}


# ---------------------------------------------------------------- E5 : la boucle de méthode, les barrières et la diversité, sans modèle de langage

def boucle_de_methode() -> dict:
    """La boucle sert quand aucune méthode ne passe les barrières. Est-ce déjà arrivé avec nos données ? Chaque modèle, seul, puis le groupe."""
    from src.agents import downscaler

    modeles = sorted(set(lire_reference().modele))
    cas, sans_methode, barriere_utile = 0, [], []
    for variable in charger_config()["variables"]:
        for groupe in [*([m] for m in modeles), [m["modele"] for m in collecteur.selection_gelee()["selection"]["retenus"]] if collecteur.selection_gelee() else modeles[:5]]:
            t = downscaler.tableau_scores(variable, groupe)
            cas += 1
            nom = f"{groupe[0] if len(groupe) == 1 else 'les cinq modèles'}, {variable}"
            acceptees = methodes_acceptees(t)
            if not acceptees:
                sans_methode.append(nom)
            vraies = t[t.methode != "interpolation"]
            if (meilleure := vraies.loc[vraies["global"].idxmax()]).methode not in acceptees:
                barriere_utile.append(f"{nom} : {meilleure.methode}, {meilleure.barrieres}")
    return {"cas": cas, "sans_methode_acceptee": sans_methode, "barriere_utile": barriere_utile}


def _resumer_groupe(groupe: Sequence[str]) -> dict:
    """Trois nombres clés, en moyenne sur les six zones, à la fin du siècle, sous le scénario le plus fort."""
    faits = faits_de_reference(sorted(groupe), charger_config()["methodes_du_calcul_complet"])
    siens = [f for f in faits if f.indicateur == "TXmoy" and f.periode == "2081-2100" and f.scenario == "ssp585"]
    return {"modeles": sorted(groupe), "changement": round(statistics.mean(f.valeur for f in siens), 2), "borne_haute": round(statistics.mean(f.borne_haute for f in siens), 2),
            "largeur": round(statistics.mean(f.borne_haute - f.borne_basse for f in siens), 2)}


def regle_de_diversite() -> dict:
    """Sans la règle : les cinq meilleurs scores. Et si le groupe n'avait aucun modèle très sensible ?"""
    t, nombre = collecteur.lire_candidats(), charger_config()["nombre_modeles_retenus"]
    avec = [m.modele for m in collecteur.choisir_par_regle(t, nombre)[0].retenus]
    bons = collecteur.utilisables(t, nombre)
    sans = list(t[t.modele.isin(bons)].sort_values("score_global", ascending=False).modele[:nombre])
    connus = [m for m in t.modele if m in set(lire_reference().modele)]
    groupes = {g: collecteur.regles_non_respectees(list(g), t) for g in combinations(connus, nombre)}
    peu = [g for g, fautes in groupes.items() if any("supérieure" in x for x in fautes)]
    return {"avec": _resumer_groupe(avec), "sans": _resumer_groupe(sans), "groupe_identique": set(avec) == set(sans), "groupes_possibles": len(groupes),
            "groupes_refuses": sum(bool(x) for x in groupes.values()), "sans_modele_tres_sensible": _resumer_groupe(peu[0]) if peu else None}


# ---------------------------------------------------------------- E1 : le choix des modèles, plusieurs fois

def choix_des_modeles(client: ClientLLM, services) -> dict:
    """Le groupe final est gelé depuis l'étape 6.1. Ici, l'agent choisit de nouveau, pour le comparer à la règle."""
    t, nombre = collecteur.lire_candidats(), charger_config()["nombre_modeles_retenus"]
    services.client = client
    regle = {m.modele for m in collecteur.choisir_par_regle(t, nombre)[0].retenus}
    try:
        s = insister(lambda _: collecteur.demander_selection(services, t, nombre, []))
    except SortieInvalide:
        s = None
    agent = {m.modele for m in s.retenus} if s else None
    return {"accepte": s is not None, "agent": sorted(agent or []), "regle": sorted(regle), "identique": agent == regle}


# ---------------------------------------------------------------- E3 et E4

def pannes() -> dict | None:
    chemin = RESULTATS / "pannes.json"
    if not chemin.exists():
        return None
    d = json.loads(chemin.read_text(encoding="utf-8"))
    comptes = Counter(p["verdict"] for p in d["pannes"])
    return {"date": d["date"], "systeme": d["systeme"], "total": len(d["pannes"]), "reparees": comptes["réparée"], "signalees": comptes["signalée"], "echecs": comptes["échec"],
            "detail": [{"panne": p["panne"], "verdict": p["verdict"]} for p in d["pannes"]]}


def exactitude_des_rapports(dossiers: Sequence[Path]) -> dict:
    """Tous les rapports encore sur cet ordinateur, sans doublon : nombres du texte, puis nombres des tableaux.

    Le PDF est relu : on contrôle seulement des nombres qui y sont vraiment.
    """
    texte, tableaux, vus, ignores, autres_pdf = Releve(), Counter(), set(), Counter(), []
    for dossier in dossiers:
        noms = sorted(p.name for p in dossier.iterdir() if p.is_dir() and any(p.glob("*.pdf"))) if dossier.exists() else []
        for nom, s in lire_plusieurs(noms, dossier / "memoire.sqlite").items():
            e = s.etat
            if not (e.get("brouillon") and e.get("faits") and e.get("pdf")):
                continue
            c = contenu(e)
            if (cle := json.dumps([c.sections, c.annexe], ensure_ascii=False)) in vus:
                continue
            vus.add(cle)
            chemin = dossier / nom / ((e.get("chemins") or {}).get("rapport") or e["pdf"]["brouillon"])
            try:
                reference = reference_de(e)
            except ValueError as x:
                ignores[str(x)] += 1
                continue
            if not chemin.exists() or ecarts_du_pdf(chemin, c):
                autres_pdf.append(nom)                   # un PDF d'avant la dernière mise en page
                continue
            r = controler(dict(c.sections), reference)
            for f in r.fautes:
                f["rapport"] = nom
            texte = texte.ajouter(r)
            vrais = {(f.indicateur, f.zone, f.periode, f.scenario): f for f in reference}
            for f in (Fait.model_validate(x) for x in e["faits"]):
                v = vrais[f.indicateur, f.zone, f.periode, f.scenario]
                bons = valeur_signee(f) == valeur_signee(v) or all(abs(getattr(f, b) - getattr(v, b)) <= 0.0101 for b in ("valeur", "borne_basse", "borne_haute"))
                tableaux.update({"nombres": 3, "conformes": 3 * bons})
    return {"rapports": len(vus) - sum(ignores.values()) - len(autres_pdf), "texte": texte.en_dict(), "tableaux": {"nombres": tableaux["nombres"], "conformes": tableaux["conformes"]},
            "non_compares": dict(ignores), "pdf_plus_anciens": len(autres_pdf)}


# ---------------------------------------------------------------- tout jouer

@dataclass
class Bilan:
    """Ce qui est écrit dans evaluation/resultats/. Rempli au fur et à mesure : un arrêt ne perd rien."""

    contenu: dict = field(default_factory=dict)
    textes: list[tuple[str, dict]] = field(default_factory=list)

    def garder(self, titre: str, textes: Mapping[str, Sequence[str]]) -> None:
        self.textes.append((titre, dict(textes)))


def sans_modele_de_langage(b: Bilan, dossier: Path, dire: Callable[[str], None] = print) -> list[Etude]:
    """Tout ce qui ne demande rien à Gemini."""
    dire("Pipeline fixe, trois demandes")
    fixes = []
    for i, d in enumerate(demandes(), 1):
        e = etudier(d, f"fixe_{i}", dossier)
        fixes.append(e)
        b.contenu.setdefault("fixe", []).append({"demande": e.demande, "plan_faux": ecarts_du_plan(e.etat["plan"], e.attendu), "methodes": e.methodes, "modeles": e.modeles, "faits": len(e.faits),
                                                 "duree_s": e.duree_s, **mesurer(e.textes(), e.reference)})
        b.garder(f"Pipeline fixe, demande {i}", e.textes())
        dire(f"   {i}. {e.demande} : {len(e.faits)} résultats, {e.duree_s:.0f} s")
    dire("Boucle de méthode, barrières et diversité")
    b.contenu["boucle"], b.contenu["diversite"], b.contenu["pannes"] = boucle_de_methode(), regle_de_diversite(), pannes()
    return fixes


def une_serie(b: Bilan, k: int, fixes: list[Etude], dossier: Path, fournisseur, dire: Callable[[str], None] = print) -> int:
    """Une série complète avec le modèle de langage. Renvoie le nombre de vraies requêtes."""
    cache = dossier / f"reponses_{k}"
    services, _ = preparer_services(f"serie_{k}", True, dossier=dossier)
    libre = Carnet(fournisseur, Budget(BUDGET_LIBRE), cache, services.journal)
    serie: dict = {"numero": k, "agents": [], "prompt_seul": [], "prompt_avec_donnees": [], "sans_etiquettes": []}
    requetes = 0
    serie["choix_des_modeles"] = choix_des_modeles(libre, services)
    dire(f"   choix des modèles : {'comme la règle' if serie['choix_des_modeles']['identique'] else 'différent de la règle'}")
    for i, (d, fixe) in enumerate(zip(demandes(), fixes, strict=True), 1):
        e = etudier(d, f"agents_{k}_{i}", dossier, fournisseur, cache)
        parties = e.carnet.budget.utilises
        requetes += parties
        memes = [(f.indicateur, f.zone, f.periode, f.scenario, f.valeur) for f in e.faits] == [(f.indicateur, f.zone, f.periode, f.scenario, f.valeur) for f in fixe.faits]
        serie["agents"].append({"demande": e.demande, "plan_faux": ecarts_du_plan(e.etat["plan"], e.attendu), "methodes": e.methodes, "memes_methodes": e.methodes == fixe.methodes, "memes_nombres": memes,
                                "reponses": len(e.carnet.notes), **mesure_une_fois(dossier, f"agents_{k}_{i}", {"requetes": parties, "duree_s": e.duree_s} if parties else None), "controles": effet_des_controles(e),
                                "auteurs": {n: s["auteur"] for n, s in e.etat["brouillon"].items()}, "grille": noter(libre, e.textes(), e.etat), **mesurer(e.textes(), e.reference)})
        b.garder(f"Agents, série {k}, demande {i}", e.textes())
        dire(f"   {i}. agents : {serie['agents'][-1]['nombres']} nombres, {serie['agents'][-1]['reponses']} réponses de Gemini")
        for cle, titre, textes in (("prompt_seul", "Un seul prompt, sans données", rapport_direct(libre, d["demande"], None)),
                                   ("prompt_avec_donnees", "Un seul prompt, avec les résultats", rapport_direct(libre, d["demande"], fixe.etat)),
                                   ("sans_etiquettes", "Rédacteur sans étiquettes", sans_etiquettes(libre, e.etat))):
            mesures = mesurer(textes, reference_complete(fixe.modeles))
            if cle != "sans_etiquettes":
                mesures["grille"] = noter(libre, textes, fixe.etat)
            serie[cle].append(mesures)
            b.garder(f"{titre}, série {k}, demande {i}", textes)
            dire(f"      {titre.lower()} : {mesures['conforme']} nombre(s) conforme(s) sur {mesures['nombres']}")
    if k == 1:
        for i, fixe in enumerate(fixes):
            b.contenu["fixe"][i]["grille"] = noter(libre, fixe.textes(), fixe.etat)
    b.contenu.setdefault("series", []).append(serie)
    return requetes + libre.budget.utilises


def total(mesures: Sequence[Mapping], cle: str) -> int:
    return sum(len(m[cle]) if isinstance(m[cle], list) else m[cle] for m in mesures)


def systemes(contenu: Mapping) -> dict[str, list[dict]]:
    """Nom du système → toutes ses mesures, toutes séries confondues."""
    series = contenu.get("series") or []
    return {"Agents": [m for s in series for m in s["agents"]], "Pipeline fixe": contenu.get("fixe") or [], "Un prompt, sans données": [m for s in series for m in s["prompt_seul"]],
            "Un prompt, avec les résultats": [m for s in series for m in s["prompt_avec_donnees"]]}


# ---------------------------------------------------------------- les tableaux

def _sur(a: int, b: int) -> str:
    return f"{a} sur {b}" if b else "aucun"


def _ligne(*cases: object) -> str:
    return "| " + " | ".join(str(c) for c in cases) + " |"


def _moyenne(valeurs: Sequence[float | None], decimales: int = 0) -> str:
    presentes = [v for v in valeurs if v is not None]
    return f"{float(np.mean(presentes)):.{decimales}f}".replace(".", ",") if presentes else "non mesuré"


def en_markdown(contenu: Mapping) -> str:
    """Les tableaux de EVALUATION.md. Des comptes, jamais des pourcentages : les nombres sont petits."""
    tous, series = systemes(contenu), contenu.get("series") or []
    noms = [n for n, m in tous.items() if m]
    lignes = [f"Mesuré le {contenu['date']}, {contenu['systeme']}. Trois demandes, {len(series)} série(s) avec le modèle de langage {charger_config()['llm']['modele']}.", "", "### E1 et E2 : quatre façons d'écrire le même rapport", "",
              _ligne("Mesure", *noms), "|---|" + "---|" * len(noms)]

    def rangee(titre: str, f: Callable[[str, list[dict]], str]) -> None:
        lignes.append(_ligne(titre, *(f(n, tous[n]) for n in noms)))
    rangee("Rapports", lambda n, m: str(len(m)))
    rangee("Demandes bien comprises", lambda n, m: _sur(sum(not x["plan_faux"] for x in m), len(m)) if "plan_faux" in m[0] else "sans plan")
    rangee("Nombres du texte conformes", lambda n, m: _sur(total(m, "conforme"), total(m, "nombres")))
    rangee("dont ambigus", lambda n, m: str(total(m, "ambigu")))
    rangee("dont absents de nos calculs", lambda n, m: str(total(m, "absent")))
    rangee("Ordre de grandeur compatible avec nos intervalles", lambda n, m: _sur(total(m, "compatibles"), total(m, "valeurs")))
    rangee("Noms de zone abîmés", lambda n, m: str(total(m, "noms_de_zone_faux")))
    rangee("Désaccords entre modèles signalés", lambda n, m: _sur(total(m, "reserves_dites"), total(m, "reserves_a_dire")))
    rangee("Phrases trop sûres", lambda n, m: str(total(m, "phrases_trop_sures")))
    rangee("Note de relecture, sur 7", lambda n, m: _moyenne([sum(x["grille"].values()) for x in m if x.get("grille")], 1))
    rangee("Mots par rapport", lambda n, m: _moyenne([x["mots"] for x in m]))
    rangee("Réponses du modèle de langage", lambda n, m: _moyenne([x["reponses"] for x in m], 1) if "reponses" in m[0] else "0" if n == "Pipeline fixe" else "1")
    rangee("Durée d'un rapport, en secondes", lambda n, m: _moyenne([x.get("duree_s") for x in m]) if "duree_s" in m[0] else "non mesuré")
    if series:
        a, choix = tous["Agents"], [s["choix_des_modeles"] for s in series]
        lignes += ["", "### E1 : les agents décident-ils autrement que la règle ?", "", _ligne("Décision", "Comme la règle fixe"), "|---|---|",
                   _ligne("Cinq modèles climatiques", _sur(sum(c["identique"] for c in choix), len(choix))), _ligne("Méthode de correction", _sur(total(a, "memes_methodes"), len(a))),
                   _ligne("Nombres du rapport", _sur(total(a, "memes_nombres"), len(a)))]
    if p := contenu.get("pannes"):
        lignes += ["", "### E3 : les six pannes", "", f"Le {p['date']}, {p['systeme']} : {p['total'] - p['echecs']} gérées sur {p['total']}, dont {p['reparees']} réparées et {p['signalees']} signalées dans le PDF."]
    if e4 := contenu.get("exactitude"):
        t, b = e4["texte"], e4["tableaux"]
        lignes += ["", "### E4 : l'exactitude des chiffres", "", f"{e4['rapports']} rapports différents, relus dans leur PDF et comparés au calcul de référence.", "", _ligne("Où", "Nombres conformes"), "|---|---|",
                   _ligne("Texte", _sur(t["conforme"], t["nombres"])), _ligne("Tableaux et annexe", _sur(b["conformes"], b["nombres"])), "",
                   f"Non comparés : {sum(e4['non_compares'].values())} rapport(s) sans référence, {e4['pdf_plus_anciens']} PDF d'une version plus ancienne."]
    lignes += ["", "### E5 : retirer une pièce", "", _ligne("Pièce retirée", "Ce qui change"), "|---|---|"]
    if series:
        c, s = [m["controles"] for m in tous["Agents"]], [m for x in series for m in x["sans_etiquettes"]]
        lignes += [_ligne("Contrôles du texte (gardien et Vérificateur)", f"{_sur(total(c, 'sections_fausses_avant'), total(c, 'sections'))} sections gardent au moins une erreur, {total(c, 'erreurs_avant')} erreurs en tout. "
                                                                      f"Avec les contrôles : {total(c, 'erreurs_apres')}. Remarques de la relecture : {total(c, 'remarques_de_la_relecture')}"),
                   _ligne("Étiquettes : l'agent écrit les nombres", f"{_sur(total(s, 'conforme'), total(s, 'nombres'))} nombres conformes, {_sur(total(s, 'reserves_dites'), total(s, 'reserves_a_dire'))} désaccords signalés")]
        regles = sum((Counter(x["regles"]) for x in c), Counter())
        detail = f"Erreurs trouvées dans les premières versions : {', '.join(f'{REGLES.get(k, k)} {n}' for k, n in regles.most_common()) or 'aucune'}."
    if boucle := contenu.get("boucle"):
        lignes += [_ligne("Boucle de méthode", f"Rien : dans les {boucle['cas']} cas essayés, une méthode passe du premier coup" if not boucle["sans_methode_acceptee"]
                          else f"{len(boucle['sans_methode_acceptee'])} cas sans méthode : {', '.join(boucle['sans_methode_acceptee'])}"),
                   _ligne("Barrières", f"{_sur(len(boucle['barriere_utile']), boucle['cas'])} : la méthode au meilleur score serait une méthode refusée")]
    if d := contenu.get("diversite"):
        texte = "Rien avec nos scores : le groupe est le même" if d["groupe_identique"] else f"Autre groupe : {', '.join(d['sans']['modeles'])}"
        if x := d["sans_modele_tres_sensible"]:
            nombre = {k: f"{v:.1f}".replace(".", ",") for k, v in (("a", d["avec"]["changement"]), ("b", x["changement"]), ("la", d["avec"]["largeur"]), ("lb", x["largeur"]))}
            texte += (f". Avec un groupe sans modèle très sensible, la température maximale en 2081-2100 sous SSP5-8.5 augmenterait de {nombre['b']} °C au lieu de {nombre['a']} °C, "
                      f"et l'intervalle serait large de {nombre['lb']} °C au lieu de {nombre['la']} °C : une incertitude cachée")
        lignes.append(_ligne("Règle de diversité", texte))
    return "\n".join([*lignes, *(["", detail] if series else [])]) + "\n"


def ecrire(b: Bilan, dossier: Path = RESULTATS) -> list[Path]:
    dossier.mkdir(parents=True, exist_ok=True)
    chemins = [dossier / n for n in ("experiences.json", "experiences.md", "experiences_textes.md")]
    textes = "\n".join(f"## {titre}\n\n" + "\n\n".join(f"**{n}.** " + "\n\n".join(ps) for n, ps in t.items()) + "\n" for titre, t in b.textes)
    fautes = [(titre, f) for titre, m in _mesures_nommees(b.contenu) for f in m["fautes"]]
    liste = "".join(f"- {titre} : {f['nombre']}, {f['verdict']}. « {f['phrase']} »\n" for titre, f in fautes)
    for chemin, contenu_ in zip(chemins, (json.dumps(b.contenu, ensure_ascii=False, indent=1) + "\n", en_markdown(b.contenu), f"# Textes des expériences\n\n## Nombres non conformes, à relire\n\n{liste or 'Aucun.'}\n{textes}"), strict=True):
        chemin.write_text(contenu_, encoding="utf-8", newline="\n")
    return chemins


def _mesures_nommees(c: Mapping) -> list[tuple[str, dict]]:
    noms = {"agents": "Agents", "prompt_seul": "Sans données", "prompt_avec_donnees": "Avec les résultats", "sans_etiquettes": "Sans étiquettes"}
    sortie = [(f"Pipeline fixe, demande {i}", m) for i, m in enumerate(c.get("fixe") or [], 1)]
    return sortie + [(f"{noms[k]}, série {s['numero']}, demande {i}", m) for s in c.get("series") or [] for k in noms for i, m in enumerate(s[k], 1)]


def nouveau_bilan(systeme: str) -> Bilan:
    return Bilan({"date": f"{datetime.date.today():%Y-%m-%d}", "systeme": systeme})

"""Les contrats : la forme exacte de ce que les agents s'échangent.

Un contrat garantit la FORME (champs, types, valeurs permises). Il ne garantit pas le SENS :
un score bien écrit peut être faux. Chaque agent contrôle donc aussi le sens, avec les vrais tableaux.

Les messages d'erreur sont en français et précis : ils sont renvoyés au modèle de langage
pour qu'il corrige sa réponse (étape 1.3).
"""
from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from src.config import charger_config

Texte = Annotated[str, StringConstraints(min_length=1)]
IdFait = Annotated[str, StringConstraints(pattern=r"^F\d{3}$")]

ETAPES = ("collecter", "corriger", "evaluer", "rediger", "verifier")
CRITERES = ("scenario_nomme", "periode_et_zone", "incertitude_dite", "pas_de_certitude",
            "pas_de_cause_inventee", "termes_expliques", "langue_claire")
MAX_SOLIDES, MAX_FRAGILES = 4, 3


class Contrat(BaseModel):
    """Base commune. Un champ en trop est ignoré, un champ absent est refusé."""

    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False)


# ---------------------------------------------------------------- valeurs permises

def zones_permises() -> list[str]:
    """Zones de config.yaml, plus « maroc_entier » si un contour a été choisi."""
    c = charger_config()
    return [*c["zones"], *(["maroc_entier"] if c.get("contour_maroc") else [])]


def reglages_permis() -> list[str]:
    """Réglages que le Downscaler peut essayer, écrits « nom=valeur »."""
    alternatives = charger_config()["downscaling"]["alternatives"]
    return [f"{nom}={valeur}" for nom, valeurs in alternatives.items() for valeur in valeurs]


def variable_de(indicateur: str) -> str:
    """Variable dont dépend un indicateur : TX35 → tasmax."""
    for variable, codes in charger_config()["indicateurs_par_variable"].items():
        if indicateur in codes:
            return variable
    raise ValueError(f"Indicateur inconnu : « {indicateur} ».")


def _verifier_liste(nom: str, valeurs: list[str], permises: list[str]) -> list[str]:
    """Valeurs connues seulement. Les doublons exacts sont retirés, l'ordre est gardé."""
    inconnues = [v for v in valeurs if v not in permises]
    if inconnues:
        raise ValueError(f"{nom} : valeurs inconnues {inconnues}. Valeurs permises : {list(permises)}.")
    return list(dict.fromkeys(valeurs))


def chiffres_libres(texte: str) -> list[str]:
    """Nombres écrits par le modèle de langage alors qu'ils devraient être des étiquettes {{F012}}.

    Sont permis : étiquettes, années des périodes, noms de scénarios, d'indicateurs, de modèles, ERA5, CMIP6,
    et le seuil de 35 °C quand il est nommé comme un seuil : « au-dessus de 35 °C ».
    """
    c = charger_config()
    annees = {str(a) for p in (c["periodes"]["passe"], *c["periodes"]["futurs"].values()) for a in p}
    noms = [*c["modeles_candidats"], *(i for codes in c["indicateurs_par_variable"].values() for i in codes), "ERA5", "CMIP6"]
    texte = re.sub(r"\{\{F\d{3}\}\}", " ", texte)
    texte = re.sub(r"\bssp\s?(?:[1-5]-?\d(?:\.\d|\d))(?!\d)", " ", texte, flags=re.I)
    for nom in sorted(noms, key=len, reverse=True):
        texte = re.sub(rf"(?<!\w){re.escape(nom)}(?!\w)", " ", texte)
    texte = re.sub(r"\b(au-dessus de|plus de|dépass\w+|supérieures? à|le seuil de|atteign\w+)([\s\u00a0])35[\s\u00a0]?°C", r"\1", texte, flags=re.I)
    return [n for n in re.findall(r"\d+(?:[.,]\d+)?", texte) if n not in annees]


def _sans_chiffre(texte: str) -> str:
    trouves = chiffres_libres(texte)
    if trouves:
        raise ValueError(f"Chiffres interdits {trouves} : utilise l'étiquette d'un fait, comme {{{{F012}}}}.")
    return texte


# ---------------------------------------------------------------- Superviseur

class Plan(Contrat):
    """Plan de travail tiré de la demande."""

    hors_perimetre: bool
    raison_hors_perimetre: str
    zones: list[str]
    variables: list[str]
    scenarios: list[str]
    periodes: list[str]
    indicateurs: list[str]
    etapes: list[str]
    hypotheses: list[str]
    justification: Texte

    @model_validator(mode="after")
    def _controler(self) -> Plan:
        c = charger_config()
        listes = {"zones": zones_permises(), "variables": c["variables"], "scenarios": c["scenarios"],
                  "periodes": list(c["periodes"]["futurs"]), "etapes": list(ETAPES),
                  "indicateurs": [i for codes in c["indicateurs_par_variable"].values() for i in codes]}
        if self.hors_perimetre:
            if not self.raison_hors_perimetre:
                raise ValueError("hors_perimetre est vrai : raison_hors_perimetre est obligatoire.")
            for nom in listes:                      # rien à calculer : on vide tout, quoi que dise la réponse
                setattr(self, nom, [])
            return self
        for nom, permises in listes.items():
            valeurs = _verifier_liste(nom, getattr(self, nom), permises)
            if not valeurs:
                raise ValueError(f"{nom} : la liste est vide. Valeurs permises : {permises}.")
            setattr(self, nom, valeurs)
        if self.etapes != list(ETAPES):
            raise ValueError(f"etapes : les cinq étapes sont obligatoires, dans cet ordre : {list(ETAPES)}.")
        for i in self.indicateurs:
            if variable_de(i) not in self.variables:
                raise ValueError(f"indicateurs : {i} demande la variable {variable_de(i)}, absente de variables.")
        for v in self.variables:
            if v not in {variable_de(i) for i in self.indicateurs}:
                raise ValueError(f"indicateurs : aucun indicateur pour la variable {v}. "
                                 f"Possibles : {c['indicateurs_par_variable'][v]}.")
        return self


class DecisionImprevu(Contrat):
    """Décision du Superviseur devant un problème que les règles ne prévoient pas."""

    action: Literal["continuer_avec_alerte", "reessayer_etape", "arreter"]
    raison: Texte
    alerte_pour_le_rapport: str

    @model_validator(mode="after")
    def _controler(self) -> DecisionImprevu:
        if self.action == "continuer_avec_alerte" and not self.alerte_pour_le_rapport:
            raise ValueError("continuer_avec_alerte : alerte_pour_le_rapport est obligatoire, le lecteur doit savoir.")
        return self


# ---------------------------------------------------------------- Collecteur

class ModeleRetenu(Contrat):
    modele: Texte
    score_cite: float
    raison: Texte


class ModeleCite(Contrat):
    modele: Texte
    raison: Texte


class SelectionModeles(Contrat):
    """Modèles retenus, remplaçants et écartés.

    Le nombre exact et les règles métier (institut, sensibilité, rang) sont contrôlés par le Collecteur :
    le socle travaille avec un seul modèle, la cible avec cinq.
    """

    retenus: list[ModeleRetenu] = Field(min_length=1)
    remplacants: list[ModeleCite]
    ecartes: list[ModeleCite]
    reserve: str

    @model_validator(mode="after")
    def _controler(self) -> SelectionModeles:
        noms = [m.modele for m in (*self.retenus, *self.remplacants, *self.ecartes)]
        _verifier_liste("modeles", noms, list(charger_config()["modeles_candidats"]))
        doublons = sorted({n for n in noms if noms.count(n) > 1})
        if doublons:
            raise ValueError(f"Modèles cités deux fois : {doublons}. Un modèle est retenu, remplaçant ou écarté.")
        return self


# ---------------------------------------------------------------- Downscaler

class ScoresCites(Contrat):
    model_config = ConfigDict(str_strip_whitespace=True, allow_inf_nan=False, populate_by_name=True)
    global_: float = Field(alias="global")          # « global » est un mot réservé de Python
    ecart_signal: float


class MethodeEcartee(Contrat):
    methode: Texte
    raison: Texte


class ChoixMethode(Contrat):
    """Méthode principale pour une variable, ou demande d'un nouvel essai."""

    action: Literal["choisir", "reessayer"]
    variable: str
    methode: str
    reglage: str | None
    scores_cites: ScoresCites
    raison: Texte
    methodes_ecartees: list[MethodeEcartee]
    reserve: str

    @field_validator("reglage")
    @classmethod
    def _vide_devient_nul(cls, v: str | None) -> str | None:
        return None if v is None or v.lower() in ("", "null", "none", "aucun") else v

    @model_validator(mode="after")
    def _controler(self) -> ChoixMethode:
        c = charger_config()
        _verifier_liste("variable", [self.variable], c["variables"])
        ecartees = [m.methode for m in self.methodes_ecartees]
        _verifier_liste("methode", [self.methode, *ecartees], c["methodes"])
        if self.reglage is not None:
            _verifier_liste("reglage", [self.reglage], reglages_permis())
        if self.action == "reessayer" and self.reglage is None:
            raise ValueError(f"action reessayer : reglage est obligatoire. Permis : {reglages_permis()}.")
        if self.action == "choisir" and self.methode in ecartees:
            raise ValueError(f"{self.methode} est à la fois choisie et écartée.")
        return self


# ---------------------------------------------------------------- Évaluateur

class SourceIncertitude(Contrat):
    variable: str
    periode: str
    source_dominante: Texte
    explication: Texte

    @model_validator(mode="after")
    def _controler(self) -> SourceIncertitude:
        c = charger_config()
        _verifier_liste("variable", [self.variable], c["variables"])
        _verifier_liste("periode", [self.periode], list(c["periodes"]["futurs"]))
        _sans_chiffre(self.explication)
        return self


class MessageSolide(Contrat):
    faits: list[IdFait] = Field(min_length=1)
    message: Texte

    @field_validator("message")
    @classmethod
    def _message(cls, v: str) -> str:
        return _sans_chiffre(v)


class MessageFragile(MessageSolide):
    pourquoi: Texte

    @field_validator("pourquoi")
    @classmethod
    def _pourquoi(cls, v: str) -> str:
        return _sans_chiffre(v)


class BilanIncertitude(Contrat):
    """Ce qui est solide, ce qui est fragile, et pourquoi."""

    sources: list[SourceIncertitude]
    messages_solides: list[MessageSolide] = Field(max_length=MAX_SOLIDES)
    messages_fragiles: list[MessageFragile] = Field(max_length=MAX_FRAGILES)
    avertissements: list[Texte]

    @field_validator("avertissements")
    @classmethod
    def _avertissements(cls, v: list[str]) -> list[str]:
        return [_sans_chiffre(a) for a in v]


# ---------------------------------------------------------------- Rédacteur et Vérificateur

class Section(Contrat):
    """Une section du rapport. Le contrôle fin du texte se fait à l'étape 5.1."""

    titre_section: Texte
    paragraphes: list[Texte] = Field(min_length=1)
    faits_utilises: list[IdFait]


class ErreurTexte(Contrat):
    section: Texte
    critere: Texte
    phrase: Texte
    correction: Texte


class GrilleVerification(Contrat):
    """Notes 0 ou 1 du Vérificateur : section → critère → note."""

    grille: dict[str, dict[str, Literal[0, 1]]] = Field(min_length=1)
    erreurs: list[ErreurTexte]

    @model_validator(mode="after")
    def _controler(self) -> GrilleVerification:
        for section, notes in self.grille.items():
            _verifier_liste(f"critères de « {section} »", list(notes), list(CRITERES))
            absents = [c for c in CRITERES if c not in notes]
            if absents:
                raise ValueError(f"Section « {section} » : critères absents {absents}.")
        for e in self.erreurs:
            _verifier_liste("erreurs, section", [e.section], list(self.grille))
            _verifier_liste("erreurs, critere", [e.critere], list(CRITERES))
        return self


# ---------------------------------------------------------------- Faits, créés par le code seulement

class Fait(Contrat):
    """Un résultat chiffré. Aucun modèle de langage n'en crée : c'est la seule source de nombres du rapport.

    Avec un seul modèle mondial : pas d'intervalle et pas d'accord (None), étiquette « un_seul_modele ».
    """

    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)

    id: IdFait
    indicateur: str
    zone: str
    periode: str
    scenario: str
    valeur: float
    borne_basse: float | None
    borne_haute: float | None
    unite: Literal["°C", "jours", "%", "mm"]
    accord: str | None = Field(pattern=r"^\d+/\d+$")          # « 4/5 » : 4 modèles sur 5 ont le même signe
    etiquette: Literal["solide", "moyen", "fragile", "un_seul_modele"]
    formule_autorisee: Texte

    @model_validator(mode="after")
    def _controler(self) -> Fait:
        c = charger_config()
        variable_de(self.indicateur)
        _verifier_liste("zone", [self.zone], zones_permises())
        _verifier_liste("periode", [self.periode], list(c["periodes"]["futurs"]))
        _verifier_liste("scenario", [self.scenario], c["scenarios"])
        sans = [self.borne_basse is None, self.borne_haute is None, self.accord is None]
        seul = self.etiquette == "un_seul_modele"
        if any(sans) != seul or all(sans) != seul:
            raise ValueError(f"{self.id} : bornes et accord sont absents ensemble, et seulement avec un seul modèle.")
        if not seul:
            if self.borne_basse > self.borne_haute:
                raise ValueError(f"{self.id} : la borne basse dépasse la borne haute.")
            memes, total = map(int, self.accord.split("/"))
            if not 0 < memes <= total:
                raise ValueError(f"{self.id} : accord impossible « {self.accord} ».")
        return self


# Quel contrat pour quel prompt : utilisé par les agents et par les tests.
CONTRAT_DU_PROMPT = {
    "superviseur": Plan,
    "superviseur_imprevu": DecisionImprevu,
    "collecteur": SelectionModeles,
    "downscaler": ChoixMethode,
    "evaluateur": BilanIncertitude,
    "redacteur": Section,
    "verificateur": GrilleVerification,
}

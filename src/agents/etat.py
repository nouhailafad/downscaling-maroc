"""L'état partagé : la seule chose que les agents se transmettent.

Il est petit, et fait seulement de textes, nombres, listes et dictionnaires. Jamais un tableau de données :
on y met son chemin. LangGraph le sauvegarde dans un fichier SQLite après chaque nœud.
"""
from __future__ import annotations

from typing import Annotated, TypedDict

MODELES_MINIMUM = 3                               # en dessous, un ensemble réduit ne veut plus rien dire
STATUTS_FINAUX = ("publie", "refuse", "hors_perimetre", "arrete")


def ajouter(anciens: list[str] | None, nouveaux: list[str] | None) -> list[str]:
    """Ajoute sans effacer et sans répéter : une alerte notée ne peut plus disparaître."""
    return list(dict.fromkeys([*(anciens or []), *(nouveaux or [])]))


def completer(ancien: dict | None, nouveau: dict | None) -> dict:
    """Met à jour quelques clés et garde les autres."""
    return {**(ancien or {}), **(nouveau or {})}


class Etat(TypedDict, total=False):
    """Un champ absent, ou None, veut dire « pas encore fait ». Le routage repose sur cette règle."""

    id_execution: str
    demande: str
    options: dict                                    # {"sans_llm": bool, "hors_ligne": bool, "modeles": [str]}
    statut: str                                      # en_cours, attente, ou l'un des STATUTS_FINAUX
    message: str                                     # phrase affichée à la fin
    plan: dict | None                                # contrat Plan
    selection: dict | None                           # contrat SelectionModeles
    modeles_casses: Annotated[list[str], ajouter]    # découverts pendant l'exécution
    choix_methodes: dict | None                      # variable → contrat ChoixMethode
    scores: dict | None                              # variable → tableau des méthodes, pour l'affichage
    reglages_essayes: dict                           # variable → réglages déjà demandés, le dernier est à calculer
    chemins: Annotated[dict, completer]              # nom → chemin d'un fichier
    faits: list[dict] | None                         # contrats Fait
    incertitude: list[dict] | None                   # parts de variance, une ligne par variable et par période
    bilan: dict | None                               # contrat BilanIncertitude, et son auteur
    brouillon: dict | None                           # section → contrat Section
    verification: dict | None                        # contrat GrilleVerification
    a_corriger: list[dict] | None                    # erreurs que le Rédacteur doit traiter à son prochain passage
    pdf: dict | None                                 # brouillon, cartes, et empreinte du contenu montré à l'humain
    valide_par: str
    decision_humaine: str | None                     # approuver, corriger, refuser
    commentaire_humain: str
    essais: Annotated[dict, completer]               # boucle → nombre de nouveaux essais
    appels_llm: int
    alertes: Annotated[list[str], ajouter]
    erreur: dict | None                              # {"etape", "type", "message"} : un nœud a échoué


_REDUCTEURS = {"alertes": ajouter, "modeles_casses": ajouter, "chemins": completer, "essais": completer}


def appliquer(etat: Etat, maj: dict) -> Etat:
    """L'état après une mise à jour, calculé comme LangGraph le fera."""
    return {**etat, **{c: _REDUCTEURS[c](etat.get(c), v) if c in _REDUCTEURS else v for c, v in maj.items()}}


def fusionner(*majs: dict) -> dict:
    """Réunit plusieurs mises à jour en une seule. Les alertes s'ajoutent, le reste est remplacé par la dernière."""
    total: dict = {}
    for maj in majs:
        total = appliquer(total, maj)
    return total

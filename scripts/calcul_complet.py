"""Le calcul final : choix gelé, scores, puis tous les changements futurs. Se reprend où il s'est arrêté.

python scripts/calcul_complet.py              tout
python scripts/calcul_complet.py --sans-llm   le choix des modèles par la règle par défaut
python scripts/calcul_complet.py --rechoisir  redemande les modèles à l'agent (avant les résultats seulement)

Ordre : 1. protocole gelé ; 2. modèles choisis par l'agent, puis enregistrés ; 3. validations ; 4. méthodes choisies par l'agent ;
5. indicateurs du futur ; 6. comparaison avec le même calcul fait sur un autre ordinateur.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import shutil
import sys
import time

import _commun  # noqa: F401
import numpy as np
import pandas as pd
import psutil

from src.agents import collecteur, downscaler
from src.agents.contrats import ETAPES, Plan
from src.agents.lancement import preparer_services
from src.agents.superviseur import Services
from src.config import RACINE, charger_config, dossier_donnees
from src.rapport.faits import valeurs_des_modeles
from src.science import bcsd
from src.science.choix import choisir_par_regle
from src.science.gel import verifier_gel
from src.science.indices import calculer_indices
from src.science.validation import REFERENCE, tableau_scores, valider

METHODES = ("EQM", "QDM", "BCSD")
ESPACE_MINIMUM_GO = 6
REFERENCE_CSV = RACINE / "evaluation" / "changements_reference.csv"
TOLERANCE = 0.1
JOURNAL = RACINE / "executions" / "calcul_complet.csv"


def choisir_les_modeles(sans_llm: bool, rechoisir: bool) -> dict | None:
    """La sélection enregistrée, ou celle de l'agent si c'est la première fois."""
    if not rechoisir and (gardee := collecteur.selection_gelee()):
        print(f"Sélection déjà enregistrée le {gardee['date']}, origine : {gardee['origine']}.")
        return gardee["selection"]
    services, alertes = preparer_services(f"selection_finale_{datetime.datetime.now():%Y%m%d_%H%M%S}", sans_llm)
    maj = collecteur.collecter({"options": {"rechoisir": True}}, services)
    alertes += maj["alertes"]
    par_regle = sans_llm or any("règle par défaut" in a or "indisponible" in a for a in alertes)
    if par_regle and not sans_llm:
        print("[ERREUR] L'agent n'a pas donné de sélection acceptée. Réessaie, ou ajoute --sans-llm.")
        for a in alertes:
            print(f"  {a}")
        return None
    collecteur.geler_selection(maj["selection"], "règle par défaut" if par_regle else "agent Collecteur")
    print(f"Sélection enregistrée : {collecteur.SELECTION_FINALE.relative_to(RACINE).as_posix()}")
    return maj["selection"]


def fichiers_en_cache() -> set[str]:
    return {p.name for d in ("corrige", "indices") for p in (dossier_donnees() / d).glob("*") if p.suffix != ".tmp"}


def choisir_les_methodes(services: Services, retenus: list[str]) -> bool:
    """Scores des modèles retenus, puis une méthode par variable, choisie par l'agent Downscaler. Vrai si tout s'est bien passé."""
    print("\nSCORES DES MODÈLES RETENUS")
    ok = True
    for v in charger_config()["variables"]:
        t = tableau_scores(v, retenus)
        for r in t.to_dict("records"):
            print(f"  {v:7} {r['methode']:14} global {r['global']:5.2f} | signal {r['ecart_signal']:6.2f} | {r['barrieres']}")
        choix, _, alertes = downscaler.decider(services, t, v, len(retenus), [])
        for a in [*t.attrs["alertes"], *alertes]:
            print(f"  [ALERTE] {a}")
        ok &= choix is not None and not t.attrs["alertes"]
        print(f"  MÉTHODE pour {v} : {choix.methode if choix else 'aucune'} | règle par défaut : {choisir_par_regle(t, v).methode}")
    return ok


def executer_taches(titre: str, taches: list[tuple[str, object]]) -> None:
    """Une ligne à l'écran et dans le journal après chaque tâche. Tout est en cache : relancer ne refait rien."""
    print(f"\n== {titre} : {len(taches)} tâches", flush=True)
    avant = fichiers_en_cache()
    debut, processus = time.monotonic(), psutil.Process()
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a", encoding="utf-8", newline="") as f:
        for i, (nom, tache) in enumerate(taches, 1):
            t0 = time.monotonic()
            tache()
            duree = time.monotonic() - t0
            reste = (time.monotonic() - debut) / i * (len(taches) - i)
            print(f"  {i:3}/{len(taches)}  {nom:34} {duree:6.1f} s | reste environ {reste / 60:4.1f} min | mémoire {processus.memory_info().rss / 1e9:.1f} Go", flush=True)
            csv.writer(f, delimiter=";").writerow([f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}", titre, nom, f"{duree:.1f}"])
            f.flush()
    print(f"  Fichiers calculés cette fois : {len(fichiers_en_cache() - avant)}. Le reste était déjà prêt.", flush=True)


def tous_les_changements(modeles: list[str]) -> pd.DataFrame:
    """modèle × méthode × indicateur × zone × période × scénario → changement."""
    c = charger_config()
    lignes = []
    for methode in METHODES:
        plan = Plan(hors_perimetre=False, raison_hors_perimetre="", zones=list(c["zones"]), variables=c["variables"], scenarios=c["scenarios"],
                    periodes=list(c["periodes"]["futurs"]), indicateurs=[i for v in c["indicateurs_par_variable"].values() for i in v], etapes=list(ETAPES), hypotheses=[], justification="Calcul complet : tout le périmètre.")
        valeurs = valeurs_des_modeles(plan, modeles, {v: {"methode": methode, "reglage": None} for v in c["variables"]})
        lignes += [(m, methode, *cle, round(x, 2), unite) for cle, par_modele in valeurs.items() for (m, _), (x, unite) in par_modele.items()]
    return pd.DataFrame(lignes, columns=["modele", "methode", "indicateur", "zone", "periode", "scenario", "changement", "unite"])


def comparer(t: pd.DataFrame) -> bool:
    """Double contrôle : le même calcul, fait sur un autre ordinateur."""
    if not REFERENCE_CSV.exists():
        t.to_csv(REFERENCE_CSV, index=False, lineterminator="\n")
        print(f"Référence écrite : {REFERENCE_CSV.name}, {len(t)} valeurs")
        return True
    cles = ["modele", "methode", "indicateur", "zone", "periode", "scenario"]
    ref = pd.read_csv(REFERENCE_CSV)
    communs = sorted(set(t.modele) & set(ref.modele))
    if autres := sorted(set(t.modele) ^ set(ref.modele)):
        print(f"Modèles présents d'un seul côté, non comparés : {', '.join(autres)}")
    if not communs:
        print("[ERREUR] Aucun modèle commun avec la référence.")
        return False
    deux = t[t.modele.isin(communs)].merge(ref[ref.modele.isin(communs)], on=cles, suffixes=("", "_ref"), how="outer", indicator=True)
    seuls = int((deux["_merge"] != "both").sum())
    ecart = (deux.changement - deux.changement_ref).abs()
    print(f"Comparées : {len(deux)} valeurs | présentes d'un seul côté : {seuls} | identiques à 0,01 près : {np.mean(ecart <= 0.0101):.0%} | plus grand écart : {ecart.max():.2f}")
    if ecart.max() > TOLERANCE:
        print(deux.assign(ecart=ecart).nlargest(5, "ecart")[[*cles, "changement", "changement_ref"]].to_string(index=False))
    return seuls == 0 and ecart.max() <= TOLERANCE


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--sans-llm", action="store_true")
    p.add_argument("--rechoisir", action="store_true")
    a = p.parse_args()
    c, debut = charger_config(), time.monotonic()
    if not bcsd.disponible():
        print("[ERREUR] BCSD n'est pas installée. Lance d'abord : python scripts/installer_bcsd.py")
        return 1
    print(f"Protocole gelé le {c['protocole_gele']['date']}, empreinte {verifier_gel()} : inchangé")
    libre = shutil.disk_usage(dossier_donnees()).free / 1e9
    print(f"Espace libre : {libre:.0f} Go")
    if libre < ESPACE_MINIMUM_GO:
        print(f"[ERREUR] Il faut au moins {ESPACE_MINIMUM_GO} Go libres.")
        return 1

    selection = choisir_les_modeles(a.sans_llm, a.rechoisir)
    if selection is None:
        return 1
    retenus, reserve = ([m["modele"] for m in selection[k]] for k in ("retenus", "remplacants"))
    print(f"Retenus : {', '.join(retenus)}\nRemplaçants : {', '.join(reserve)}")
    fautes = collecteur.regles_non_respectees(retenus, collecteur.lire_candidats())
    for f in fautes:
        print(f"[ERREUR] {f}")
    if fautes:
        return 1

    tous = [*retenus, *reserve]
    executer_taches("Validations", [(f"{m} {v} {k}", lambda m=m, v=v, k=k: valider(m, v, k)) for m in tous for v in c["variables"] for k in (REFERENCE, *METHODES)])
    services, alertes = preparer_services(f"methodes_finales_{datetime.datetime.now():%Y%m%d_%H%M%S}", a.sans_llm)
    for x in alertes:
        print(f"[ALERTE] {x}")
    if not choisir_les_methodes(services, retenus):
        print("[ERREUR] Une méthode manque dans la comparaison. Pour BCSD : python scripts/installer_bcsd.py")
        return 1

    executer_taches("Indicateurs du passé et des quatre futurs", [(f"{m} {v} {k}", lambda m=m, v=v, k=k: calculer_indices(m, v, k, etendue="zones"))
                                                                  for m in tous for v in c["variables"] for k in METHODES])
    print("\nDOUBLE CONTRÔLE")
    conforme = comparer(tous_les_changements(tous))
    print(f"\n{'CALCUL COMPLET TERMINÉ' if conforme else 'ÉCHEC : les deux calculs sont différents'} en {(time.monotonic() - debut) / 60:.1f} min")
    return int(not conforme)


if __name__ == "__main__":
    raise SystemExit(main())

"""Le registre : une ligne par exécution terminée, publiée ou non. Il répond à « qui a validé quoi, et quand ? »."""
from __future__ import annotations

import csv
import datetime
import io
import os
from pathlib import Path

from src.agents.etat import STATUTS_FINAUX, Etat

COLONNES = ("id", "date", "demande", "statut", "valide_par", "commentaire", "modeles", "methodes", "faits", "appels_llm", "nouveaux_essais", "alertes", "empreinte", "pdf")


def ligne(etat: Etat) -> dict:
    return {
        "id": etat["id_execution"], "date": f"{datetime.datetime.now():%Y-%m-%d %H:%M}", "demande": " ".join(etat["demande"].split()), "statut": etat["statut"],
        "valide_par": etat.get("valide_par") or "", "commentaire": " ".join((etat.get("commentaire_humain") or "").split()),
        "modeles": ", ".join(m["modele"] for m in (etat.get("selection") or {}).get("retenus", [])),
        "methodes": ", ".join(f"{v} : {c['methode']}" for v, c in (etat.get("choix_methodes") or {}).items()),
        "faits": len(etat.get("faits") or []), "appels_llm": etat.get("appels_llm", 0), "nouveaux_essais": sum((etat.get("essais") or {}).values()),
        "alertes": len(etat.get("alertes", [])), "empreinte": (etat.get("pdf") or {}).get("empreinte", ""), "pdf": (etat.get("chemins") or {}).get("rapport", ""),
    }


def lire_registre(chemin: Path) -> list[dict]:
    if not chemin.exists():
        return []
    return list(csv.DictReader(io.StringIO(chemin.read_text(encoding="utf-8-sig")), delimiter=";"))


def noter(etat: Etat, chemin: Path) -> bool:
    """Ajoute l'exécution finie. Une seule ligne par identifiant. Faux si le fichier est ouvert dans Excel."""
    if etat.get("statut") not in STATUTS_FINAUX:
        return False
    lignes = [x for x in lire_registre(chemin) if x["id"] != etat["id_execution"]]
    texte = io.StringIO()
    w = csv.DictWriter(texte, COLONNES, delimiter=";", lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    w.writerows([*lignes, ligne(etat)])
    provisoire = chemin.with_suffix(f".{os.getpid()}.tmp")
    try:
        chemin.parent.mkdir(parents=True, exist_ok=True)
        provisoire.write_text(texte.getvalue(), encoding="utf-8-sig", newline="")
        os.replace(provisoire, chemin)
    except PermissionError:
        return False
    finally:
        provisoire.unlink(missing_ok=True)
    return True

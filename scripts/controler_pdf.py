"""Relit les derniers PDF validés et les compare à ce que le système a calculé.

python scripts/controler_pdf.py        le dernier
python scripts/controler_pdf.py 3      les trois derniers
"""
from __future__ import annotations

import sys

import _commun  # noqa: F401

from src.agents import lancement
from src.agents.contrats import chiffres_libres
from src.agents.demandes import en_clair
from src.agents.redacteur import RIEN_A_DIRE
from src.agents.verificateur import erreurs_du_code
from src.agents.registre import lire_registre
from src.config import RACINE
from src.rapport.assemblage import Contenu, contenu, empreinte
from src.rapport.controle import phrases
from src.rapport.faits import ETIQUETTE
from src.rapport.pdf import ecarts_du_pdf


def defauts_de_texte(c: Contenu) -> list[str]:
    """Les défauts déjà vus dans un rapport ne doivent pas revenir."""
    textes = [*c.hypotheses, *(p for _, x in c.sections for p in x)]
    sortie = [f"nom technique dans le texte : {t}" for t in textes if en_clair(t) != t]
    sortie += [f"phrase inutile : {p}" for t in textes for p in phrases(t) if RIEN_A_DIRE.match(p)]
    return sortie + [f"répétition : {t}" for t in textes if "source principale qui" in t]


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    nombre = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    publies = [x for x in lire_registre(RACINE / "executions" / "registre.csv") if x["statut"] == "publie"][-nombre:]
    if len(publies) < nombre:
        print(f"[ERREUR] {len(publies)} rapport(s) validé(s) dans le registre, {nombre} demandé(s).")
        return 1
    bons, defauts = 0, 0
    for x in publies:
        etat = lancement.lire(x["id"]).etat
        c, chemin = contenu(etat), RACINE / "executions" / x["id"] / x["pdf"]
        problemes = ecarts_du_pdf(chemin, c)
        if empreinte(c) != x["empreinte"]:
            problemes.append("l'empreinte du registre est différente")
        texte = defauts_de_texte(c)
        texte += [f"phrase refusée par le gardien : {x['phrase']} {x['correction']}" for x in erreurs_du_code(etat)]
        defauts += len(texte)
        problemes += texte
        libres = [n for s in etat["brouillon"].values() for p in s["paragraphes"] for n in chiffres_libres(p)]
        problemes += [f"chiffre qui ne vient pas d'un fait : {n}" for n in libres]
        cites = sum(len(ETIQUETTE.findall(p)) for s in etat["brouillon"].values() for p in s["paragraphes"])
        auteurs = [s["auteur"] for s in etat["brouillon"].values()]
        print(f"{x['id']} : {chemin.stat().st_size // 1024} Ko, {len(c.annexe)} faits, {cites} nombres placés par le code, "
              f"{auteurs.count('agent')} section(s) sur {len(auteurs)} écrites par l'agent, validé par {x['valide_par'] or 'un relecteur humain'}")
        for p in problemes:
            print(f"   [PROBLÈME] {p}")
        bons += not problemes
    print(f"\nDéfauts de texte connus : {defauts}")
    print(f"PDF CONFORMES : {bons} sur {nombre}" if bons == nombre else f"ÉCHEC : {bons} PDF conforme(s) sur {nombre}")
    return int(bons < nombre)


if __name__ == "__main__":
    raise SystemExit(main())

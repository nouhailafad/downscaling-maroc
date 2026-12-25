"""Les faits d'une exécution, et le gardien essayé sur de vraies phrases. Aucun appel à Gemini.

python scripts/montrer_faits.py                         les faits de la dernière exécution
python scripts/montrer_faits.py --id ID
python scripts/montrer_faits.py --phrase "À Agadir, la pluie augmente de {{F009}}."
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter

import _commun  # noqa: F401

from src.agents import lancement
from src.agents.contrats import Fait, Section
from src.config import charger_config
from src.rapport.controle import controler_texte
from src.rapport.faits import ETIQUETTE, SCENARIOS, afficher, faits_de_section, mode_emploi, remplacer_etiquettes, sens
from src.science.indices import NOMS


def essayer(phrase: str, faits: list[Fait], attendu: bool | None = None) -> bool:
    """Montre la phrase, puis son texte final ou les erreurs. Renvoie vrai si le résultat est celui attendu."""
    erreurs = controler_texte({"essai": Section(titre_section="Essai", paragraphes=[phrase], faits_utilises=[])}, faits)
    print(f"\n  {phrase}")
    if erreurs:
        for e in erreurs:
            print(f"    REFUSÉE, {e.regle} : {e.message}")
    else:
        print(f"    ACCEPTÉE → {remplacer_etiquettes(phrase, faits)}")
    return attendu is None or attendu == (not erreurs)


def demonstration(faits: list[Fait]) -> int:
    """Une phrase juste, puis cinq façons de la rendre fausse. Renvoie le nombre de surprises."""
    f = next((x for x in faits if sens(x) in ("hausse", "baisse") and x.etiquette in ("solide", "un_seul_modele")), None)
    if f is None:
        print("Aucun fait clair : démonstration impossible.")
        return 1
    zone, e = charger_config()["zones"][f.zone]["nom"], f"{{{{{f.id}}}}}"
    verbe, inverse = ("augmente", "diminue") if sens(f) == "hausse" else ("diminue", "augmente")
    autre_zone = next(d["nom"] for z, d in charger_config()["zones"].items() if z != f.zone)
    debut, quoi, fin = f"Dans la zone {zone}, sous {SCENARIOS[f.scenario]}, ", f"l'indicateur « {NOMS[f.indicateur].lower()} »", f"en {f.periode}."
    cas = [(f"{debut}{quoi} {verbe} de {e} {fin}", True), (f"{debut}{quoi} {inverse} de {e} {fin}", False),
           (f"Dans la zone {autre_zone}, sous {SCENARIOS[f.scenario]}, {quoi} {verbe} de {e} {fin}", False),
           (f"{debut}{quoi} {verbe} de 12 % {fin}", False), (f"{debut}{quoi} {verbe} deux fois plus {fin}", False),
           (f"{debut}{quoi} va changer de façon certaine {fin}", False)]
    print("\nLE GARDIEN SUR SIX PHRASES")
    return sum(not essayer(phrase, faits, attendu) for phrase, attendu in cas)


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("--id")
    p.add_argument("--phrase")
    a = p.parse_args()
    try:
        etat = lancement.lire(a.id or lancement.derniere()).etat
    except ValueError as e:
        print(f"[ERREUR] {e}")
        return 1
    faits = [Fait.model_validate(f) for f in etat.get("faits") or []]
    if not faits:
        print("Cette exécution n'a pas de faits. Lance : python scripts/lancer.py \"ta question\"")
        return 1
    noms = charger_config()["zones"]
    if a.phrase:
        for i in dict.fromkeys(ETIQUETTE.findall(a.phrase)):
            for f in faits:
                if f.id == i:
                    print(f"{f.id} : {NOMS[f.indicateur]}, {noms[f.zone]['nom']}, {f.periode}, {SCENARIOS[f.scenario]}")
        essayer(a.phrase, faits)
        return 0
    print(f"Demande : {etat['demande']}\nModèles : {', '.join(m['modele'] for m in etat['selection']['retenus'])}\n")
    print(f"{'Id':5} {'Zone':21} {'Indicateur':34} {'Période':10} {'Scénario':9} {'Accord':6} {'Étiquette':14} Valeur")
    for f in faits:
        print(f"{f.id:5} {noms[f.zone]['nom']:21} {NOMS[f.indicateur]:34} {f.periode:10} {SCENARIOS[f.scenario]:9} {f.accord or '-':6} {f.etiquette:14} "
              f"{ {'hausse': '+ ', 'baisse': '− '}.get(sens(f), '') }{afficher(f)}")
    print(f"\n{len(faits)} faits : " + ", ".join(f"{n} {e.replace('_', ' ')}" for e, n in Counter(f.etiquette for f in faits).items()))
    for section in ("temperature", "pluie"):
        if choisis := faits_de_section(faits, section):
            print(f"Choisis pour la section {section} : {', '.join(f.id for f in choisis)}")
            print(f"  exemple d'emploi : {mode_emploi(choisis[0])}")
    surprises = demonstration(faits)
    print("\nFAITS VÉRIFIÉS" if not surprises else f"\nÉCHEC : le gardien s'est trompé sur {surprises} phrase(s).")
    return int(surprises > 0)


if __name__ == "__main__":
    raise SystemExit(main())

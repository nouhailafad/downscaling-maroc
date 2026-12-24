"""Répond tôt à trois questions risquées, avant de construire dessus.

1. L'ordinateur a-t-il assez de mémoire et de disque ?
2. À quelle vitesse corrige-t-il ?
3. L'ancien environnement de scikit-downscale (Python 3.9) fonctionne-t-il ici ?

Un « non » n'est pas un échec : c'est une information, avec une solution de rechange.
Lancer : python scripts/sonder.py            (ajouter --sans-bcsd pour sauter la question 3)
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time

import _commun  # noqa: F401
import psutil

from src.config import RACINE, charger_config, chemin_era5, chemin_gcm

ENV_BCSD = RACINE / "bcsd_env" / ".venv"

# Petit essai lancé DANS l'environnement Python 3.9 : un biais de 3 degrés doit disparaître.
ESSAI_BCSD = """
import numpy as np, pandas as pd
from skdownscale.pointwise_models import BcsdTemperature
rng = np.random.default_rng(0)
t = pd.date_range("1981-01-01", "1990-12-31", freq="D")
saison = 8 * np.sin(2 * np.pi * (t.dayofyear.values - 100) / 365)
ref = pd.DataFrame({"t": 22 + saison + rng.normal(0, 2, len(t))}, index=t)
mod = pd.DataFrame({"t": 25 + saison + rng.normal(0, 2, len(t))}, index=t)
m = BcsdTemperature(return_anoms=False).fit(mod, ref)
ecart = float(np.mean(np.asarray(m.predict(mod)).ravel()) - ref["t"].mean())
print("ECART_BCSD %.3f" % ecart)
"""


def titre(texte: str) -> None:
    print(f"\n== {texte}", flush=True)


def sonder_machine() -> None:
    titre("1. Mémoire et disque")
    m = psutil.virtual_memory()
    libre_disque = shutil.disk_usage(RACINE).free / 1e9
    print(f"Processeurs : {os.cpu_count()} | mémoire : {m.total / 1e9:.1f} Go, libre maintenant : {m.available / 1e9:.1f} Go")
    print(f"Disque libre : {libre_disque:.0f} Go")
    limite = charger_config()["limites"]["memoire_go"]
    print("[OK] Mémoire suffisante" if m.available / 1e9 >= limite
          else f"[ATTENTION] Moins de {limite:.0f} Go libres : fermer le navigateur pendant les calculs")
    print("[OK] Disque suffisant" if libre_disque >= 10 else "[ATTENTION] Prévoir 10 Go libres")


def sonder_vitesse() -> None:
    titre("2. Vitesse de correction, sur les vraies données")
    import numpy as np

    from src.donnees.chargement import charger_era5, charger_gcm
    from src.donnees.grilles import interpoler
    from src.science.methodes import corriger
    from src.science.metriques import biais_saisonnier

    c = charger_config()
    modele, (a, b) = c["modele_socle"], c["periodes"]["passe"]
    f0, f1 = c["periodes"]["futurs"]["2081-2100"]
    besoins = [*(chemin_era5("tasmax", y) for y in range(a, b + 1)), chemin_gcm(modele, "tasmax", "historical", a, b),
               chemin_gcm(modele, "tasmax", "ssp585", f0, f1)]
    if not all(p.exists() for p in besoins):
        print("[À FAIRE] Données réelles incomplètes : sonde de vitesse sautée")
        return
    t0 = time.time()
    ref = charger_era5("tasmax")
    lecture = time.time() - t0
    ref = ref.isel(lat=slice(36, 56, 2), lon=slice(28, 48, 2)).load()         # 100 points
    passe = interpoler(charger_gcm(modele, "tasmax", "historical", a, b), ref)
    futur = interpoler(charger_gcm(modele, "tasmax", "ssp585", f0, f1), ref)
    t0 = time.time()
    corrige, _ = corriger("QDM", ref, passe, futur, "tasmax")
    calcul = time.time() - t0
    assert np.isfinite(corrige).all()
    print(f"Lecture de 34 ans d'ERA5 : {lecture:.1f} s")
    print(f"Correction QDM de 100 points : {calcul:.1f} s")
    print(f"Biais saisonnier de {modele} : {biais_saisonnier(passe, ref):.2f} °C avant, {biais_saisonnier(corrige, ref):.2f} °C après (sur les années d'apprentissage)")
    print(f"Mémoire maximale du programme : {_memoire_max():.1f} Go")
    print("[OK] La correction fonctionne sur les vraies données")


def _memoire_max() -> float:
    infos = psutil.Process().memory_info()
    if hasattr(infos, "peak_wset"):                    # Windows
        return infos.peak_wset / 1e9
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024) / 1e9


def python_bcsd():
    """Chemin du Python de l'environnement BCSD, selon le système."""
    return ENV_BCSD / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def _commande(arguments: list[str], limite_s: int) -> tuple[bool, str]:
    try:
        r = subprocess.run(arguments, cwd=RACINE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=limite_s,
                           env={**os.environ, "PYTHONUTF8": "1"})
    except subprocess.TimeoutExpired:
        return False, f"plus de {limite_s} secondes"
    except OSError as e:
        return False, str(e)
    return r.returncode == 0, r.stdout.decode("utf-8", "replace")


def sonder_bcsd() -> None:
    titre("3. Environnement BCSD, Python 3.9")
    actions = []
    if not python_bcsd().exists():
        actions = [
            ("installer uv", [sys.executable, "-m", "pip", "install", "-q", "uv"], 300),
            ("télécharger Python 3.9", [sys.executable, "-m", "uv", "venv", "-q", "--python", "3.9", str(ENV_BCSD)], 600),
        ]
    actions.append(("installer scikit-downscale", [sys.executable, "-m", "uv", "pip", "install", "-q", "--python", str(python_bcsd()),
                                                   "-r", str(RACINE / "bcsd_env" / "requirements.txt")], 900))
    actions.append(("essayer BCSD", [str(python_bcsd()), "-W", "ignore", "-c", ESSAI_BCSD], 300))
    sortie = ""
    for nom, commande, limite in actions:
        t0 = time.time()
        reussi, sortie = _commande(commande, limite)
        print(f"{'ok ' if reussi else 'NON'} {nom} ({time.time() - t0:.0f} s)", flush=True)
        if not reussi:
            print("\n".join(sortie.strip().splitlines()[-12:]))
            print("[PLAN B] BCSD sera écrit avec notre propre moteur (étape 3.3). Rien n'est bloqué.")
            return
    ecart = next((float(x.split()[1]) for x in sortie.splitlines() if x.startswith("ECART_BCSD")), None)
    if ecart is None or abs(ecart) > 0.5:
        print(f"[PLAN B] BCSD tourne mais donne un résultat inattendu (écart {ecart}).")
    else:
        print(f"Biais de 3 °C ramené à {ecart:+.2f} °C")
        print("[OK] scikit-downscale est utilisable sur cet ordinateur")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--sans-bcsd", action="store_true")
    args = p.parse_args()
    erreurs = 0
    for sonde in (sonder_machine, sonder_vitesse, *(() if args.sans_bcsd else (sonder_bcsd,))):
        try:
            sonde()
        except Exception as e:
            erreurs += 1
            print(f"[ERREUR] {sonde.__name__} : {type(e).__name__} : {e}")
    print("\nSONDES TERMINÉES" if not erreurs else f"\n{erreurs} sonde(s) en erreur")
    return int(erreurs > 0)


if __name__ == "__main__":
    raise SystemExit(main())

"""Installe ou vérifie l'environnement Python 3.9 de scikit-downscale. Relancer ne pose pas de problème.

Lancer : python scripts/installer_bcsd.py
"""
from __future__ import annotations

import sys

import _commun  # noqa: F401
from sonder import sonder_bcsd

from src.science.bcsd import disponible


def main() -> int:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    sonder_bcsd()
    print("BCSD PRÊT" if disponible() else "BCSD ABSENT : le projet continue avec EQM et QDM")
    return int(not disponible())


if __name__ == "__main__":
    raise SystemExit(main())

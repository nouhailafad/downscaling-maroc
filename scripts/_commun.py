"""Permet de lancer `python scripts/xxx.py` depuis la racine du projet."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

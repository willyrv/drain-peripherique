#!/usr/bin/env python3
"""Étape 1 de la régénération : paramètres -> conception -> GPKG/JSON/CSV (Python du venv)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from villate import conception  # noqa: E402

if __name__ == "__main__":
    res, model, q = conception.exporter()
    print("révision", model["revision"], "—", sum(len(v["troncons"]) for v in model["variantes"].values()), "tronçons")

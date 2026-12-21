"""Compatibilité : le référentiel est défini dans villate/referentiel.py (source unique)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from villate.referentiel import *  # noqa: E402,F401,F403
from villate.referentiel import TRANSFORMATION  # noqa: E402,F401

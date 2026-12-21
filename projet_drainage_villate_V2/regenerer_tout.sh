#!/usr/bin/env bash
# Régénération complète et traçable : paramètres -> conception -> FreeCAD -> GLB -> plans -> tests.
# Usage : ./regenerer_tout.sh          (depuis la racine projet_drainage_villate)
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python
FC=${FREECADCMD:-$HOME/.local/bin/freecadcmd}
echo "== 1/6 conception (paramètres -> GPKG/JSON/CSV)"; $PY 03_freecad/generation/regenerer_donnees.py
echo "== 2/6 rasters web";                            $PY 02_sig_photogrammetrie/scripts/05_export_rasters_web.py
echo "== 3/6 maquette FreeCAD (headless)";             "$FC" 03_freecad/generation/generer_maquette.py 2>&1 | grep RAPPORT
echo "== 4/6 GLB";                                     $PY 03_freecad/generation/convertir_glb.py
echo "== 5/6 plans P01-P09";                           $PY 04_plans/generer_plans.py
echo "== 6/6 tests";                                   $PY -m pytest 07_verification/tests -q

#!/usr/bin/env bash
# Copie (idempotente) des données du recalage drone vers public/data_recalage/.
# Ne touche pas à public/data/ (données générées par les scripts du projet).
set -euo pipefail
ICI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEBAPP="$(dirname "$ICI")"
ROOT="$(dirname "$WEBAPP")"
DEST="$WEBAPP/public/data_recalage"
mkdir -p "$DEST"
for f in \
  "$ROOT/02_sig_photogrammetrie/points_controle/points_controle_drone.geojson" \
  "$ROOT/02_sig_photogrammetrie/transformations/transformation_drone.json"; do
  if [[ -f "$f" ]]; then
    # cp -u : ne recopie que si la source est plus récente ; relancer le script ne change rien sinon
    cp -u "$f" "$DEST/"
    echo "OK   $(basename "$f")"
  else
    echo "ABSENT (ignoré) : $f" >&2
  fi
done

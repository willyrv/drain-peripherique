#!/usr/bin/env bash
# Démarre le serveur local de l'Explorateur du projet : http://127.0.0.1:8765/
set -euo pipefail
ICI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WEBAPP="$(dirname "$ICI")"
PORT="${PORT:-8765}"
BIND="${BIND:-127.0.0.1}"   # BIND=0.0.0.0 pour rendre l'application accessible depuis le réseau local
"$ICI/copier_donnees.sh"
if [[ ! -f "$WEBAPP/public/vendor/maplibre-gl/maplibre-gl.js" ]]; then
  echo "Bibliothèques absentes : cd $WEBAPP/source && npm ci && npm run vendor" >&2
  exit 1
fi
echo "Explorateur du projet : http://$BIND:$PORT/   (Ctrl+C pour arrêter)"
exec python3 -m http.server "$PORT" --bind "$BIND" --directory "$WEBAPP/public"

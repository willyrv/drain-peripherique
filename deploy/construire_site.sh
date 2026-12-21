#!/usr/bin/env bash
# Assemble le site statique publié : dist/ = page d'accueil + /v1/ (AVP-0.1) + /v2/ (AVP-0.2).
# Usage : ./deploy/construire_site.sh   (depuis la racine du dépôt)
set -euo pipefail
cd "$(dirname "$0")/.."
DIST=dist
rm -rf "$DIST"
mkdir -p "$DIST"
cp site/index.html "$DIST/"
for v in v1:projet_drainage_villate v2:projet_drainage_villate_V2; do
  nom="${v%%:*}"; dossier="${v#*:}"
  pub="$dossier/06_webapp/public"
  if [[ ! -f "$pub/vendor/maplibre-gl/maplibre-gl.js" ]]; then
    echo "Bibliothèques absentes dans $pub/vendor : cd $dossier/06_webapp/source && npm ci && npm run vendor" >&2
    exit 1
  fi
  "$dossier/06_webapp/scripts_demarrage/copier_donnees.sh" >/dev/null
  mkdir -p "$DIST/$nom"
  cp -a "$pub/." "$DIST/$nom/"
done
echo "Site assemblé dans $DIST/ ($(du -sh "$DIST" | cut -f1))"

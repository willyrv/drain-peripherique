#!/usr/bin/env bash
# Publie dist/ sur le VPS par rsync (sans droits administrateur).
# Usage : ./deploy/deployer_vps.sh [utilisateur@hote] [dossier_distant]
set -euo pipefail
cd "$(dirname "$0")/.."
HOTE="${1:-willyrv@demyweb.com}"
DEST="${2:-/home/willyrv/hosting/drain-peripherique}"
./deploy/construire_site.sh
ssh "$HOTE" "mkdir -p '$DEST'"
rsync -az --delete --chmod=D755,F644 dist/ "$HOTE:$DEST/"
echo "Fichiers publiés dans $HOTE:$DEST"
echo "Première installation seulement (nginx + certificat) : voir docs/DEPLOYER_SUR_INTERNET.md"

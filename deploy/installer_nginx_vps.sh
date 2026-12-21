#!/usr/bin/env bash
# À exécuter UNE fois sur le VPS, avec sudo : installe le site nginx et obtient le certificat Let's Encrypt.
#   scp deploy/nginx/drain-peripherique.willyrv.com.conf deploy/installer_nginx_vps.sh willyrv@demyweb.com:/tmp/
#   ssh -t willyrv@demyweb.com 'sudo bash /tmp/installer_nginx_vps.sh /tmp/drain-peripherique.willyrv.com.conf'
set -euo pipefail
CONF="${1:-/tmp/drain-peripherique.willyrv.com.conf}"
DOMAINE=drain-peripherique.willyrv.com
install -m 644 "$CONF" /etc/nginx/sites-available/$DOMAINE.conf
ln -sf /etc/nginx/sites-available/$DOMAINE.conf /etc/nginx/sites-enabled/$DOMAINE.conf
# nginx (www-data) doit pouvoir traverser le dossier personnel jusqu'au site
chmod o+x /home/willyrv /home/willyrv/hosting
nginx -t
systemctl reload nginx
# le compte certbot du VPS existe déjà (autres sous-domaines) : pas besoin d'e-mail
certbot --nginx -d $DOMAINE --non-interactive --redirect
nginx -t && systemctl reload nginx
echo "OK : https://$DOMAINE/"

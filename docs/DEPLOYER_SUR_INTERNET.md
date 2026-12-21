# Déployer l'application sur internet

Le site publié est **statique** : une page d'accueil, `/v2/` (AVP-0.2) et `/v1/` (AVP-0.1). Il suffit donc d'un serveur web qui sert
des fichiers, en HTTPS. Ce guide décrit le déploiement réel sur **https://drain-peripherique.willyrv.com/**, puis des alternatives.

```
 navigateur ──HTTPS──▶ Cloudflare (DNS + proxy) ──HTTPS──▶ VPS OVH (nginx) ──▶ /home/willyrv/hosting/drain-peripherique/
                                                                                  ├── index.html  (site/index.html)
                                                                                  ├── v1/  (projet_drainage_villate/06_webapp/public)
                                                                                  └── v2/  (projet_drainage_villate_V2/06_webapp/public)
```

## Déploiement de référence : VPS + nginx + Let's Encrypt + DNS Cloudflare

### Prérequis

- Un VPS Linux avec nginx et certbot (`sudo apt install nginx certbot python3-certbot-nginx`), joignable en SSH par clé.
- `rsync` sur le poste local et sur le VPS.
- Le domaine géré dans Cloudflare (ici `willyrv.com`).

### Étape 1 : enregistrement DNS (Cloudflare)

Dans le tableau de bord Cloudflare : **willyrv.com → DNS → Records → Add record** :

| Type | Name | IPv4 address | Proxy status | TTL |
|---|---|---|---|---|
| A | `drain-peripherique` | IP du VPS (ici `51.38.34.12`) | Proxied (nuage orange) | Auto |

On peut aussi passer par l'API, avec un jeton qui a la permission « Zone → DNS → Edit » sur la zone :

```bash
ZONE_ID=$(curl -s -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" \
  "https://api.cloudflare.com/client/v4/zones?name=willyrv.com" | python3 -c 'import sys,json;print(json.load(sys.stdin)["result"][0]["id"])')
curl -s -X POST -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" -H "Content-Type: application/json" \
  "https://api.cloudflare.com/client/v4/zones/$ZONE_ID/dns_records" \
  --data '{"type":"A","name":"drain-peripherique","content":"51.38.34.12","proxied":true,"ttl":1}'
```

Vérification : `dig +short drain-peripherique.willyrv.com` doit renvoyer des IP Cloudflare (104.x / 172.67.x).

### Étape 2 : publier les fichiers (sans droits administrateur)

Depuis la racine du dépôt :

```bash
./deploy/deployer_vps.sh                         # défaut : willyrv@demyweb.com:/home/willyrv/hosting/drain-peripherique
# ou : ./deploy/deployer_vps.sh utilisateur@hote /chemin/distant
```

Le script lance `deploy/construire_site.sh`, qui assemble `dist/`, puis `rsync --delete` vers le VPS. **Relancez-le à chaque mise à jour**
(après une régénération du projet). C'est la seule commande nécessaire une fois l'installation faite.

### Étape 3 : configurer nginx et obtenir le certificat (une seule fois, avec sudo)

```bash
scp deploy/nginx/drain-peripherique.willyrv.com.conf deploy/installer_nginx_vps.sh willyrv@demyweb.com:/tmp/
ssh -t willyrv@demyweb.com 'sudo bash /tmp/installer_nginx_vps.sh /tmp/drain-peripherique.willyrv.com.conf'
```

Le script :

1. installe le site dans `/etc/nginx/sites-available/` et l'active ;
2. donne à nginx le droit de traverser `/home/willyrv/hosting` (`chmod o+x`) ;
3. lance `nginx -t` puis recharge nginx ;
4. lance `certbot --nginx -d drain-peripherique.willyrv.com --redirect`, qui ajoute le bloc HTTPS et la redirection HTTP → HTTPS.

Le certificat se renouvelle automatiquement (timer `certbot.timer`).

**Mode SSL Cloudflare** : utilisez **Full (strict)** (SSL/TLS → Overview), car l'origine a un vrai certificat Let's Encrypt. Si certbot
échoue derrière le proxy (par exemple à cause de « Always Use HTTPS » avant que l'origine n'ait de certificat), passez
temporairement l'enregistrement en **DNS only** (nuage gris), relancez certbot, puis réactivez le proxy.

### Étape 4 : vérifier

```bash
curl -sI https://drain-peripherique.willyrv.com/ | head -3                       # HTTP/2 200
curl -s  https://drain-peripherique.willyrv.com/v2/data/modele_donnees.json | head -c 200   # révision AVP-0.2
curl -sI https://drain-peripherique.willyrv.com/v2/data/Drainage_Villate.glb | grep -i content-type  # model/gltf-binary
```

Ouvrez ensuite `/v2/`. La carte, la 3D et les documents doivent s'afficher. L'application ne fait **aucune requête vers un hôte externe** :
les fonds de carte sont des rasters IGN déjà découpés et embarqués.

### Mise à jour du site

```bash
git pull                     # ou modifications locales + régénération (docs/LANCER_EN_LOCAL.md)
./deploy/deployer_vps.sh
```

Pensez à purger le cache Cloudflare si une modification n'apparaît pas : Caching → Purge Everything. nginx envoie `expires 1h` pour les données.

### Restreindre l'accès (optionnel)

Le site est public. Pour le protéger, deux possibilités :

- **Cloudflare Access** (Zero Trust → Access → Applications) : connexion par e-mail ou par un fournisseur d'identité, sans rien modifier sur le serveur.
- **Authentification HTTP nginx** : `sudo htpasswd -c /etc/nginx/.htpasswd-drain utilisateur`, puis, dans le bloc `server`,
  `auth_basic "Projet drainage"; auth_basic_user_file /etc/nginx/.htpasswd-drain;`, et `sudo systemctl reload nginx`.

## Alternatives

| Hébergement | Procédure |
|---|---|
| **Cloudflare Pages** | `./deploy/construire_site.sh` puis `npx wrangler pages deploy dist --project-name drain-peripherique` ; domaine personnalisé dans Pages → Custom domains. Limite : 25 Mo par fichier (vérifier les PDF et TIFF de `docs/`). |
| **GitHub Pages** | Publier `dist/` sur une branche `gh-pages` (ou par une action GitHub), puis ajouter un CNAME `drain-peripherique` → `willyrv.github.io` dans Cloudflare. |
| **Tunnel Cloudflare** (sans IP publique ni ports ouverts) | `python3 -m http.server 8080 --directory dist` + `cloudflared tunnel create drain` + `cloudflared tunnel route dns drain drain-peripherique.willyrv.com` + `cloudflared tunnel run --url http://localhost:8080 drain`. |
| **Docker** | `docker run -d --name drain -p 8080:80 -v "$PWD/dist:/usr/share/nginx/html:ro" nginx:alpine`, puis un proxy inverse devant. |

## Ce qui est publié

Tout le contenu de `06_webapp/public/` des deux versions est publié : plans, études, documents sources (PDF réglementaires), photos drone recalées,
données SIG et maquette 3D. L'adresse du bien y figure. Ne publiez que ce que le propriétaire a accepté de rendre public.

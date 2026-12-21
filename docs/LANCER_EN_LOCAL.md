# Lancer le projet en local

Ce guide couvre trois usages, du plus simple au plus complet : **consulter** l'application web, **régénérer** le projet après un changement
de paramètre ou un relevé, et **tester**. Les commandes ont été écrites pour Linux. Elles fonctionnent aussi sous macOS et sous WSL.

## 1. Consulter l'application web (aucune installation)

L'« Explorateur du projet » est un site **statique** : HTML, JS en modules ES, GeoJSON, GLB et PDF. Les bibliothèques (MapLibre GL, three.js,
proj4) sont déjà copiées dans `06_webapp/public/vendor/`. Il n'y a donc ni compilation, ni base de données, ni accès internet nécessaire : il suffit de
**Python 3** pour servir les fichiers.

```bash
# Version 2 (actuelle)
cd projet_drainage_villate_V2/06_webapp
./scripts_demarrage/demarrer.sh            # → http://127.0.0.1:8765/

# Version 1, dans un autre terminal, sur un autre port
cd projet_drainage_villate/06_webapp
PORT=8766 ./scripts_demarrage/demarrer.sh  # → http://127.0.0.1:8766/
```

Variables du script `demarrer.sh` :

| Variable | Défaut | Rôle |
|---|---|---|
| `PORT` | `8765` | port d'écoute |
| `BIND` | `127.0.0.1` | adresse d'écoute ; `0.0.0.0` rend l'application accessible aux autres ordinateurs du **réseau local** |

Exemple sur le réseau local : `BIND=0.0.0.0 PORT=8791 ./scripts_demarrage/demarrer.sh`, puis ouvrir `http://<IP-de-la-machine>:8791/` depuis un autre poste.
Si la page ne répond pas, il faut sans doute ouvrir le port dans le pare-feu. Avec ufw : `sudo ufw allow from 192.168.0.0/16 to any port 8791 proto tcp`
(adaptez le sous-réseau). Le serveur intégré de Python n'a **ni mot de passe ni HTTPS** : réservez-le au réseau local.

> Ouvrir `index.html` directement (`file://…`) **ne fonctionne pas**, car les navigateurs bloquent les modules ES et les `fetch()` en `file://`.
> Passez toujours par un serveur HTTP. N'importe lequel convient : `npx serve`, `php -S`, nginx…

### Les deux versions derrière une seule adresse (comme en ligne)

```bash
./deploy/construire_site.sh                 # assemble dist/ : accueil + /v1/ + /v2/
python3 -m http.server 8080 --directory dist   # → http://127.0.0.1:8080/
```

### Ce que propose l'application

| Onglet | Contenu |
|---|---|
| Synthèse | diagnostic, variantes, statut des autorisations et des relevés |
| Carte | orthophotos IGN (2025 et historiques), photos drone recalées (couche illustrative, opacité, comparaison par balayage), cadastre, réseau EP présumé, contraintes, réseaux des variantes ; clic sur un objet pour voir ses attributs ; mesures en Lambert-93 |
| 3D | maquette GLB issue de FreeCAD, coupes, sélection synchronisée avec la carte |
| Profils / simulation | profils en long, fils d'eau, simulation : profondeur du collecteur, pente, diamètre, perméabilité et pluie pour la variante A ; export JSON/CSV |
| Comparateur | variantes A, B et C côte à côte |
| Documents | plans PDF avec aperçus, études, sources, maquette, checklist des relevés et des questions |

### Réinstaller les bibliothèques web (facultatif)

Elles sont déjà présentes dans `public/vendor/`. Pour les recréer ou les mettre à jour, il faut Node ≥ 18 :

```bash
cd projet_drainage_villate_V2/06_webapp/source
npm ci && npm run vendor      # recopie maplibre-gl, three, proj4 dans ../public/vendor/
```

## 2. Régénérer le projet (après un changement de paramètre ou un relevé)

### Prérequis

| Outil | Version utilisée | Usage |
|---|---|---|
| Python | 3.12 | conception, SIG, plans, études (dépendances : `requirements.lock`) |
| [uv](https://docs.astral.sh/uv/) | ≥ 0.5 | création de l'environnement (pip fonctionne aussi) |
| FreeCAD | 1.1.4 (AppImage, `freecadcmd`) | maquette paramétrique sans interface graphique |
| Google Chrome ou Chromium | récent | export PDF des études (mode headless) et tests Playwright |
| Node | ≥ 18 | tests JS (`test_calc.mjs`), installation éventuelle des bibliothèques web |
| poppler-utils (`pdftoppm`) | — | rendu PNG des plans pour les contrôles |

```bash
cd projet_drainage_villate_V2
uv venv .venv -p 3.12 && uv pip install -p .venv -r requirements.lock
# FreeCAD : placer l'AppImage ou un lien « freecadcmd » dans ~/.local/bin, sinon :
export FREECADCMD=/chemin/vers/FreeCAD.AppImage   # l'AppImage accepte « freecadcmd » via un lien symbolique de ce nom
```

### Chaîne complète

```bash
./regenerer_tout.sh                          # paramètres → SIG/GeoJSON → FreeCAD → GLB → plans → tests
.venv/bin/python 05_etudes/generer_etudes.py       # note hydraulique, diagnostic, dossier AVP, xlsx, brouillon SAGe, synthèse
.venv/bin/python 00_pilotage/generer_pilotage.py   # hypothèses, inventaire des sources
.venv/bin/python 08_livraison/generer_livraison.py # documents de l'appli, manifeste SHA-256, index, archive ZIP
```

### Modifier une hypothèse ou intégrer un relevé

1. Modifiez `03_freecad/parametres/parametres_projet.csv` : 6 colonnes séparées par `;`, **jamais de `;` dans un texte**. Par exemple,
   renseignez `cote_fe_collecteur_public` après le levé, ou `permeabilite_sol_scenario` après l'essai. Incrémentez `revision`.
2. Pour un levé topographique, déposez les fichiers dans `01_donnees_sources/mesures/`, puis remplacez l'échantillonnage du MNT
   (`villate/conception.py`, classe `Terrain`).
3. Relancez la chaîne. Le modèle, les métrés, la maquette, les plans, l'application et le manifeste sont régénérés, et les identifiants
   des ouvrages (par exemple `B-CP2`) restent stables.

Le test `07_verification/tests/test_modification_parametre.py` vérifie ce fonctionnement dans une copie temporaire.

### Données IGN brutes

Elles sont versionnées dans `01_donnees_sources/donnees_sig_brutes/`, accompagnées de leurs métadonnées et de leur SHA-256. Pour les retélécharger depuis la Géoplateforme :
`.venv/bin/python 02_sig_photogrammetrie/scripts/01_telecharger_donnees.py`.

## 3. Tester

```bash
cd projet_drainage_villate_V2
.venv/bin/python -m pytest 07_verification/tests -q          # calculs, référentiels, modèle (27 tests en V2)
node 07_verification/tests/test_calc.mjs                      # calculs JS de l'application = calculs Python (41 vérifications)
.venv/bin/python 07_verification/tests/test_webapp_playwright.py   # application complète, bureau + mobile (104 vérifications)
.venv/bin/python 07_verification/tests/test_modification_parametre.py
.venv/bin/python 07_verification/controle_plans/controle_echelle.py   # échelle des plans (écart attendu 0 %)
```

Le test Playwright démarre son propre serveur sur un port libre et utilise le Chrome du système (`channel="chrome"`). Si Chrome
n'est pas installé, lancez `.venv/bin/playwright install chromium` et adaptez `channel` dans le script.

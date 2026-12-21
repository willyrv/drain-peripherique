# Explorateur du projet — drainage, 91 avenue des Platanes, 31860 Villate

Application web **locale** (aucune requête réseau externe, aucun CDN) pour explorer l'avant-projet
(AVP-0.1, **non exécutoire**, conception assistée par IA) : synthèse, carte, maquette 3D, profils et
simulation hydraulique, comparateur de variantes, documents et checklist des relevés / questions au SAGe.

## Lancement (Linux)

```bash
cd 06_webapp
./scripts_demarrage/demarrer.sh            # http://127.0.0.1:8765/
PORT=8780 ./scripts_demarrage/demarrer.sh  # si le port 8765 est déjà occupé
```

`demarrer.sh` copie d'abord les données du recalage drone (`copier_donnees.sh`, idempotent) puis lance
`python3 -m http.server $PORT --bind 127.0.0.1 --directory public`. Arrêt : `Ctrl+C`.

## Installation des bibliothèques (une seule fois, ou après mise à jour)

Les bibliothèques sont installées par npm (versions verrouillées dans `source/package-lock.json` :
maplibre-gl 4.7.1, three 0.170.0, proj4 2.15.0) puis copiées dans `public/vendor/` :

```bash
cd 06_webapp/source
npm ci
npm run vendor     # copie dans ../public/vendor/
```

## Arborescence

```
06_webapp/
├── README.md
├── scripts_demarrage/
│   ├── demarrer.sh          # serveur local (port 8765 par défaut, variable PORT)
│   └── copier_donnees.sh    # copie idempotente du recalage drone -> public/data_recalage/
├── source/                  # package.json, package-lock.json, copier_vendor.mjs (npm run vendor)
└── public/
    ├── index.html
    ├── css/style.css        # écran, mobile (barre latérale repliable), impression
    ├── js/
    │   ├── app.js           # navigation (#/synthese, #/carte, …), chargement, synthèse, panneau propriétés
    │   ├── etat.js          # état partagé (variante, sélection), utilitaires
    │   ├── calc.js          # formules (identiques à villate/hydraulique.py), simulation de variante
    │   ├── carte.js         # MapLibre (style local), couches, swipe, mesures L93 (proj4), sélection
    │   ├── vue3d.js         # Three.js : GLB, orbite, vues, coupe, sélection (raycaster)
    │   ├── profils.js       # profils en long SVG, tableau, panneau de simulation, export JSON
    │   ├── variantes.js     # comparateur A/B/C et choix motivé conditionnel
    │   └── docs.js          # plans, nomenclature (export CSV), bibliothèque, checklist (localStorage)
    ├── vendor/              # copié par « npm run vendor » (ne pas éditer)
    ├── data/                # DONNÉES GÉNÉRÉES par les scripts du projet — lecture seule pour l'application
    └── data_recalage/       # copié par copier_donnees.sh
```

## Principes

- **Aucune fausse donnée** : tout est lu dans `public/data/` (modèle, GeoJSON, rasters, GLB, nomenclature,
  manifeste `documents.json`). `documents.json` est lu dynamiquement : manifeste vide → état vide explicite ;
  entrée `disponible: false` → affichée grisée « non disponible ».
- **Jamais de « feu vert »** : la cote du collecteur public est inconnue (`cote_fe_collecteur_public` vide),
  la faisabilité réelle est donc `INCONNU`. La simulation (vue Profils) recalcule un **scénario** sans
  modifier le modèle approuvé ; statuts possibles : INCONNU / FAVORABLE_SOUS_RESERVE / INDETERMINE / DEFAVORABLE.
- Réseau public présumé en pointillés + étiquette « présumé » ; objets `A_VERIFIER` en tireté ; couche drone
  « illustrative » (rectification 2D, pas une orthophoto) ; couches à faible précision marquées ⚠.
- Mesures de distance/surface calculées en Lambert-93 (EPSG:2154 défini dans `carte.js`, proj4).

## Vérification

```bash
# formules (cas partagés avec Python)
node 07_verification/tests/test_calc.mjs

# navigateur réel (Chrome système), démarre et arrête son propre serveur sur un port libre
cd 06_webapp && uv venv .venv_test && uv pip install --python .venv_test/bin/python playwright && cd ..
06_webapp/.venv_test/bin/python 07_verification/tests/test_webapp_playwright.py
```

Les captures sont écrites dans `07_verification/captures_interface/`.

## Limites connues

- Les étiquettes de la carte sont des marqueurs HTML (aucune police de glyphes distante n'est chargée).
- Le balayage ortho/drone superpose une seconde carte synchronisée (drone + tracé de la variante) découpée en CSS ;
  les étiquettes HTML de la carte principale sont masquées dans la partie « drone ».
- La 3D utilise le rendu WebGL du navigateur ; la toiture n'est pas modélisée ; le volume rouge du sous-sol est
  une enveloppe d'incertitude (0 à 3 m), pas une géométrie.
- La simulation reprend l'algorithme de `villate/conception.py` (écart ≤ 1 mm aux paramètres par défaut) ;
  le diamètre et le Strickler simulés s'appliquent au collecteur privé PVC (K aussi au branchement public).

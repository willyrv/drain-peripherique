# Drain périphérique — 91 avenue des Platanes, 31860 Villate

> **AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA.**
> Ce dépôt n'est ni un plan d'exécution, ni un bornage, ni une étude géotechnique, ni une autorisation de raccordement.
> Les cotes du réseau public, les fondations, les limites de propriété, la perméabilité du sol et le niveau de nappe **n'ont pas été mesurés**.

Ce dépôt réunit les **études d'avant-projet** pour le drainage des eaux de surface autour d'une maison avec sous-sol à Villate (Haute-Garonne).
Après la pluie, des flaques se forment au pied des façades. Le dépôt contient :

- une **base SIG** en Lambert-93 : orthophotos, LiDAR HD, cadastre et BD TOPO de l'IGN, plan pluvial du PLU recalé, photos de drone recalées ;
- une **maquette paramétrique FreeCAD** (FreeCAD 1.1, exports STEP, GLB et DXF) ;
- des **plans A3** à l'échelle (P01 à P09, en PDF, SVG et DXF) ;
- une **note hydraulique**, un diagnostic, un dossier d'avant-projet, une nomenclature et un quantitatif ;
- un **brouillon** de demande au SAGe, jamais envoyé ;
- une **application web** (« Explorateur du projet ») avec carte, vue 3D, profils, simulation, comparateur de variantes et documents ;
- les **tests** et le **rapport qualité**.

🌐 **Démo en ligne : <https://drain-peripherique.willyrv.com/>** (page d'accueil, puis `/v2/` et `/v1/`).

## Les deux propositions

| | [Version 1 — AVP-0.1](projet_drainage_villate/README.md) | [Version 2 — AVP-0.2](projet_drainage_villate_V2/README.md) (actuelle) |
|---|---|---|
| Terrain | AC0268 + AC0270 (présumé) | **AC0268 seule** (591 m²) |
| Maison | bâtiment cadastral entier, à cheval sur deux parcelles | **maisons jumelées** : partie NO sur AC0268 (≈ 106 m²), mur mitoyen |
| Exutoire | pluvial présumé sous l'avenue des Platanes (RD56) | **pluvial présumé sous l'impasse du Haumont** (VOI-18, côté nord) |
| Variante A | réutiliser un branchement existant (non démontré) | **puisard d'infiltration** sur la parcelle, sans rejet |
| Variante B | branchement gravitaire neuf sur l'avenue | **branchement gravitaire neuf sur l'impasse** |
| Variante C | relevage (pompe) vers l'avenue | **puisard de relevage** vers le pluvial nord |
| Fil d'eau public requis pour B | ≤ 167,04 m NGF ; simulation −0,02 m (indéterminé) | **≤ 167,18 m NGF** ; simulation +0,23 m (favorable sous réserve) |

Le détail se trouve dans [docs/VERSIONS.md](docs/VERSIONS.md).

**Recommandation de la V2 (conditionnelle)** :

1. Commencer par les mesures de surface : gouttières, pente du terrain, caniveau.
2. Faire les investigations : levé du fil d'eau du pluvial de l'impasse, essai de perméabilité et sondage de nappe, vérification du statut public de la parcelle AC0131.
3. Choisir **B** si le levé est favorable, après accord écrit du SAGe. **A** n'est possible que si la perméabilité est ≥ 1·10⁻⁶ m/s. **C** reste le dernier recours.

## Démarrage rapide

```bash
git clone git@github.com:willyrv/drain-peripherique.git
cd drain-peripherique

# Explorateur web de la version 2 → http://127.0.0.1:8765/
cd projet_drainage_villate_V2/06_webapp && ./scripts_demarrage/demarrer.sh
```

L'application est un site **statique**. Elle ne demande que `python3`, sans installation, car ses bibliothèques sont déjà dans `public/vendor/`.
Toutes les options sont détaillées dans **[docs/LANCER_EN_LOCAL.md](docs/LANCER_EN_LOCAL.md)** :

- les deux versions en même temps ;
- l'accès depuis le réseau local ;
- la régénération complète du projet ;
- les tests.

Pour publier sur internet (VPS, nginx, Let's Encrypt, DNS Cloudflare), voir **[docs/DEPLOYER_SUR_INTERNET.md](docs/DEPLOYER_SUR_INTERNET.md)**.

## Organisation du dépôt

```
drain-peripherique/
├── README.md                     ← ce fichier
├── docs/
│   ├── LANCER_EN_LOCAL.md        ← lancer l'application, régénérer, tester
│   ├── DEPLOYER_SUR_INTERNET.md  ← VPS + nginx + certbot + Cloudflare
│   ├── ARCHITECTURE.md           ← chaîne de calcul, référentiels, formats, IDs
│   └── VERSIONS.md               ← V1 → V2 : ce qui change et pourquoi
├── projet_drainage_villate/      ← VERSION 1 (AVP-0.1), projet complet
├── projet_drainage_villate_V2/   ← VERSION 2 (AVP-0.2), projet complet
├── sources_initiales/            ← documents fournis au départ (PDF réglementaires, photos drone, consigne)
├── site/index.html               ← page d'accueil du site publié (choix V1 / V2)
└── deploy/                       ← scripts de construction et de déploiement, configuration nginx
```

Chaque version est un projet autonome, organisé de la même façon :

| Dossier | Contenu |
|---|---|
| `00_pilotage/` | inventaire des sources (provenance, licence, SHA-256), hypothèses, risques, questions ouvertes, journal des décisions, manifeste |
| `01_donnees_sources/` | originaux en lecture seule : documents réglementaires, photos drone, données IGN brutes avec leurs métadonnées |
| `02_sig_photogrammetrie/` | scripts de téléchargement IGN et de recalage, rasters recalés, GeoPackage, points de contrôle, rapport de recalage |
| `villate/` | bibliothèque Python commune : référentiel SIG ↔ CAO ↔ web, hydraulique, conception paramétrique des variantes |
| `03_freecad/` | `Drainage_Villate.FCStd`, scripts de génération sans interface graphique, paramètres (`parametres_projet.csv`), exports STEP, GLB et DXF |
| `04_plans/` | plans A3 PDF, sources SVG et DXF en Lambert-93, générateur |
| `05_etudes/` | note hydraulique, diagnostic et variantes, dossier d'avant-projet, références réglementaires vérifiées, nomenclature, quantitatif, brouillon SAGe |
| `06_webapp/` | Explorateur web (`public/` = site statique ; `source/` = dépendances npm ; `scripts_demarrage/`) |
| `07_verification/` | tests Python, JS et Playwright, contrôle d'échelle des plans, captures, rapport qualité |
| `08_livraison/` | dossier de synthèse, index des livrables (l'archive ZIP est régénérable et n'est pas versionnée) |

## Points d'entrée pour la lecture

- Synthèse V2 : [`projet_drainage_villate_V2/08_livraison/dossier_synthese.pdf`](projet_drainage_villate_V2/08_livraison/dossier_synthese.pdf)
- Dossier d'avant-projet V2 : [`projet_drainage_villate_V2/05_etudes/dossier_avant_projet.pdf`](projet_drainage_villate_V2/05_etudes/dossier_avant_projet.pdf)
- Note hydraulique V2 : [`projet_drainage_villate_V2/05_etudes/note_hydraulique.md`](projet_drainage_villate_V2/05_etudes/note_hydraulique.md)
- Plans V2 : [`projet_drainage_villate_V2/04_plans/`](projet_drainage_villate_V2/04_plans/)
- Rapport qualité V2 : [`projet_drainage_villate_V2/07_verification/rapport_qualite.md`](projet_drainage_villate_V2/07_verification/rapport_qualite.md)
- Références réglementaires vérifiées (citations et pages) : [`projet_drainage_villate_V2/05_etudes/references_reglementaires.md`](projet_drainage_villate_V2/05_etudes/references_reglementaires.md)

## Statuts et honnêteté des données

Chaque objet porte un **statut** : `OBSERVE`, `MESURE`, `DOCUMENTE`, `ESTIME`, `A_VERIFIER`, `PROJETE`, `AUTORISE`.
Les faisabilités sont classées `INCONNU`, `FAVORABLE_SOUS_RESERVE`, `INDETERMINE` ou `DEFAVORABLE`. Aucun élément n'est déclaré « conforme » ni « validé ».
Les valeurs de simulation (profondeur du collecteur, pluie, perméabilité) sont des **scénarios** étiquetés comme tels. Avant tout travaux, il faut :

- un levé par un géomètre ;
- une étude géotechnique (G12 ou G5), si l'encastrement des fondations est modifié ;
- un essai de perméabilité, pour la variante A ;
- l'accord écrit du SAGe ;
- une DT-DICT.

## Licences et attributions

- Données © **IGN – Géoplateforme** (Licence Ouverte Etalab 2.0) : BD ORTHO, LiDAR HD, PCI Express, BD TOPO, RGE ALTI.
- Les documents réglementaires (SAGe, commune de Villate, PLU, préfecture/PPR, Le Muretain Agglo) appartiennent à leurs émetteurs. Le manuel BATIFIBRE appartient à son fabricant (ATE). Ces documents sont fournis ici comme sources de l'étude.
- Les photos de drone appartiennent au propriétaire et sont publiées avec son accord.
- Bibliothèques web : MapLibre GL JS (BSD-3), three.js (MIT), proj4js (MIT).

# Projet de drainage — 91 avenue des Platanes, 31860 Villate

> **AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA (révision AVP-0.1, 20/12/2026).**
> Ce dossier n'est ni un plan d'exécution, ni un bornage, ni une étude géotechnique, ni une autorisation de raccordement.
> Les cotes du réseau public, les fondations, les limites de propriété et la perméabilité du sol **n'ont pas été relevées**.

## En bref

- **Symptôme** : flaques près des façades après la pluie. La maison a un sous-sol de profondeur inconnue (déclaration du propriétaire).
- **Diagnostic** (LiDAR HD IGN) : le jardin nord-ouest forme une **cuvette** (≈ 168,0 m NGF) plus basse que l'avenue (≈ 168,3–168,4).
  Elle n'a pas d'exutoire naturel. La commune est en zone **PPR argiles B2**. Le réseau EP public est **présumé** sous la RD56 (plan PLU 2018, ±5 m).
- **Recommandation conditionnelle** : 1) investigations et **mesures de surface** (gouttières, contre-pente, caniveau) ;
  2) si nécessaire et après **accord écrit du SAGe** : variante **B** gravitaire si le fil d'eau public mesuré est ≤ 167,04 m NGF,
  sinon variante **C** (relevage) ; **A** uniquement si un branchement existant est trouvé. Drain en pied de fondation : écarté sans étude G5/G12.
- **Constat cadastral** : la maison est à cheval sur **AC0268 et AC0270**. À vérifier sur le titre de propriété.

## Démarrage rapide (Linux)

```bash
cd projet_drainage_villate
# Explorateur web local (http://localhost:8765)
cd 06_webapp && ./scripts_demarrage/demarrer.sh
# Régénérer tout (paramètres -> SIG -> FreeCAD -> GLB -> plans -> tests)
./regenerer_tout.sh
# Puis : études, pilotage, livraison
.venv/bin/python 05_etudes/generer_etudes.py
.venv/bin/python 00_pilotage/generer_pilotage.py
.venv/bin/python 08_livraison/generer_livraison.py
```

Environnement Python : `uv venv .venv -p 3.12 && uv pip install -p .venv -r requirements.lock`.
FreeCAD 1.1.4 (AppImage, `~/.local/bin/freecadcmd`). Node 24 et npm pour la seule installation des bibliothèques web.

## Modifier une hypothèse ou intégrer un relevé

1. Éditer `03_freecad/parametres/parametres_projet.csv` (6 colonnes séparées par `;`, sans `;` dans les textes). Exemple :
   renseigner `cote_fe_collecteur_public` après le levé, ajuster `recul_drain_facade` après l'étude géotechnique,
   et incrémenter `revision`.
2. Pour un levé topographique : déposer les fichiers dans `01_donnees_sources/mesures/` et remplacer l'échantillonnage du MNT
   (`villate/conception.py`, classe `Terrain`) par les points levés. Les IDs d'ouvrages restent inchangés.
3. Lancer `./regenerer_tout.sh` puis les trois scripts ci-dessus. Le modèle, les métrés, la maquette FreeCAD, les plans, l'application
   et le manifeste sont régénérés. L'ancienne version reste identifiable par sa révision et le manifeste SHA-256.

Le test `07_verification/tests/test_modification_parametre.py` vérifie ce fonctionnement dans une copie.

## Arborescence

| Dossier | Contenu |
|---|---|
| `00_pilotage/` | inventaire des sources (provenance, licence, SHA-256), hypothèses, risques, questions, décisions, manifeste |
| `01_donnees_sources/` | originaux en lecture seule (documents, photos drone, données IGN brutes + métadonnées) |
| `02_sig_photogrammetrie/` | scripts de téléchargement et de recalage, rasters recalés, GPKG `projet_villate.gpkg`, points de contrôle, rapport de recalage |
| `villate/` | bibliothèque commune : référentiel (SIG↔CAO↔web), calculs hydrauliques, conception des variantes |
| `03_freecad/` | `Drainage_Villate.FCStd`, scripts de génération (headless), paramètres, exports STEP/GLB/DXF |
| `04_plans/` | P01 à P09 (PDF A3, SVG dans `sources_vectorielles/`, DXF Lambert-93), générateur |
| `05_etudes/` | dossier d'avant-projet, diagnostic et variantes, note hydraulique, références réglementaires, nomenclature, quantitatif, brouillon de demande SAGe |
| `06_webapp/` | explorateur web local (carte, 3D, profils, comparateur, documents) |
| `07_verification/` | tests, contrôle des plans, captures de l'interface, rapport qualité |
| `08_livraison/` | synthèse, index des livrables, archive ZIP |

## Référentiels

SIG : RGF93 / Lambert-93 (EPSG:2154), altitudes NGF-IGN69. Web : WGS84. CAO : repère local, origine E0 = 568560, N0 = 6264430,
X = Est, Y = Nord, Z = altitude NGF, unité mm, sans rotation (`villate/referentiel.py`). Les distances CAO sont des distances « grille »
Lambert-93 (facteur d'échelle local non appliqué, écart d'environ 0,5 mm/m).

## Licences et attributions

Données © IGN – Géoplateforme (Licence Ouverte Etalab 2.0) : BD ORTHO, LiDAR HD, PCI Express, BD TOPO. Les documents réglementaires
appartiennent à leurs émetteurs (SAGe, commune de Villate, préfecture). Les photos drone sont privées : ne pas les diffuser sans
l'accord du propriétaire.

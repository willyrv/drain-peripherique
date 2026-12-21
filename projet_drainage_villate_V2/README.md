# Projet de drainage — 91 avenue des Platanes, 31860 Villate

> **AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA (révision AVP-0.2, version 2, 20/12/2026).**
> Ce dossier n'est ni un plan d'exécution, ni un bornage, ni une étude géotechnique, ni une autorisation de raccordement.
> Les cotes du réseau public, les fondations, les limites de propriété, la perméabilité du sol et la nappe **n'ont pas été relevées**.

La **version 1** (AVP-0.1 : propriété AC0268 + AC0270, exutoire avenue des Platanes / RD56) reste intacte dans
`../projet_drainage_villate/`. Cette version 2 l'a copiée puis adaptée.

## Ce qui change en version 2 (demande du propriétaire, 20/12/2026)

| | Version 1 (AVP-0.1) | Version 2 (AVP-0.2) |
|---|---|---|
| Terrain | AC0268 + AC0270 (présumé) | **AC0268 seule** (591 m²) |
| Maison | bâtiment cadastral entier, « à cheval » | **maisons jumelées** : partie NO sur AC0268 (≈106 m²), mur mitoyen sur la limite AC0270 |
| Exutoire | pluvial présumé sous l'avenue des Platanes (RD56) | **pluvial présumé sous l'impasse du Haumont (VOI-18), côté nord**, via AC0131 (déclarée publique, à vérifier) |
| Variante A | branchement existant (non démontré) | **puisard d'infiltration** sur AC0268, sans rejet |
| Variante B | branchement gravitaire neuf, avenue | **branchement gravitaire neuf, impasse du Haumont** |
| Variante C | relevage vers l'avenue | **puisard de relevage (pompe) vers le pluvial nord** |
| Fil d'eau public requis (B) | ≤ 167,04 m NGF ; simulation −0,02 m (INDÉTERMINÉ) | **≤ 167,18 m NGF** ; simulation +0,23 m (FAVORABLE SOUS RÉSERVE) |

## En bref

- **Symptôme** : flaques près des façades après la pluie. Maison avec sous-sol de profondeur inconnue (déclaration du propriétaire).
- **Diagnostic** (LiDAR HD IGN) : le jardin nord-ouest forme une **cuvette** (≈ 168,0–168,1 m NGF), plus basse que l'impasse du Haumont
  (≈ 168,2–168,3). La commune est en zone **PPR argiles B2**. Un réseau EP public est **présumé** sous l'impasse (plan PLU 2018, ±5 m), à environ 7 m de la limite nord-est.
- **Variantes** :
  - **B** (gravitaire, recommandée si le levé est favorable) : drain le long de la façade NO (14,8 m), regard de décantation, clapet
    anti-retour, boîte en limite, branchement neuf par le SAGe. Il faut que le fil d'eau du collecteur public soit ≤ 167,18 m NGF (±0,15 m).
  - **A** (puisard d'infiltration) : puisard Ø1500 (volume utile 2,7 m³) placé à 7,9 m des bâtiments et à 4,8 m des limites. Il **n'est envisageable que si**
    l'essai donne une perméabilité ≥ 1·10⁻⁶ m/s et que la nappe est basse. Avec une argile (k ≈ 10⁻⁷ m/s, simulation), la vidange prend
    environ 1 400 h : variante **DÉFAVORABLE en simulation**.
  - **C** (relevage) : même cote d'arrivée que B, car la couverture du branchement public commande la profondeur. Elle n'apporte un gain que si
    la partie privée ne peut pas être gravitaire. Elle demande une pompe, une alimentation électrique et une alarme.
- **Recommandation conditionnelle** : 1) **mesures de surface** (gouttières, contre-pente, caniveau) ; 2) **investigations** : levé du fil d'eau
  du pluvial de l'impasse, essai de perméabilité et sondage de nappe, vérification du statut public d'AC0131 ; 3) **B** après accord écrit
  du SAGe si le levé est favorable, **A** seulement si l'essai est favorable, **C** en dernier recours. Drain en pied de fondation : écarté sans étude G5/G12.
- **Mitoyenneté** : aucun ouvrage à moins de 1,0 m de la limite AC0270. Pas de drain le long du mur mitoyen.

## Démarrage rapide (Linux)

```bash
cd projet_drainage_villate
# Explorateur web local (http://localhost:8765) ; accessible sur le réseau local : BIND=0.0.0.0 PORT=8791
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
| `00_pilotage/` | journal des décisions (entrées V2 datées du 20/12/2026), inventaire des sources (provenance, licence, SHA-256), hypothèses, risques, questions, décisions, manifeste |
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

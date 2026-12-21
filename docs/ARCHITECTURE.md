# Architecture technique

## Principe : une seule source de vérité

Tout part de deux entrées : les **paramètres** (`03_freecad/parametres/parametres_projet.csv`) et les **données sources** (`01_donnees_sources/`).
La bibliothèque `villate/` calcule le modèle, et tous les livrables en sont **dérivés**. On ne modifie jamais un livrable à la main.

```
parametres_projet.csv ─┐
données IGN / PLU /     ├─▶ villate/conception.py ─▶ modele_donnees.json ─┬─▶ FreeCAD (generer_maquette.py) ─▶ FCStd, STEP, DXF TechDraw
drone recalés          ─┘        │                                          │        └─▶ convertir_glb.py ─▶ GLB (application 3D)
                                 ├─▶ projet_villate.gpkg (Lambert-93)        ├─▶ 04_plans/generer_plans.py ─▶ PDF A3, SVG, DXF L93
                                 ├─▶ GeoJSON WGS84 (06_webapp/public/data)   ├─▶ 05_etudes/generer_etudes.py ─▶ notes, dossier, xlsx, brouillon SAGe
                                 └─▶ nomenclature / quantitatif / calculs   └─▶ 08_livraison/generer_livraison.py ─▶ documents web, manifeste, ZIP
```

## Modules Python (`villate/`)

| Module | Rôle |
|---|---|
| `referentiel.py` | transformations Lambert-93 (EPSG:2154) ↔ WGS84 ↔ repère local CAO. Origine E0 = 568560, N0 = 6264430, Z = altitude NGF-IGN69, sans rotation |
| `hydraulique.py` | fonctions pures et testées : pente, propagation des fils d'eau, Manning-Strickler, remplissage partiel, méthode rationnelle, ordre de grandeur Darcy, débit de fuite, faisabilité gravitaire |
| `conception.py` | lecture des données, géométrie de la maison, tracé des variantes, cotes, contrôles (collisions, couverture, limites), quantités, exports |

Les formules de calcul de l'application web (`06_webapp/public/js/calc.js`) **réimplémentent** celles de Python. Des cas partagés
(`07_verification/tests/cas_calcul.json`) garantissent que les deux donnent les mêmes résultats.

## Référentiels et unités

- SIG : RGF93 / Lambert-93 (EPSG:2154), altitudes NGF-IGN69 (MNT LiDAR HD IGN 0,5 m, incertitude retenue ±0,15 m).
- Web : WGS84 (EPSG:4326).
- CAO : repère local en mm (FreeCAD) ou en m (JSON) ; X = Est, Y = Nord. Les distances sont des distances « grille » Lambert-93.

## Identifiants

Les ouvrages ont des identifiants stables, communs au SIG, à FreeCAD, au GLB, aux plans, à la nomenclature et à l'application :

- `V-RC1` : regard de curage amont ;
- `V-R1` : regard de collecte, de décantation ou puisard ;
- `V-R3` : regard de visite ;
- `V-R2` : regard à clapet anti-retour ;
- `V-BB` : boîte de branchement publique ;
- `V-COLL` : raccordement présumé ;
- `A-PI` : puisard d'infiltration (V2) ;
- tronçons `V-DR1` (drain), `V-CP1…3` (collecteur), `V-BR1` (branchement public), `C-RF1/2` (refoulement).

## Application web

JavaScript sans framework ni étape de compilation, en modules ES : `app.js` (onglets, synthèse), `etat.js` (état partagé), `carte.js` (MapLibre),
`vue3d.js` (three.js + GLTFLoader), `profils.js` (profils en SVG et simulation), `variantes.js` (comparateur), `docs.js` (documents et checklist), `calc.js` (calculs).
Les données sont lues dans `public/data/`. L'application fonctionne hors ligne : aucune requête externe.

## Maquette FreeCAD

Groupes : `00_References` (tableur `Parametres`, origine, nord), `01_Terrain`, `02_Maison_Existant` (dont l'enveloppe d'incertitude du sous-sol et, en V2,
la maison voisine), `03_Parcelle`, `04_Reseaux_Existants`, `05_Contraintes`, `06/07/08_Variante_A/B/C`, `09_Plans_TechDraw`.
Les rayons et les largeurs de tranchée sont liés par expression au tableur. Le fichier est régénéré sans interface graphique par `freecadcmd`.

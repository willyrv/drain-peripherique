# Rapport qualité — révision AVP-0.2, version 2 (20/12/2026)

Version 2 : terrain = AC0268 seule (maisons jumelées), exutoire = pluvial présumé de l'impasse du Haumont (VOI-18) ;
variantes A puisard d'infiltration, B branchement gravitaire, C puisard de relevage. La géomatique (§1) est reprise sans changement de la V1.

Ce rapport distingue ce qui a été **calculé / téléchargé / généré / testé** de ce qui **reste à faire**. Aucun élément n'est déclaré
« conforme », « constructible » ou « validé » : il manque un relevé, une étude géotechnique et l'autorisation du SAGe.

## 1. Géomatique

| Contrôle | Résultat | Preuve |
|---|---|---|
| Données IGN téléchargées (ortho 2025, historiques, LiDAR HD MNT/MNS, RGE ALTI, PCI, BD TOPO) | 10 rasters, 11 couches vecteur, métadonnées et SHA-256 | `01_donnees_sources/donnees_sig_brutes/*.metadata.json`, `00_pilotage/inventaire_sources.csv` |
| CRS et unités des rasters/vecteurs | EPSG:2154 (m), NGF-IGN69 ; web WGS84 | rasterio/GeoPandas à la génération |
| Recalage du plan pluvial PLU | RMSE 0,58 m (156 centroïdes de bâtiments, appariés à < 3 m : contrôle non totalement indépendant) | `02_sig_photogrammetrie/transformations/transformation_plan_pluvial.json` |
| Recalage drone, image 001 | contrôle **indépendant** (129 points) : médiane 0,26 m, RMSE 0,47 m ; 14 faux appariements > 1,5 m exclus et comptés ; RMSE 0,74 m sur tous les points < 3 m | `rapport_recalage.html`, `points_controle_drone.csv` |
| Recalage drone, image 002 | contrôle indépendant (70 points) : médiane 0,30 m, RMSE 0,45 m ; RMSE 0,60 m sur tous les points < 3 m | idem |
| Classement de la couche drone | **illustrative / indicative** : rectification 2D du sol, toits décalés par parallaxe, interdit pour coter | avertissements sur la carte, les plans et le rapport |
| Aller-retour SIG → local → SIG | erreur numérique < 1e-6 m (local) et < 1 mm (WGS84 ↔ L93, PROJ) ; distincte de l'erreur de relevé | `test_transformation_aller_retour` |
| Point BAN | ±2e-6° entre la reprojection et le géocodage | `test_point_ban_wgs84` |

## 2. CAO et hydraulique

| Contrôle | Résultat |
|---|---|
| Génération FreeCAD 1.1.4 headless | 125 objets, 10 groupes (00 à 09), **0 géométrie invalide, 0 objet en erreur** |
| Collisions réseau / maison / enveloppe du sous-sol / maison voisine jumelée | aucune (booléens FreeCAD + contrôle 2D) |
| Ouvrages privés dans AC0268, à ≥ 1,0 m de la limite mitoyenne AC0270 ; BB et COLL hors parcelle | OK (tests `test_v2_*`) ; R1 à 1,04 m de la limite |
| Puisard d'infiltration A-PI : ≥ 5 m des constructions (REF-PPR-II-2-2-2a), ≥ 3 m des limites | 7,86 m / 4,79 m. **À vérifier sur place** : un objet circulaire (piscine hors-sol ?) visible sur l'orthophoto, à environ 1,5 m |
| Couverture du branchement public ≥ 0,80 m (REF-CTEP-3.1.3) | OK pour B et C (0,80 m) |
| Modification de paramètre dans une copie (recul 2,50 m, pente 1,5 %) | **OK** ; cote d'arrivée B 167,18 → 167,12 ; fouilles B 10,5 → 11,0 m³ |
| Tests unitaires Python | **27/27** (`pytest 07_verification/tests`) |
| Tests JS (cas partagés, dont 5 cas d'infiltration, + cohérence avec le modèle) | **41/41** |
| Faisabilité réelle | **INCONNU** pour A, B et C (cote publique, perméabilité et nappe non mesurées) |

## 3. Plans

| Contrôle | Résultat |
|---|---|
| 14 PDF A3 (P01, P02, P03_A/B/C, P04, P05_A/B/C, P06_1/2, P07, P08, P09) rendus en PNG | `07_verification/controle_plans/*.png`, contrôle visuel fait |
| Contrôle d'échelle (façade NO A–B = 13,19 m à 1:200) | écart 0,000 % ; format 420 × 297 mm |
| Absence de cotes inventées | fondations et sous-sol « non renseignés » ; collecteur « cote INCONNUE » ; nappe « INCONNUE » |
| Limites | P07 sans détail du puisard d'infiltration (il figure sur le profil P05_A) |

## 4. Application web

| Contrôle | Résultat |
|---|---|
| Test Playwright (Chrome système, bureau + mobile) | **104/104** ; 0 erreur console ; 0 requête externe |
| Variante A sans exutoire réseau | calcul d'infiltration réglable (perméabilité, pluie) identique au modèle |

## 5. Livraison

Manifeste SHA-256 (`00_pilotage/manifest.json`), index HTML (`08_livraison/index_livrables.html`) et archive ZIP contrôlée
(`zipfile.testzip`). Commandes : voir `README.md`.

## 6. Non disponible / non réalisé (et pourquoi)

| Élément demandé | Statut | Cause / repli |
|---|---|---|
| Orthomosaïque photogrammétrique, MNS/MNT drone, modèle 3D texturé | non réalisable | 2 images sans EXIF/GCP ; repli : rectification 2D + LiDAR HD IGN |
| IFC | non produit | pas utile à ce stade (réseaux simples), BIM présent mais export IFC non requis |
| PDF des pages TechDraw | non produit | interface graphique indisponible ; DXF TechDraw + plans matplotlib à l'échelle |
| Estimation budgétaire | non produite | pas de base de prix sourcée ; devis SAGe requis |
| Pluie de projet Montana | non intégrée | coefficients non disponibles dans le dossier ; scénario étiqueté |
| Cotes du réseau public, fondations, limites bornées, perméabilité, nappe, statut d'AC0131 | inconnus | relevés et études à commander (`00_pilotage/questions_et_validations.md`) |
| Demande au SAGe | brouillon non signé, **non envoyé** | décision du propriétaire |

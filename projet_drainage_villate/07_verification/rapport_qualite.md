# Rapport qualité — révision AVP-0.1 (20/12/2026)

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
| Génération FreeCAD 1.1.4 headless | 145 objets, 10 groupes (00 à 09), **0 géométrie invalide, 0 objet en erreur** |
| Réouverture du FCStd + recalcul | OK ; expressions Radius/Width liées au tableur `Parametres` |
| Collisions réseau / bâti / enveloppe du sous-sol | aucune (contrôle par booléen dans FreeCAD + contrôle 2D dans la conception) ; un premier tracé traversant la maison a été détecté puis corrigé (D08) |
| Modification de paramètre dans une copie (recul 2,50 m, pente 1,5 %) | **OK** : régénération du modèle, des métrés, du FCStd et du STEP ; cote requise B 167,04 → 166,86 ; fouilles B 22,3 → 24,2 m³ (`tests/rapport_test_parametrique.json`) |
| Tests unitaires Python (pente, propagation, Manning, remplissage, rationnel/drain, débit de fuite, faisabilité, unités, transformations, IDs, connexité, jonctions, absence de cote publique inventée, format CSV) | **23/23** (`pytest 07_verification/tests`) |
| Tests JS de l'application (mêmes cas partagés `cas_calcul.json` + cohérence de la simulation avec le modèle à < 1 mm) | **28/28** (`node 07_verification/tests/test_calc.mjs`) |
| Cohérence des IDs SIG / FreeCAD / GLB / plans / nomenclature / web | IDs uniques et identiques (ex. `B-CP2`) ; tests de connexité RC1 → COLL |
| Visibilité de l'incertitude altimétrique et du statut des branchements | bandes ±0,15 m (P05), statut « présumé / à vérifier », faisabilité réelle = **INCONNU** |

**Partiel :** la vérification hydraulique est limitée par l'absence de cotes publiques, de perméabilité et de pluie de projet sourcée
(intensité de simulation non sourcée, étiquetée comme telle).

## 3. Plans

| Contrôle | Résultat |
|---|---|
| 13 PDF A3 ouverts et rendus en PNG | `07_verification/controle_plans/*.png` |
| Contrôle d'échelle par mesure vectorielle (façade F-E = 24,30 m) | 121,51 mm mesurés pour 121,51 mm attendus à 1:200 ; écart 0,000 % ; format 420 × 297 mm (`controle_echelle.json`) |
| Cartouche, légende, nord, échelle graphique, statut AVANT-PROJET, champ de validation | présents sur chaque planche |
| Absence de cotes inventées | fondations et sous-sol en « zone non renseignée » (P06 corrigé : mur enterré non dessiné) ; collecteur public « cote INCONNUE » |
| Pages TechDraw FreeCAD | 3 pages dans le FCStd, export **DXF** OK ; export PDF/SVG TechDraw **non réalisé** (interface graphique indisponible) : macro `exporter_techdraw_pdf.py` fournie |

Points d'attention visuels : textes de 4,5–5,5 pt sur les plans 1:200, lisibles en A3 imprimé mais petits à l'écran.

## 4. Application web

| Contrôle | Résultat |
|---|---|
| Test Playwright avec le Chrome système, bureau 1440×900 + mobile 390×844 | **72/72** : vues, couches, opacité, swipe, variantes, clic et panneau, mesures L93, 3D (canevas, coupes, sélection 2D↔3D), simulation, exports JSON/CSV, checklist |
| Erreurs console bloquantes / requêtes vers des hôtes externes | 0 / 0 (bibliothèques vendorisées, fonctionnement hors ligne) |
| Galerie des plans | aperçus PNG + PDF (corrigé après remplissage de `documents.json`) |
| Captures | 18 PNG dans `07_verification/captures_interface/` |

Limites : étiquettes de carte en marqueurs HTML (pas de polices de glyphes locales) ; dans la simulation, le diamètre et le Strickler
ne s'appliquent qu'au collecteur PVC ; le port 8765 peut être déjà occupé (variable `PORT`).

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
| Cotes du réseau public, fondations, limites bornées, perméabilité | inconnues | relevés et études à commander (`00_pilotage/questions_et_validations.md`) |
| Demande au SAGe | brouillon non signé, **non envoyé** | décision du propriétaire |

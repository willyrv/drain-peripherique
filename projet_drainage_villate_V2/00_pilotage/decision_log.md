# Journal des décisions — révisions AVP-0.1 et AVP-0.2 (20/12/2026)

AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA. Les décisions D01 à D16 sont celles de la révision AVP-0.1 ;
les décisions D17 à D26 (révision AVP-0.2) les complètent ou les remplacent comme indiqué.

## Révision AVP-0.1

| # | Décision | Justification | Réversible ? |
|---|---|---|---|
| D01 | Référentiel Lambert-93 (EPSG:2154) ; CAO locale E0=568560, N0=6264430, Z0=0 (Z = altitude NGF), mm, sans rotation | coordonnées kilométriques évitées dans le noyau CAO ; Z direct en NGF pour éviter toute confusion de niveau | oui (villate/referentiel.py) |
| D02 | Fond de référence : BD ORTHO HR IGN de juin 2025 (GSD 0,20 m) ; MNT : LiDAR HD 0,5 m | meilleure imagerie ouverte disponible, licence compatible ; satellite écarté (résolution insuffisante) | — |
| D03 | Photos drone : rectification 2D du sol (homographie + distorsion radiale), classée « illustrative » | 2 images sans EXIF ni GCP : SfM impossible ; contrôle indépendant médiane ~0,3 m, RMSE ~0,45 m | oui (nouveau vol) |
| D04 | Plan pluvial PLU : recalage affine sur le bâti PCI (ICP + RANSAC), tracé présumé ±5 m | raster sans géoréférencement ; corrélation directe faussée par les lotissements postérieurs à 2018 | — |
| D05 | ~~Propriété présumée = AC0268 + AC0270~~ (remplacée par D17) | emprise bâtie PCI à cheval (106 + 62 m²) ; piscine du jardin dans AC0268 | à confirmer (titre) |
| D06 | Étape 1 = mesures de surface (gouttières, contre-pente, caniveau) avant tout drain | symptôme = flaques après pluie ; argiles B2 (PPR IV-2) ; débit d'un drain en argile négligeable (note hydraulique §5) | — |
| D07 | Drain DR1 peu profond (fe ≥ 0,50 m), déporté de 2,00 m le long de la façade NO seulement | cuvette NO = point bas ; repère PPR (neuf) de 2 m utilisé comme hypothèse ; façade SE trop proche de la limite (1,0 m) | paramètre recul_drain_facade |
| D08 | ~~Collecteur par le pignon ouest vers une boîte en limite sud-ouest sur l'avenue~~ (remplacée par D19) | un premier tracé vers l'angle E traversait la maison (contrôle automatique de collision) | oui |
| D09 | Clapet anti-retour dans R2, EP de toiture sur branche distincte hors clapet | sous-sol : REF-SAGE-41.2.8 ; un clapet bloque la vidange du drain : surverse de sécurité loin du bâti | — |
| D10 | Cote du collecteur public laissée VIDE ; faisabilité « réelle » = INCONNU ; simulation séparée et étiquetée | ne jamais inventer de cote | — |
| D11 | Variante D (drain en pied de fondation du sous-sol) écartée en l'état | argiles B2, fondations inconnues, exutoire forcément par relevage ; relève d'une étude G5/G12 + structure | oui, après étude |
| D12 | Aucun coût estimé | pas de base de prix sourcée ; devis SAGe nécessaire pour la partie publique | oui |
| D13 | Plans générés par matplotlib (échelle exacte, A3) depuis le modèle ; FreeCAD contient 3 pages TechDraw (vues en plan, export DXF) | export PDF/SVG TechDraw impossible sans interface graphique dans cet environnement | — |
| D14 | GLB construit à partir de la tessellation FreeCAD (trimesh), nœuds nommés par ID | l'export glTF headless de FreeCAD ne conserve ni couleurs ni métadonnées | — |
| D15 | Application web : HTML/JS vanilla + MapLibre/Three.js vendorisés, servie en localhost | fonctionnement hors ligne, peu de dépendances | — |
| D16 | Contact SAGe : travaux.branchements@sivom-sag.fr (notice 2025) | l'adresse de la note initiale n'apparaît dans aucune source | — |

## Révision AVP-0.2 (20/12/2026, demande du propriétaire)

| # | Date | Décision | Justification | Réversible ? |
|---|---|---|---|---|
| D17 | 20/12/2026 | Terrain du projet = **parcelle AC0268 seule** (591 m² cadastre, 583 m² SIG) ; remplace D05 | précision du propriétaire ; AC0270 n'est pas à lui | non (donnée du propriétaire, titre à joindre) |
| D18 | 20/12/2026 | **Maisons jumelées** : maison du propriétaire = partie NO du bâti sur AC0268 (≈ 106 m²) ; partie sur AC0270 = maison voisine BATV-JUM, hors projet ; côté D–E = mur mitoyen (≈ 6,0 m) ; aucun ouvrage à moins de 1,0 m de la limite AC0270 | le bâtiment cadastral est coupé par la limite AC0268/AC0270 ; fondations voisines inconnues | paramètre distance_min_limite_mitoyenne |
| D19 | 20/12/2026 | Exutoire présumé = **pluvial de l'impasse du Haumont** (côté nord, axe BD TOPO VOI-18), et non plus l'avenue des Platanes (RD56) ; drain DR1 orienté d'ouest (RC1) en est (R1) ; remplace D08 | AC0268 donne sur l'impasse (limite de 8,1 m) ; l'avenue n'est accessible qu'à travers AC0270 ; tracé PLU 2018 (±5 m) | oui (après récolement SAGe) |
| D20 | 20/12/2026 | AC0131 (aire goudronnée de l'impasse, entre AC0268 et la chaussée) traitée comme **domaine public déclaré, À VÉRIFIER** ; boîte BB placée sur AC0131 | déclaration du propriétaire ; une voie publique n'est normalement pas cadastrée : rétrocession à vérifier en mairie | oui (si privée : servitude ou autre implantation) |
| D21 | 20/12/2026 | Nouvelles variantes : **A** puisard d'infiltration sur AC0268 sans rejet au réseau ; **B** branchement gravitaire neuf au pluvial de l'impasse ; **C** relevage vers le même pluvial. La variante V1 « branchement existant » est supprimée ; D reste écartée | aucun branchement connu côté nord ; gestion à la parcelle prioritaire (REF-PLU-C2-2) | — |
| D22 | 20/12/2026 | Puisard A-PI Ø1,50 m (volume utile 2,74 m³ ≥ 2,24 m³ du scénario), fond à TN−2,30 m, placé automatiquement au plus loin des bâtiments (≥ 5 m, REF-PPR-II-2-2-2a) et des limites (≥ 3 m) : 7,9 m du bâti, 4,8 m des limites ; faisabilité réelle INCONNU, simulation (k = 1e-7 m/s) DEFAVORABLE | perméabilité et nappe non mesurées ; seuil k ≥ 1e-6 m/s (REF-ANN-6) ; vidange ≈ 990 h pour 48 h max ; 0,98 m³ utiles < 2,24 m³ entrants | oui (après essai de perméabilité) |
| D23 | 20/12/2026 | B : fil d'eau d'arrivée requis **≤ 167,18 m NGF** ; simulation (collecteur à TN−1,30 = 166,95) FAVORABLE_SOUS_RESERVE, marge +0,23 m (V1 : ≤ 167,04, −0,02, INDETERMINE) | tracé privé plus court vers l'impasse | recalcul automatique après levé |
| D24 | 20/12/2026 | C conservée mais **sans gain altimétrique** (même arrivée 167,18 que B, imposée par la couverture de 0,80 m du branchement public) ; à n'utiliser que si la partie privée ne peut pas être gravitaire | REF-CTEP-3.1.3 | — |
| D25 | 20/12/2026 | Impasse du Haumont considérée comme voie communale ou communautaire (À CONFIRMER) : délai ≥ 45 j (REF-CTEP-2.7) au lieu de ≥ 75 j ; règlement de voirie Muretain (REF-VOI-1.1, 1.2) à nouveau pertinent | BD TOPO : aucun classement départemental (donnée IGN, hors corpus réglementaire) | oui (après réponse de la mairie) |
| D26 | 20/12/2026 | Recommandation : étape 1 mesures de surface ; étape 2 levé du fil d'eau de l'impasse + essai de perméabilité + nappe + statut d'AC0131 ; puis B si fil d'eau ≤ 167,18 − marge et accord écrit du SAGe, A seulement si k ≥ 1e-6 m/s et nappe basse, C seulement si la partie privée ne peut pas être gravitaire | décisions conditionnées aux mesures | — |

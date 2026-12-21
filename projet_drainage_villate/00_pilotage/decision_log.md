# Journal des décisions — révision AVP-0.1 (20/12/2026)

| # | Décision | Justification | Réversible ? |
|---|---|---|---|
| D01 | Référentiel Lambert-93 (EPSG:2154) ; CAO locale E0=568560, N0=6264430, Z0=0 (Z = altitude NGF), mm, sans rotation | coordonnées kilométriques évitées dans le noyau CAO ; Z direct en NGF pour éviter toute confusion de niveau | oui (villate/referentiel.py) |
| D02 | Fond de référence : BD ORTHO HR IGN de juin 2025 (GSD 0,20 m) ; MNT : LiDAR HD 0,5 m | meilleure imagerie ouverte disponible, licence compatible ; satellite écarté (résolution insuffisante) | — |
| D03 | Photos drone : rectification 2D du sol (homographie + distorsion radiale), classée « illustrative » | 2 images sans EXIF ni GCP : SfM impossible ; contrôle indépendant médiane ~0,3 m, RMSE ~0,45 m | oui (nouveau vol) |
| D04 | Plan pluvial PLU : recalage affine sur le bâti PCI (ICP + RANSAC), tracé présumé ±5 m | raster sans géoréférencement ; corrélation directe faussée par les lotissements postérieurs à 2018 | — |
| D05 | Propriété présumée = AC0268 + AC0270 | emprise bâtie PCI à cheval (106 + 62 m²) ; piscine du jardin dans AC0268 | à confirmer (titre) |
| D06 | Étape 1 = mesures de surface (gouttières, contre-pente, caniveau) avant tout drain | symptôme = flaques après pluie ; argiles B2 (PPR IV-2) ; débit d'un drain en argile négligeable (note hydraulique §5) | — |
| D07 | Drain DR1 peu profond (fe ≥ 0,50 m), déporté de 2,00 m le long de la façade NO seulement | cuvette NO = point bas ; repère PPR (neuf) de 2 m utilisé comme hypothèse ; façade SE trop proche de la limite (1,0 m) | paramètre recul_drain_facade |
| D08 | Collecteur par le pignon ouest vers une boîte en limite sud-ouest sur l'avenue | un premier tracé vers l'angle E traversait la maison (contrôle automatique de collision) | oui |
| D09 | Clapet anti-retour dans R2, EP de toiture sur branche distincte hors clapet | sous-sol : REF-SAGE-41.2.8 ; un clapet bloque la vidange du drain : surverse de sécurité loin du bâti | — |
| D10 | Cote du collecteur public laissée VIDE ; faisabilité « réelle » = INCONNU ; simulation séparée et étiquetée | ne jamais inventer de cote | — |
| D11 | Variante D (drain en pied de fondation du sous-sol) écartée en l'état | argiles B2, fondations inconnues, exutoire forcément par relevage ; relève d'une étude G5/G12 + structure | oui, après étude |
| D12 | Aucun coût estimé | pas de base de prix sourcée ; devis SAGe nécessaire pour la partie publique | oui |
| D13 | Plans générés par matplotlib (échelle exacte, A3) depuis le modèle ; FreeCAD contient 3 pages TechDraw (vues en plan, export DXF) | export PDF/SVG TechDraw impossible sans interface graphique dans cet environnement | — |
| D14 | GLB construit à partir de la tessellation FreeCAD (trimesh), nœuds nommés par ID | l'export glTF headless de FreeCAD ne conserve ni couleurs ni métadonnées | — |
| D15 | Application web : HTML/JS vanilla + MapLibre/Three.js vendorisés, servie en localhost | fonctionnement hors ligne, peu de dépendances | — |
| D16 | Contact SAGe : travaux.branchements@sivom-sag.fr (notice 2025) | l'adresse de la note initiale n'apparaît dans aucune source | — |

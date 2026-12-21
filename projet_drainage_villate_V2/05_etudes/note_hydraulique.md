# Note hydraulique et altimétrique — avant-projet

**Projet :** drainage des eaux à faible profondeur, maison avec sous-sol (maison jumelée, partie NO sur la parcelle AC0268),
91 avenue des Platanes, 31860 Villate.
**Révision du modèle :** AVP-0.2. **Date :** 20/12/2026. **Auteur :** conception assistée par IA. **Relecture :** à faire par un BET VRD/hydraulique.

## 1. Objet et limites

Cette note examine la **faisabilité altimétrique** des variantes B et C (rejet au pluvial présumé de l'impasse du Haumont), la
**faisabilité d'infiltration** de la variante A (puisard sur AC0268, sans rejet au réseau) et l'**ordre de grandeur hydraulique**.
Aucune cote du réseau public, aucune cote de fondation, aucune perméabilité ni aucun niveau de nappe n'ont été mesurés. Les altitudes de
terrain proviennent du MNT LiDAR HD de l'IGN (pas 0,5 m, NGF-IGN69, incertitude retenue ±0.15 m).
**Aucun profil n'est définitif.** Les évolutions par rapport à la V1 sont détaillées au §2 du diagnostic.

## 2. Données et hypothèses (extrait de `parametres_projet.csv`)

| Paramètre | Valeur | Statut | Source |
|---|---|---|---|
| Recul drain / façade | 2.00 m | HYPOTHÈSE | repère PPR titre II (neuf), à faire vérifier G12/G5 |
| Distance min. à la limite mitoyenne (AC0270) | 1.00 m | HYPOTHÈSE | mur mitoyen, fondations voisines inconnues |
| Profondeur min. fil d'eau drain (A/B ; C) | 0.50 m ; 0,35 m | HYPOTHÈSE | drain peu profond (ruissellement) |
| Pente min. drain | 0.5 % | DOCUMENTÉ | REF-ATE (support ≥ 0,5 %) |
| Pente collecteur privé | 1.0 % | HYPOTHÈSE | ≥ 1 % recommandé |
| Pente min. branchement public | 1.0 % | DOCUMENTÉ | REF-CTEP-3.3.1 |
| Couverture min. réseau public | 0.80 m | DOCUMENTÉ | REF-CTEP-3.1.3 |
| Cote fil d'eau collecteur public (impasse du Haumont) | **INCONNUE** | À RELEVER | SAGe / géomètre |
| Profondeur collecteur (simulation) | 1.30 m | SCÉNARIO | non mesurée |
| Intensité de pluie (simulation) | 120 mm/h | SCÉNARIO | **non sourcée** : remplacer par Montana Météo-France (Toulouse-Blagnac), T = 20 ans (REF-CTEP-2.1) |
| Hauteur de pluie (simulation, infiltration) | 30 mm | SCÉNARIO | non sourcée |
| Perméabilité du sol (simulation) | 1e-7 m/s | SCÉNARIO | ordre de grandeur argile — essai à réaliser |
| Perméabilité minimale pour infiltrer | 1e-6 m/s | DOCUMENTÉ | REF-ANN-6 (seuil sol perméable / peu perméable) |
| Durée de vidange maximale | 48 h | HYPOTHÈSE | règle de l'art |
| Puisard d'infiltration A-PI | Ø1.50 m, fond à TN−2.30 m | HYPOTHÈSE | pré-dimensionnement |
| Distance min. puisard / construction ; / limite | 5 m ; 3 m | DOCUMENTÉ ; HYPOTHÈSE | REF-PPR-II-2-2-2a ; choix de conception |

## 3. Méthode de calcul des fils d'eau

Les fils d'eau sont propagés de l'amont (RC1, ouest) vers l'aval (est puis nord) : `z_i = min(z_sortie(i-1) − i_min·L_i ; TN_i − prof_min)`,
avec une chute de 2 cm par regard et de 5 cm au regard anti-refoulement R2. La pente est contrôlée par
`i = (fe amont − fe aval) / longueur horizontale`. Les cotes tampon (TN), fil d'eau (fe) et génératrice ne sont jamais confondues :
les profondeurs sont données au fil d'eau.

### 3.1 Variante A (drain + puisard d'infiltration A-PI)

| Tronçon | Type | L (m) | Ø ext (mm) | fe amont | fe aval | pente | prof. amont / aval (m) | Q plein (L/s) | Contrôles |
|---|---|---|---|---|---|---|---|---|---|
| A-DR1 | drain perfore | 14.79 | 90 | 167.530 | 167.456 | 0.50 % | 0.52 / 0.68 | 1.8 | OK géométrique (sous hypothèses) |
| A-CP1 | collecteur prive | 12.72 | 100 | 167.436 | 167.309 | 1.00 % | 0.70 / 0.75 | 5.6 | OK géométrique (sous hypothèses) |

### 3.2 Variante B (branchement gravitaire neuf, impasse du Haumont)

| Tronçon | Type | L (m) | Ø ext (mm) | fe amont | fe aval | pente | prof. amont / aval (m) | Q plein (L/s) | Contrôles |
|---|---|---|---|---|---|---|---|---|---|
| B-DR1 | drain perfore | 14.79 | 90 | 167.530 | 167.456 | 0.50 % | 0.52 / 0.68 | 1.8 | OK géométrique (sous hypothèses) |
| B-CP1 | collecteur prive | 5.39 | 100 | 167.436 | 167.382 | 1.00 % | 0.70 / 0.75 | 5.6 | OK géométrique (sous hypothèses) |
| B-CP2 | collecteur prive | 2.00 | 100 | 167.362 | 167.342 | 1.00 % | 0.77 / 0.85 | 5.6 | OK géométrique (sous hypothèses) |
| B-CP3 | collecteur prive | 1.30 | 100 | 167.292 | 167.273 | 1.46 % | 0.90 / 0.94 | 6.8 | OK géométrique (sous hypothèses) |
| B-BR1 | branchement public | 7.42 | 160 | 167.253 | 167.179 | 1.00 % | 0.96 / 1.07 | 18.9 | OK géométrique (sous hypothèses) |

### 3.3 Variante C (puisard + relevage vers l'impasse du Haumont)

| Tronçon | Type | L (m) | Ø ext (mm) | fe amont | fe aval | pente | prof. amont / aval (m) | Q plein (L/s) | Contrôles |
|---|---|---|---|---|---|---|---|---|---|
| C-DR1 | drain perfore | 14.79 | 90 | 167.680 | 167.606 | 0.50 % | 0.37 / 0.53 | 1.8 | OK géométrique (sous hypothèses) |
| C-RF1 | refoulement | 5.39 | 40 | 167.635 | 167.632 | — | 0.50 / 0.50 | — | OK géométrique (sous hypothèses) |
| C-RF2 | refoulement | 2.00 | 40 | 167.632 | 167.695 | — | 0.50 / 0.50 | — | OK géométrique (sous hypothèses) |
| C-CP3 | collecteur prive | 1.30 | 100 | 167.286 | 167.273 | 1.00 % | 0.91 / 0.94 | 5.6 | OK géométrique (sous hypothèses) |
| C-BR1 | branchement public | 7.42 | 160 | 167.253 | 167.179 | 1.00 % | 0.96 / 1.07 | 18.9 | OK géométrique (sous hypothèses) |

## 4. Variantes B et C — condition de raccordement gravitaire (point critique)

* Variante B : le branchement arrive au collecteur présumé de l'impasse du Haumont à **167.18 m NGF**. Un écoulement gravitaire
  n'est envisageable que si le **fil d'eau du collecteur public au point de raccordement est ≤ 167.18 m NGF**, avec une incertitude
  d'au moins ±0.15 m.
* Variante C : l'arrivée se fait aussi à **167.18 m NGF**. La couverture minimale publique de 0.80 m
  du branchement (REF-CTEP-3.1.3) impose la même profondeur dans les deux cas : **en V2, le relevage n'apporte aucun gain
  altimétrique** sur la partie publique. Il ne sert que si le levé montre que la partie privée ne peut pas être gravitaire.
* Le TN de la chaussée de l'impasse au droit du raccordement présumé vaut 168.25 m NGF (LiDAR). Sensibilité à la profondeur inconnue du collecteur :

| Profondeur collecteur sous chaussée | Fil d'eau supposé | Variante B | Variante C |
|---|---|---|---|
| 1.0 m | 167.25 | INDETERMINE (-0.07 m) | INDETERMINE (-0.07 m) |
| 1.2 m | 167.05 | INDETERMINE (+0.13 m) | INDETERMINE (+0.13 m) |
| 1.3 m | 166.95 | FAVORABLE_SOUS_RESERVE (+0.23 m) | FAVORABLE_SOUS_RESERVE (+0.23 m) |
| 1.5 m | 166.75 | FAVORABLE_SOUS_RESERVE (+0.43 m) | FAVORABLE_SOUS_RESERVE (+0.43 m) |
| 1.8 m | 166.45 | FAVORABLE_SOUS_RESERVE (+0.73 m) | FAVORABLE_SOUS_RESERVE (+0.73 m) |

**Lecture :** dans le scénario de référence (collecteur à TN−1.30 m = 166.95 m NGF),
la marge simulée est de **+0.23 m** (FAVORABLE_SOUS_RESERVE, SIMULATION). Un collecteur à moins d'environ 1,2 m sous la chaussée
rendrait la variante gravitaire indéterminée ou défavorable. Les statuts « FAVORABLE_SOUS_RESERVE » ne valent ni autorisation ni
garantie. Test de modification dans une copie (recul_drain_facade 2,00->2,50 m ; pente_collecteur 1,0->1,5 %) : cote d'arrivée requise variante B 167.18 → 167.12 m NGF ; volume de fouille B 10.49 → 11.03 m³ (résultat du test : OK).

## 5. Variante A — infiltration à la parcelle (puisard A-PI)

**Implantation (modèle) :** puisard A-PI en buses béton perforées Ø1.50 m, fond à 165.76 m NGF
(TN 168.06, soit TN−2.30 m), arrivée du collecteur A-CP1 à 167.31 m NGF.
Placé automatiquement au point de la zone admissible le plus éloigné des bâtiments : axe à **7.86 m** de la maison
(≥ 5 m, REF-PPR-II-2-2-2a), 15.6 m de la maison voisine jumelée, 12.4 m de la limite
mitoyenne et **4.79 m** de la limite de propriété la plus proche (≥ 3 m, HYPOTHÈSE).
Volume utile 2.74 m³, surface d'infiltration 5.41 m² (fond + parois sous l'arrivée, modèle).

**Méthode** (identique à `villate/conception.py`, fonction `faisabilite_infiltration`) :

* volume entrant du scénario `V_in = C_jardin × S_bassin × h_pluie` = 0.35 × 213.4 m² × 30 mm = **2.24 m³** ;
* débit d'infiltration `Q = k × S_inf` ; durée de vidange `T = V_utile / Q` ;
* statut : DEFAVORABLE si k < 1e-6 m/s ; INDETERMINE si T > 48 h ou si V_utile < V_in ; sinon FAVORABLE_SOUS_RESERVE.

**Résultat du modèle (SIMULATION, k = 1e-7 m/s, ordre de grandeur argile) :** débit
1.95 L/h, vidange **≈ 1407 h** pour 48 h maximum, volume utile
2.74 m³ < volume entrant 2.24 m³ : **DEFAVORABLE**. SIMULATION — perméabilité 1e-07 m/s (ordre de grandeur argile), pluie 30 mm : valeurs NON MESURÉES / NON SOURCÉES.

**Sensibilité à la perméabilité** (mêmes formules, même puisard, même pluie) :

| Perméabilité k | Débit d'infiltration | Durée de vidange | Critère 48 h | V_utile ≥ V_in ? | Statut (SIMULATION) |
|---|---|---|---|---|---|
| 1e-7 m/s | 1.95 L/h | 1 406.9 h | > 48 h | oui (2.74 / 2.24 m³) | **DEFAVORABLE** |
| 1e-6 m/s | 19.48 L/h | 140.7 h | > 48 h | oui (2.74 / 2.24 m³) | **INDETERMINE** |
| 1e-5 m/s | 194.76 L/h | 14.1 h | ≤ 48 h | oui (2.74 / 2.24 m³) | **FAVORABLE_SOUS_RESERVE** |
| 1e-4 m/s | 1947.60 L/h | 1.4 h | ≤ 48 h | oui (2.74 / 2.24 m³) | **FAVORABLE_SOUS_RESERVE** |

**Lecture :**

1. Sous 1e-6 m/s (argile probable), l'infiltration est **défavorable** (REF-ANN-6 : sol peu perméable → stockage-restitution).
2. Il faudrait k ≥ 2.9e-06 m/s pour vider le puisard en 48 h.
3. Volume : le puisard Ø1.50 m offre 2.74 m³ utiles pour 2.24 m³ entrants dans le scénario
   (suffisant pour cette pluie **non sourcée**). Le dimensionnement sera à reprendre avec la pluie
   de projet Montana et la perméabilité mesurée, et seulement si la nappe reste à au moins 1 m sous le fond
   (REF-CTEP-5, qui renvoie au §4.1 du cahier EP).
4. **Préalables obligatoires** : essai de perméabilité (Porchet ou Matsuo) au niveau du fond envisagé (TN−2.30 m)
   et sondage / piézomètre de nappe en saison humide. Faisabilité réelle : **INCONNU**.
5. Argiles B2 : infiltrer de l'eau concentrée dans un sol gonflant près d'une construction peut provoquer des mouvements différentiels.
   Le puisard reste à ≥ 5 m de la maison **et de la maison voisine jumelée** ; aucun rejet ni débordement vers les fonds voisins
   (REF-PLU-C2-2). Avis géotechnique requis.

## 6. Débits : ne pas confondre ruissellement et drainage

| Grandeur | Méthode | Valeur | Commentaire |
|---|---|---|---|
| Ruissellement de toiture (106 m², C = 0,95) | rationnelle Q = C·i·A | 3.4 L/s | eaux de gouttières : réseau EP séparé, jamais dans le drain |
| Ruissellement du jardin (478 m², C = 0.35) | rationnelle | 5.6 L/s | collecte de surface (pentes, caniveau) |
| Débit d'un drain en argile (k = 1e-7 m/s, L = 14.8 m) | Darcy simplifié 2·k·i·h·L | 0.0015 L/s | ordre de grandeur ; × 100 si k = 1e-5 (0.15 L/s) |
| Capacité collecteur Ø100 (Di 93.6 mm, i = 1.0 %, K = 100) | Manning-Strickler, pleine section | 5.6 L/s | remplissage pour le drain à k = 1e-5 : y/D = 0.11 |
| Débit de fuite de référence 10 / 5 L/s/ha × 591 m² | REF-CTEP-2.1 | 0.59 / 0.30 L/s | **indicatif**, ne vaut pas autorisation pour un drain |
| Volume pour écrêter le jardin à 10 L/s/ha pendant 30 min (borne simple) | (Qe − Qf)·t | 9.0 m³ | illustre pourquoi le ruissellement ne doit pas être envoyé tel quel au réseau |

**Conclusions :**

1. En sol argileux, un drain enterré ne capte qu'un débit très faible : il **ne résout pas** des flaques de surface. Le symptôme décrit
   (flaques après la pluie) relève d'abord du **ruissellement** : contrôle des descentes de gouttières (≈ 3.4 L/s en pointe de scénario,
   à éloigner des façades par un réseau étanche), contre-pente du terrain sur 2 m (MS1) et caniveau de collecte si besoin (REF-PPR-IV-2).
2. Les débits du drain sont très inférieurs à la capacité d'un Ø100 et au débit de fuite de référence : le dimensionnement est gouverné
   par l'altimétrie (B, C), la perméabilité (A), l'entretien et la protection anti-refoulement, pas par le diamètre.
3. Envoyer le ruissellement du jardin au réseau imposerait un stockage-régulation (ordre de 9 m³ dans le scénario) : à éviter,
   et à soumettre au SAGe le cas échéant (REF-SAGE-32).

## 7. Mise en charge du réseau public et refoulement (B, C)

Le sous-sol impose une protection anti-refoulement (REF-SAGE-41.2.8), prévue dans le regard R2, accessible et visitable. Un clapet
**bloque aussi la vidange du drain** tant que le collecteur est en charge : l'eau s'accumule alors dans le drain et dans R1. Mesures prévues :
fosse de décantation et volume de R1, surverse de sécurité **vers le jardin à plus de 5 m de la maison et de la maison voisine**
(jamais vers les fondations, le mur mitoyen ou les fonds voisins, REF-PLU-C2-2), et EP de toiture **sur une branche distincte** qui ne
traverse pas le clapet du drain. En cas de fermeture prolongée, la situation n'est pas plus défavorable qu'aujourd'hui, puisque la cuvette
du jardin se remplit déjà. Le niveau de mise en charge du collecteur de l'impasse est inconnu et doit être demandé au SAGe.

## 8. Relevage (variante C) — illustration conditionnelle

Puisard Ø800, volume utile 0.60 m³, pompe EP avec flotteur, alarme de niveau haut, clapet en sortie de
pompe. Refoulement PE Ø40 sur 7.4 m. À 1 L/s : vitesse 1.20 m/s, perte linéaire 45 mm/m (Darcy, λ = 0,02),
hauteur géométrique 0.89 m, **HMT ≈ 1.3 m** (+20 % de singularités). Le volume utile offre 1 h d'autonomie
au débit de drain le plus pessimiste du scénario (k = 1e-5). Panne : surverse de sécurité vers le jardin, loin du bâti et de la limite
mitoyenne. Rappel : en V2, C arrive à la même cote que B (167.18 m NGF) ; son seul intérêt est un drain moins profond (0,35 m) et
l'indépendance vis-à-vis du profil privé. À dimensionner après mesures, et à faire accepter par le SAGe.

## 9. Incertitudes et décisions

* TN : ±0.15 m, plus fort au pied du bâti. Fil d'eau public de l'impasse : inconnu (écart possible > 0,5 m).
  Position du collecteur : plan PLU 2018 recalé, ±5 m.
* La marge de la section 4 (+0.23 m) est du même ordre que les incertitudes : **aucune décision de travaux gravitaires sans levé.**
* Variante A : aucune décision sans essai de perméabilité ni sondage de nappe ; la simulation est défavorable.
* Les données qui déclencheront la régénération du modèle (`./regenerer_tout.sh`) : fil d'eau du pluvial de l'impasse, cotes TN levées,
  perméabilité mesurée et niveau de nappe, positions des descentes EP et regards existants, cote du plancher bas et des fondations,
  statut foncier d'AC0131.

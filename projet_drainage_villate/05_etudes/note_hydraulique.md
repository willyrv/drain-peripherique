# Note hydraulique et altimétrique — avant-projet

**Projet :** drainage des eaux à faible profondeur, maison avec sous-sol, 91 avenue des Platanes, 31860 Villate.
**Révision du modèle :** AVP-0.1. **Date :** 20/12/2026. **Auteur :** conception assistée par IA. **Validation :** à faire par un BET VRD/hydraulique.

## 1. Objet et limites

Cette note vérifie la **faisabilité altimétrique** et l'**ordre de grandeur hydraulique** des variantes A, B, C. Aucune cote du réseau
public, aucune cote de fondation, aucune perméabilité ni aucun niveau de nappe n'ont été mesurés. Les altitudes de terrain proviennent du
MNT LiDAR HD de l'IGN (pas 0,5 m, NGF-IGN69, incertitude retenue ±0.15 m). **Aucun profil n'est définitif.**

## 2. Données et hypothèses (extrait de `parametres_projet.csv`)

| Paramètre | Valeur | Statut | Source |
|---|---|---|---|
| Recul drain / façade | 2.00 m | HYPOTHÈSE | repère PPR titre II (neuf), à valider G12/G5 |
| Profondeur min. fil d'eau drain (A/B ; C) | 0.50 m ; 0,35 m | HYPOTHÈSE | drain peu profond (ruissellement) |
| Pente min. drain | 0.5 % | DOCUMENTÉ | REF-ATE (support ≥ 0,5 %) |
| Pente collecteur privé | 1.0 % | HYPOTHÈSE | ≥ 1 % recommandé |
| Pente min. branchement public | 1.0 % | DOCUMENTÉ | REF-CTEP-3.3.1 |
| Couverture min. réseau public | 0.80 m | DOCUMENTÉ | REF-CTEP-3.1.3 |
| Cote fil d'eau collecteur public | **INCONNUE** | À RELEVER | SAGe / géomètre |
| Profondeur collecteur (simulation) | 1.30 m | SCÉNARIO | non mesurée |
| Intensité de pluie (simulation) | 120 mm/h | SCÉNARIO | **non sourcée** : remplacer par Montana Météo-France (Toulouse-Blagnac), T = 20 ans (REF-CTEP-2.1) |
| Perméabilité du sol (simulation) | 1e-07 m/s | SCÉNARIO | argile — essai à réaliser |

## 3. Méthode de calcul des fils d'eau

Les fils d'eau sont propagés de l'amont (RC1) vers l'aval : `z_i = min(z_sortie(i-1) − i_min·L_i ; TN_i − prof_min)`,
avec une chute de 2 cm par regard et de 5 cm au regard anti-refoulement R2. La pente est contrôlée par
`i = (fe amont − fe aval) / longueur horizontale`. Les cotes tampon (TN), fil d'eau (fe) et génératrice ne sont jamais confondues :
les profondeurs sont données au fil d'eau.

### 3.1 Variante B (A identique côté privé)

| Tronçon | Type | L (m) | Ø ext (mm) | fe amont | fe aval | pente | prof. amont / aval (m) | Q plein (L/s) | Contrôles |
|---|---|---|---|---|---|---|---|---|---|
| B-DR1.1 | drain perfore | 13.24 | 90 | 167.882 | 167.618 | 1.99 % | 0.52 / 0.50 | 3.7 | OK géométrique (sous hypothèses) |
| B-DR1.2 | drain perfore | 13.24 | 90 | 167.598 | 167.532 | 0.50 % | 0.52 / 0.52 | 1.8 | OK géométrique (sous hypothèses) |
| B-CP1 | collecteur prive | 11.74 | 100 | 167.512 | 167.395 | 1.00 % | 0.54 / 0.74 | 5.6 | OK géométrique (sous hypothèses) |
| B-CP2 | collecteur prive | 20.71 | 100 | 167.375 | 167.167 | 1.00 % | 0.76 / 1.26 | 5.6 | OK géométrique (sous hypothèses) |
| B-CP3 | collecteur prive | 1.30 | 100 | 167.117 | 167.104 | 1.00 % | 1.31 / 1.28 | 5.6 | tranchée > 1,30 m : blindage obligatoire |
| B-BR1 | branchement public | 4.26 | 160 | 167.084 | 167.042 | 0.98 % | 1.30 / 1.32 | 18.8 | tranchée > 1,30 m : blindage obligatoire |

### 3.2 Variante C (puisard + relevage)

| Tronçon | Type | L (m) | Ø ext (mm) | fe amont | fe aval | pente | prof. amont / aval (m) | Q plein (L/s) | Contrôles |
|---|---|---|---|---|---|---|---|---|---|
| C-DR1.1 | drain perfore | 13.24 | 90 | 168.032 | 167.768 | 1.99 % | 0.37 / 0.35 | 3.7 | OK géométrique (sous hypothèses) |
| C-DR1.2 | drain perfore | 13.24 | 90 | 167.748 | 167.682 | 0.50 % | 0.37 / 0.37 | 1.8 | OK géométrique (sous hypothèses) |
| C-RF1 | refoulement | 11.74 | 40 | 167.550 | 167.632 | — | 0.50 / 0.50 | — | OK géométrique (sous hypothèses) |
| C-RF2 | refoulement | 20.71 | 40 | 167.632 | 167.932 | — | 0.50 / 0.50 | — | OK géométrique (sous hypothèses) |
| C-CP3 | collecteur prive | 1.30 | 100 | 167.455 | 167.442 | 1.00 % | 0.98 / 0.94 | 5.6 | OK géométrique (sous hypothèses) |
| C-BR1 | branchement public | 4.26 | 160 | 167.422 | 167.380 | 0.98 % | 0.96 / 0.98 | 18.8 | OK géométrique (sous hypothèses) |

## 4. Condition de raccordement gravitaire (le point critique)

* Variante A/B : le branchement arrive au collecteur à **167.04 m NGF**. Un écoulement gravitaire n'est envisageable que si le
  **fil d'eau du collecteur public au point de raccordement est ≤ 167.04 m NGF**, avec une incertitude d'au moins ±0.15 m.
* Variante C : grâce au relevage, l'arrivée se fait à **167.38 m NGF**, calée par la couverture minimale publique de 0,80 m.
* Le TN de la chaussée au droit du raccordement présumé vaut 168.36 m NGF (LiDAR). Sensibilité à la profondeur inconnue du collecteur :

| Profondeur collecteur sous chaussée | Fil d'eau supposé | Variante A/B | Variante C |
|---|---|---|---|
| 1.0 m | 167.36 | DEFAVORABLE (-0.32 m) | INDETERMINE (+0.02 m) |
| 1.2 m | 167.16 | INDETERMINE (-0.12 m) | FAVORABLE_SOUS_RESERVE (+0.22 m) |
| 1.3 m | 167.06 | INDETERMINE (-0.02 m) | FAVORABLE_SOUS_RESERVE (+0.32 m) |
| 1.5 m | 166.86 | FAVORABLE_SOUS_RESERVE (+0.18 m) | FAVORABLE_SOUS_RESERVE (+0.52 m) |
| 1.8 m | 166.56 | FAVORABLE_SOUS_RESERVE (+0.48 m) | FAVORABLE_SOUS_RESERVE (+0.82 m) |

**Lecture :** la variante gravitaire n'est réaliste que si le collecteur est à environ 1,3 m ou plus sous la chaussée. Les statuts
« FAVORABLE_SOUS_RÉSERVE » ne valent ni conformité ni autorisation. Test de modification dans une copie (recul_drain_facade 2,00->2,50 m ; pente_collecteur 1,0->1,5 %) : cote d'arrivée requise variante B 167.04 → 166.86 m NGF ; volume de fouille B 22.31 → 24.22 m³ (verdict OK).

## 5. Débits : ne pas confondre ruissellement et drainage

| Grandeur | Méthode | Valeur | Commentaire |
|---|---|---|---|
| Ruissellement de toiture (168 m², C = 0,95) | rationnelle Q = C·i·A | 5.3 L/s | eaux de gouttières : réseau EP séparé, jamais dans le drain |
| Ruissellement du jardin (759 m², C = 0.35) | rationnelle | 8.8 L/s | collecte de surface (pentes, caniveau) |
| Débit d'un drain en argile (k = 1e-07 m/s, L = 26.5 m) | Darcy simplifié 2·k·i·h·L | 0.0026 L/s | ordre de grandeur ; × 100 si k = 1e-5 (0.26 L/s) |
| Capacité collecteur Ø100 (Di 93.6 mm, i = 1.0 %, K = 100) | Manning-Strickler, pleine section | 5.6 L/s | remplissage pour le drain à k = 1e-5 : y/D = 0.15 |
| Débit de fuite de référence 10 / 5 L/s/ha × 591 m² | REF-CTEP-2.1 | 0.59 / 0.30 L/s | **indicatif**, ne vaut pas autorisation pour un drain |
| Volume pour écrêter le jardin à 10 L/s/ha pendant 30 min (borne simple) | (Qe − Qf)·t | 14.9 m³ | illustre pourquoi le ruissellement ne doit pas être envoyé tel quel au réseau |

**Conclusions :**
1. En sol argileux, un drain enterré ne capte qu'un débit très faible : il **ne résout pas** des flaques de surface. Le symptôme décrit
   (flaques après la pluie) relève d'abord du **ruissellement** : contrôle des descentes de gouttières (≈ 5.3 L/s en pointe de scénario,
   à éloigner des façades par un réseau étanche), contre-pente du terrain sur 2 m (MS1) et caniveau de collecte si besoin (REF-PPR-IV-2).
2. Les débits du drain sont très inférieurs à la capacité d'un Ø100 et au débit de fuite de référence : le dimensionnement est gouverné
   par l'altimétrie, l'entretien et la protection anti-refoulement, pas par le diamètre.
3. Envoyer le ruissellement du jardin au réseau imposerait un stockage-régulation (ordre de 10 à 15 m³ dans le scénario) : à éviter,
   et à soumettre au SAGe le cas échéant (REF-SAGE-32).

## 6. Mise en charge du réseau public et refoulement

Le sous-sol impose une protection anti-refoulement (REF-SAGE-41.2.8), prévue dans le regard R2, accessible et visitable. Un clapet
**bloque aussi la vidange du drain** tant que le collecteur est en charge : l'eau s'accumule alors dans le drain et dans R1. Mesures prévues :
fosse de décantation et volume de R1, surverse de sécurité **vers le jardin à plus de 5 m de la maison** (jamais vers les fondations ni
chez le voisin), et EP de toiture **sur une branche distincte** qui ne traverse pas le clapet du drain. En cas de fermeture prolongée, la
situation n'est pas plus défavorable qu'aujourd'hui, puisque la cuvette du jardin se remplit déjà. Le niveau de mise en charge du
collecteur est inconnu et doit être demandé au SAGe.

## 7. Relevage (variante C) — illustration conditionnelle

Puisard Ø800, volume utile 0.60 m³, pompe EP avec flotteur, alarme de niveau haut, clapet en sortie de
pompe. Refoulement PE Ø40 sur 32.5 m. À 1 L/s : vitesse 1.20 m/s, perte linéaire 45 mm/m (Darcy, λ = 0,02),
hauteur géométrique 1.05 m, **HMT ≈ 2.8 m** (+20 % de singularités). Le volume utile offre 1 h d'autonomie
au débit de drain le plus pessimiste du scénario (k = 1e-5). Panne : surverse de sécurité vers le jardin, loin du bâti. À dimensionner
après mesures, et à faire accepter par le SAGe.

## 8. Incertitudes et décisions

* TN : ±0.15 m, plus fort au pied du bâti. Fil d'eau public : inconnu (écart possible > 0,5 m).
* Les marges de la section 4 sont du même ordre que les incertitudes : **aucune décision de travaux gravitaires sans levé.**
* Les données qui déclencheront la régénération du modèle (`./regenerer_tout.sh`) : fil d'eau public, cotes TN levées, positions des
  descentes EP et regards existants, cote du plancher bas et des fondations, perméabilité mesurée.

# Versions du projet

| Version | Dossier | Révision | Date | Statut |
|---|---|---|---|---|
| 1 | `projet_drainage_villate/` | AVP-0.1 | 20/12/2026 | conservée pour comparaison |
| 2 | `projet_drainage_villate_V2/` | AVP-0.2 | 20/12/2026 | **actuelle** |

La V2 a été créée en copiant la V1, puis adaptée à trois précisions du propriétaire. La V1 n'a pas été modifiée.

## Précisions du propriétaire à l'origine de la V2

1. **Le terrain est exactement la parcelle AC0268.** La V1 supposait AC0268 + AC0270, parce que le bâtiment cadastral débordait sur AC0270.
2. **Maisons jumelées.** La limite AC0268/AC0270 coupe le bâtiment perpendiculairement, et l'orthophoto montre deux toitures distinctes. La maison
   du projet est la partie NO, sur AC0268 (≈ 106 m²). La partie sur AC0270 est la maison voisine. Le côté D–E (≈ 6,0 m) est un mur mitoyen.
3. **Raccordement au pluvial nord**, sous l'impasse du Haumont (axe BD TOPO `VOI-18`), au lieu de l'avenue des Platanes (RD56).
   La bande goudronnée AC0131, entre AC0268 et l'impasse, est déclarée publique par le propriétaire. C'est à vérifier, car une voie publique n'est normalement pas cadastrée.
4. Le propriétaire veut étudier à la fois un **branchement** et un **puisard**, sous les deux formes : puisard d'infiltration et puisard de relevage.

## Comparaison chiffrée (simulations étiquetées ; aucune cote publique mesurée)

| Indicateur | V1 (AVP-0.1) | V2 (AVP-0.2) |
|---|---|---|
| Terrain | AC0268 + AC0270, ≈ 927 m² SIG | AC0268, 583 m² SIG (591 m² au cadastre) |
| Exutoire | pluvial présumé de l'avenue (RD56, départementale : délai ≥ 75 jours) | pluvial présumé de l'impasse du Haumont (voie communale ou communautaire présumée) |
| Drain | façade NO, vers l'ouest puis contournement de la maison | façade NO, 14,8 m, d'ouest en est, vers l'impasse |
| Collecteur privé (B) | 33,8 m | 8,7 m |
| Fouilles (B) | 22,3 m³ | 10,5 m³ |
| Fil d'eau public requis (B) | ≤ 167,04 m NGF | ≤ 167,18 m NGF |
| Simulation B (collecteur à TN − 1,30 m) | −0,02 m → INDETERMINE | +0,23 m → FAVORABLE_SOUS_RESERVE |
| Variante A | réutiliser un branchement existant (non démontré) | puisard d'infiltration Ø1500, fond à TN − 2,30 m, à 7,9 m des bâtiments et 4,8 m des limites |
| Simulation A | — | k = 1·10⁻⁷ m/s (argile) : vidange ≈ 1 400 h → DEFAVORABLE ; il faut k ≥ 1·10⁻⁶ m/s (REF-ANN-6) |
| Variante C | relevage vers l'avenue, arrivée 167,38 | relevage vers le nord, même arrivée que B (167,18) : aucun gain altimétrique |

## Lettres des variantes : attention

Les lettres **ne désignent pas** les mêmes solutions d'une version à l'autre :

| Lettre | V1 | V2 |
|---|---|---|
| A | branchement EP privé existant | puisard d'infiltration (sans rejet) |
| B | branchement gravitaire neuf, avenue | branchement gravitaire neuf, impasse du Haumont |
| C | puisard + relevage vers l'avenue | puisard + relevage vers le pluvial nord |
| D | drain en pied de fondation : écarté | écarté |

Le journal des décisions (`projet_drainage_villate_V2/00_pilotage/decision_log.md`, entrées D17 à D26) retrace chaque choix de la V2.

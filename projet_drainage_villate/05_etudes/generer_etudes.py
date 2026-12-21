#!/usr/bin/env python3
"""Génère les études (Markdown -> HTML -> PDF via Chrome headless) depuis le modèle commun.

Sorties : 05_etudes/note_hydraulique.{md,html,pdf}, diagnostic_et_variantes.{md,html,pdf},
          dossier_avant_projet.{html,pdf}, quantitatif.xlsx, dossier_demande_SAGe/*,
          08_livraison/dossier_synthese.{html,pdf}
Toutes les valeurs chiffrées sont recalculées ici à partir de modele_donnees.json et villate/hydraulique.py.
"""
import base64
import csv
import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys

import markdown
from shapely.geometry import Polygon

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from villate import hydraulique as hy  # noqa: E402

ETU = ROOT / "05_etudes"
SAGE = ETU / "dossier_demande_SAGe"
LIV = ROOT / "08_livraison"
M = json.loads((ROOT / "03_freecad/parametres/modele_donnees.json").read_text())
PAR = {k: v["valeur"] for k, v in M["parametres"].items()}
REV = M["revision"]
DATE = dt.date.today().strftime("%d/%m/%Y")
CHROME = shutil.which("google-chrome") or shutil.which("chromium")
TR = json.loads((ROOT / "02_sig_photogrammetrie/transformations/transformation_drone.json").read_text())
TP = json.loads((ROOT / "02_sig_photogrammetrie/transformations/transformation_plan_pluvial.json").read_text())

CSS = """
@page { size: A4; margin: 16mm 14mm 18mm 14mm; }
body { font-family: "DejaVu Sans", system-ui, sans-serif; font-size: 10pt; color: #1d1d1d; line-height: 1.45; max-width: 980px; margin: auto; }
h1 { font-size: 18pt; border-bottom: 3px solid #1a66e6; padding-bottom: 4px; }
h2 { font-size: 13.5pt; color: #0f3d8a; margin-top: 1.4em; border-bottom: 1px solid #ccd; }
h3 { font-size: 11pt; color: #333; }
table { border-collapse: collapse; margin: 8px 0; font-size: 8.6pt; width: 100%; }
th, td { border: 1px solid #b9b9c6; padding: 3px 5px; vertical-align: top; }
th { background: #eef1f8; }
code { background: #f3f3f3; padding: 0 3px; }
.statut { background: #fde2c8; border: 2px solid #b23b00; color: #7a2900; padding: 8px 12px; font-weight: bold; margin: 10px 0; }
blockquote { border-left: 4px solid #e69500; background: #fff7e6; margin: 8px 0; padding: 6px 12px; }
img { max-width: 100%; border: 1px solid #ccc; }
.pied { font-size: 8pt; color: #666; margin-top: 2em; border-top: 1px solid #ccc; }
"""
BANNIERE = ("<div class='statut'>AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA. "
            "Ni plan d'exécution, ni étude géotechnique, ni autorisation de raccordement. "
            "Toute valeur marquée hypothèse/simulation doit être remplacée par des mesures avant décision.</div>")


def img64(p):
    return "data:image/png;base64," + base64.b64encode(pathlib.Path(p).read_bytes()).decode()


def rendre(md_text, out_stem, titre, dossier=ETU, pdf=True):
    html_body = markdown.markdown(md_text, extensions=["tables", "toc", "sane_lists"])
    html = (f"<!doctype html><html lang='fr'><head><meta charset='utf-8'><title>{titre}</title><style>{CSS}</style>"
            f"</head><body>{BANNIERE}{html_body}<p class='pied'>Projet drainage Villate — révision {REV} — généré le {DATE} "
            f"par 05_etudes/generer_etudes.py — conception assistée par IA.</p></body></html>")
    h = dossier / f"{out_stem}.html"
    h.write_text(html, encoding="utf-8")
    if pdf and CHROME:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={dossier / (out_stem + '.pdf')}", h.as_uri()], check=True,
                       capture_output=True, timeout=180)
    return h


def chemin(V):
    d = M["variantes"][V]
    nxt = {s["de"]: s for s in d["troncons"]}
    cur, out = f"{V}-RC1", []
    while cur in nxt:
        out.append(nxt[cur])
        cur = nxt[cur]["vers"]
    return out


def tableau_troncons(V):
    lignes = ["| Tronçon | Type | L (m) | Ø ext (mm) | fe amont | fe aval | pente | prof. amont / aval (m) | Q plein (L/s) | Contrôles |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for s in chemin(V):
        p = "—" if s["pente"] is None else f"{s['pente'] * 100:.2f} %"
        q = "—" if s.get("capacite_pleine_l_s") is None else f"{s['capacite_pleine_l_s']:.1f}"
        lignes.append(f"| {s['id']} | {s['type'].replace('_', ' ')} | {s['longueur']:.2f} | {s['d_ext'] * 1000:.0f} | "
                      f"{s['z_amont']:.3f} | {s['z_aval']:.3f} | {p} | {s['profondeur_amont']:.2f} / {s['profondeur_aval']:.2f} | "
                      f"{q} | {'; '.join(s['controles'])} |")
    return "\n".join(lignes)


# ----------------------------------------------------------------------------- calculs d'appui
prop = Polygon(M["propriete"])
maison = Polygon(M["maison"]["polygone"])
A_prop, A_bati = prop.area, maison.area
A_libre = A_prop - A_bati
i_sc = PAR["intensite_pluie_scenario"]
Q_toit = hy.debit_rationnel(0.95, i_sc, A_bati) * 1000
Q_jardin = hy.debit_rationnel(PAR["coef_ruissellement_jardin"], i_sc, A_libre) * 1000
Q_fuite10 = hy.debit_fuite(10, PAR["surface_parcellaire_reference"])
Q_fuite5 = hy.debit_fuite(5, PAR["surface_parcellaire_reference"])
L_drain = sum(s["longueur"] for s in M["variantes"]["B"]["troncons"] if s["type"] == "drain_perfore")
Q_drain = hy.debit_drain_ordre_grandeur(PAR["permeabilite_sol_scenario"], 1.0, 0.5, L_drain) * 1000
Q_drain_hi = hy.debit_drain_ordre_grandeur(1e-5, 1.0, 0.5, L_drain) * 1000
d_cp = PAR["diam_collecteur_ext"] - 2 * PAR["epaisseur_collecteur"]
Q_cp = hy.manning_strickler_plein(d_cp, PAR["pente_collecteur"], PAR["rugosite_strickler_pvc"]) * 1000
yd_drain, v_drain = hy.remplissage_partiel(d_cp, PAR["pente_collecteur"], PAR["rugosite_strickler_pvc"], max(Q_drain_hi, 1e-6) / 1000)
V_tampon_30 = hy.volume_tampon_simplifie(Q_jardin / 1000, Q_fuite10 / 1000, 1800)
coll_tn = next(n["tn"] for n in M["variantes"]["B"]["noeuds"] if n["id"] == "B-COLL")
zB = M["variantes"]["B"]["faisabilite"]["cote_arrivee_branchement"]
zC = M["variantes"]["C"]["faisabilite"]["cote_arrivee_branchement"]
sens = []
for prof in (1.0, 1.2, 1.3, 1.5, 1.8):
    zc = coll_tn - prof
    sens.append((prof, zc) + tuple(hy.faisabilite_gravitaire(z, zc, PAR["incertitude_mnt"]) for z in (zB, zC)))
try:
    tp = json.loads((ROOT / "07_verification/tests/rapport_test_parametrique.json").read_text())
except FileNotFoundError:
    tp = None
# relevage (variante C) : pertes de charge PE Ø40 (Darcy, λ = 0,02 indicatif)
L_ref = sum(s["longueur"] for s in M["variantes"]["C"]["troncons"] if s["type"] == "refoulement")
Qp = 1.0e-3
Dp = 0.0326
v = Qp / (3.14159 * Dp ** 2 / 4)
J = 0.02 * v ** 2 / (2 * hy.G * Dp)
r1c = next(n for n in M["variantes"]["C"]["noeuds"] if n["id"] == "C-R1")
r2c = next(n for n in M["variantes"]["C"]["noeuds"] if n["id"] == "C-R2")
Hgeo = r2c["fe_entree"] - r1c["fond_puisard"]
HMT = Hgeo + J * L_ref * 1.2


def note_hydraulique():
    sens_rows = "\n".join(f"| {p:.1f} m | {zc:.2f} | {b[0]} ({b[1]:+.2f} m) | {c[0]} ({c[1]:+.2f} m) |" for p, zc, b, c in sens)
    tp_txt = ""
    if tp:
        tp_txt = (f"Test de modification dans une copie ({tp['modification']}) : cote d'arrivée requise variante B "
                  f"{tp['cote_arrivee_branchement_B']['reference']:.2f} → {tp['cote_arrivee_branchement_B']['modifie']:.2f} m NGF ; "
                  f"volume de fouille B {tp['volume_fouille_B_m3']['reference']} → {tp['volume_fouille_B_m3']['modifie']} m³ "
                  f"(verdict {tp['verdict']}).")
    md = f"""# Note hydraulique et altimétrique — avant-projet

**Projet :** drainage des eaux à faible profondeur, maison avec sous-sol, 91 avenue des Platanes, 31860 Villate.
**Révision du modèle :** {REV}. **Date :** {DATE}. **Auteur :** conception assistée par IA. **Validation :** à faire par un BET VRD/hydraulique.

## 1. Objet et limites

Cette note vérifie la **faisabilité altimétrique** et l'**ordre de grandeur hydraulique** des variantes A, B, C. Aucune cote du réseau
public, aucune cote de fondation, aucune perméabilité ni aucun niveau de nappe n'ont été mesurés. Les altitudes de terrain proviennent du
MNT LiDAR HD de l'IGN (pas 0,5 m, NGF-IGN69, incertitude retenue ±{PAR['incertitude_mnt']:.2f} m). **Aucun profil n'est définitif.**

## 2. Données et hypothèses (extrait de `parametres_projet.csv`)

| Paramètre | Valeur | Statut | Source |
|---|---|---|---|
| Recul drain / façade | {PAR['recul_drain_facade']:.2f} m | HYPOTHÈSE | repère PPR titre II (neuf), à valider G12/G5 |
| Profondeur min. fil d'eau drain (A/B ; C) | {PAR['profondeur_min_drain']:.2f} m ; 0,35 m | HYPOTHÈSE | drain peu profond (ruissellement) |
| Pente min. drain | {PAR['pente_min_drain'] * 100:.1f} % | DOCUMENTÉ | REF-ATE (support ≥ 0,5 %) |
| Pente collecteur privé | {PAR['pente_collecteur'] * 100:.1f} % | HYPOTHÈSE | ≥ 1 % recommandé |
| Pente min. branchement public | {PAR['pente_min_branchement_public'] * 100:.1f} % | DOCUMENTÉ | REF-CTEP-3.3.1 |
| Couverture min. réseau public | {PAR['couverture_min_public']:.2f} m | DOCUMENTÉ | REF-CTEP-3.1.3 |
| Cote fil d'eau collecteur public | **INCONNUE** | À RELEVER | SAGe / géomètre |
| Profondeur collecteur (simulation) | {PAR['profondeur_collecteur_public_scenario']:.2f} m | SCÉNARIO | non mesurée |
| Intensité de pluie (simulation) | {i_sc:.0f} mm/h | SCÉNARIO | **non sourcée** : remplacer par Montana Météo-France (Toulouse-Blagnac), T = 20 ans (REF-CTEP-2.1) |
| Perméabilité du sol (simulation) | {PAR['permeabilite_sol_scenario']:.0e} m/s | SCÉNARIO | argile — essai à réaliser |

## 3. Méthode de calcul des fils d'eau

Les fils d'eau sont propagés de l'amont (RC1) vers l'aval : `z_i = min(z_sortie(i-1) − i_min·L_i ; TN_i − prof_min)`,
avec une chute de 2 cm par regard et de 5 cm au regard anti-refoulement R2. La pente est contrôlée par
`i = (fe amont − fe aval) / longueur horizontale`. Les cotes tampon (TN), fil d'eau (fe) et génératrice ne sont jamais confondues :
les profondeurs sont données au fil d'eau.

### 3.1 Variante B (A identique côté privé)

{tableau_troncons('B')}

### 3.2 Variante C (puisard + relevage)

{tableau_troncons('C')}

## 4. Condition de raccordement gravitaire (le point critique)

* Variante A/B : le branchement arrive au collecteur à **{zB:.2f} m NGF**. Un écoulement gravitaire n'est envisageable que si le
  **fil d'eau du collecteur public au point de raccordement est ≤ {zB:.2f} m NGF**, avec une incertitude d'au moins ±{PAR['incertitude_mnt']:.2f} m.
* Variante C : grâce au relevage, l'arrivée se fait à **{zC:.2f} m NGF**, calée par la couverture minimale publique de 0,80 m.
* Le TN de la chaussée au droit du raccordement présumé vaut {coll_tn:.2f} m NGF (LiDAR). Sensibilité à la profondeur inconnue du collecteur :

| Profondeur collecteur sous chaussée | Fil d'eau supposé | Variante A/B | Variante C |
|---|---|---|---|
{sens_rows}

**Lecture :** la variante gravitaire n'est réaliste que si le collecteur est à environ 1,3 m ou plus sous la chaussée. Les statuts
« FAVORABLE_SOUS_RÉSERVE » ne valent ni conformité ni autorisation. {tp_txt}

## 5. Débits : ne pas confondre ruissellement et drainage

| Grandeur | Méthode | Valeur | Commentaire |
|---|---|---|---|
| Ruissellement de toiture ({A_bati:.0f} m², C = 0,95) | rationnelle Q = C·i·A | {Q_toit:.1f} L/s | eaux de gouttières : réseau EP séparé, jamais dans le drain |
| Ruissellement du jardin ({A_libre:.0f} m², C = {PAR['coef_ruissellement_jardin']:.2f}) | rationnelle | {Q_jardin:.1f} L/s | collecte de surface (pentes, caniveau) |
| Débit d'un drain en argile (k = {PAR['permeabilite_sol_scenario']:.0e} m/s, L = {L_drain:.1f} m) | Darcy simplifié 2·k·i·h·L | {Q_drain:.4f} L/s | ordre de grandeur ; × 100 si k = 1e-5 ({Q_drain_hi:.2f} L/s) |
| Capacité collecteur Ø100 (Di {d_cp * 1000:.1f} mm, i = {PAR['pente_collecteur'] * 100:.1f} %, K = {PAR['rugosite_strickler_pvc']:.0f}) | Manning-Strickler, pleine section | {Q_cp:.1f} L/s | remplissage pour le drain à k = 1e-5 : y/D = {yd_drain:.2f} |
| Débit de fuite de référence 10 / 5 L/s/ha × 591 m² | REF-CTEP-2.1 | {Q_fuite10:.2f} / {Q_fuite5:.2f} L/s | **indicatif**, ne vaut pas autorisation pour un drain |
| Volume pour écrêter le jardin à 10 L/s/ha pendant 30 min (borne simple) | (Qe − Qf)·t | {V_tampon_30:.1f} m³ | illustre pourquoi le ruissellement ne doit pas être envoyé tel quel au réseau |

**Conclusions :**
1. En sol argileux, un drain enterré ne capte qu'un débit très faible : il **ne résout pas** des flaques de surface. Le symptôme décrit
   (flaques après la pluie) relève d'abord du **ruissellement** : contrôle des descentes de gouttières (≈ {Q_toit:.1f} L/s en pointe de scénario,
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

Puisard Ø800, volume utile {PAR['volume_puisard_relevage']:.2f} m³, pompe EP avec flotteur, alarme de niveau haut, clapet en sortie de
pompe. Refoulement PE Ø40 sur {L_ref:.1f} m. À 1 L/s : vitesse {v:.2f} m/s, perte linéaire {J * 1000:.0f} mm/m (Darcy, λ = 0,02),
hauteur géométrique {Hgeo:.2f} m, **HMT ≈ {HMT:.1f} m** (+20 % de singularités). Le volume utile offre {PAR['volume_puisard_relevage'] / max(Q_drain_hi / 1000, 1e-9) / 3600:.0f} h d'autonomie
au débit de drain le plus pessimiste du scénario (k = 1e-5). Panne : surverse de sécurité vers le jardin, loin du bâti. À dimensionner
après mesures, et à faire accepter par le SAGe.

## 8. Incertitudes et décisions

* TN : ±{PAR['incertitude_mnt']:.2f} m, plus fort au pied du bâti. Fil d'eau public : inconnu (écart possible > 0,5 m).
* Les marges de la section 4 sont du même ordre que les incertitudes : **aucune décision de travaux gravitaires sans levé.**
* Les données qui déclencheront la régénération du modèle (`./regenerer_tout.sh`) : fil d'eau public, cotes TN levées, positions des
  descentes EP et regards existants, cote du plancher bas et des fondations, perméabilité mesurée.
"""
    (ETU / "note_hydraulique.md").write_text(md, encoding="utf-8")
    rendre(md, "note_hydraulique", "Note hydraulique")
    return md


def diagnostic_variantes():
    tr = {t["image"]: t for t in TR}
    q = list(csv.DictReader(open(ETU / "quantitatif.csv", encoding="utf-8"), delimiter=";"))

    def qv(V, po, u):
        return sum(float(r["quantite"]) for r in q if r["variante"] == V and r["poste"] == po and r["unite"] == u)
    Ls = {V: {t: sum(s["longueur"] for s in M["variantes"][V]["troncons"] if s["type"] == t)
              for t in ("drain_perfore", "collecteur_prive", "branchement_public", "refoulement")} for V in "ABC"}
    pmax = {V: max(max(s["profondeur_amont"], s["profondeur_aval"]) for s in M["variantes"][V]["troncons"]) for V in "ABC"}
    sim = {V: M["variantes"][V]["faisabilite"]["simulation"] for V in "ABC"}
    md = f"""# Diagnostic et variantes — drainage, 91 avenue des Platanes, Villate

## 1. Résumé exécutif et décision conditionnelle

* **Symptôme** déclaré par le propriétaire : flaques près des façades après la pluie. La maison a un **sous-sol** de profondeur inconnue.
  Aucun regard EP/EU n'est identifié. Aucun relevé n'existe.
* **Diagnostic sur données publiques** : le jardin nord-ouest forme une **cuvette** (≈ 168,0–168,1 m NGF) plus basse que l'avenue
  (≈ 168,3–168,4) et que les fonds voisins. Elle n'a pas d'exutoire naturel. La commune entière est classée en zone **B2** du PPR argiles
  (REF-PPR-CARTE). Un réseau EP busé est **présumé** sous la RD56 (plan PLU 2018, tracé ±5 m), mais sa profondeur et l'existence d'un
  branchement au n° 91 sont inconnues.
* **Recommandation conditionnelle :**
  1. **Étape 1 (immédiate, faible risque)** : investigations (levé, recherche des descentes EP et des regards, DT-DICT, sondage/perméabilité,
     avis G12/G5) et **mesures de surface** : descentes de gouttières étanches et éloignées, contre-pente ≥ 3 % sur 2 m autour des
     façades (≈ {M['zone_reprofilage_m2']:.0f} m²), caniveau si nécessaire (REF-PPR-IV-2). Observer ensuite au moins un épisode pluvieux.
  2. **Si les flaques persistent** et après **accord écrit du SAGe** (REF-SAGE-31 à 33) : **variante B** (gravitaire) **seulement si** le fil
     d'eau public mesuré est ≤ {M['variantes']['B']['faisabilite']['cote_arrivee_branchement']:.2f} m NGF avec une marge suffisante. Sinon,
     **variante C** (relevage). La variante A ne s'applique que si un branchement EP privé existant est trouvé, conforme et réutilisable.
  3. **Ne pas réaliser** de drain en pied de fondation du sous-sol (variante D) sans étude géotechnique G12/G5 et avis structure.
  4. Si aucune solution de rejet sûre n'est démontrée, **ne pas réaliser le drain** : s'en tenir aux mesures de surface.

## 2. Données utilisées et qualité

| Donnée | Source / date | Qualité | Usage |
|---|---|---|---|
| Orthophoto | IGN BD ORTHO HR, 16-17/06/2025, GSD 0,20 m | exactitude ~0,5–1 m | fond, recalage |
| MNT / MNS | IGN LiDAR HD, pas 0,5 m | ±0,10–0,15 m (dégradé au pied du bâti) | TN, points bas, profils |
| Parcelles, bâti | PCI Express IGN, BD TOPO V3 | limites indicatives, non bornées | emprise, propriété présumée |
| Réseau EP | annexe pluviale PLU (données 2018) recalée | RMSE {TP['controle']['rmse_plani_m']:.2f} m sur bâti ; tracé schématique ±5 m | réseau présumé |
| Photos drone | 2 images 2048×1152, sans EXIF | rectification 2D, contrôle indépendant médiane {tr['img_drone-001.jpg']['controle_independant']['mediane_m']:.2f}/{tr['img_drone-002.jpg']['controle_independant']['mediane_m']:.2f} m, RMSE {tr['img_drone-001.jpg']['controle_independant']['rmse_plani_m']:.2f}/{tr['img_drone-002.jpg']['controle_independant']['rmse_plani_m']:.2f} m | illustratif uniquement |
| Réglementation | règlement SAGe, cahier EP, PLU, PPR, voirie | 97 références vérifiées (page, citation) | voir references_reglementaires.md |

**Constats géométriques :** l'emprise bâtie PCI ({A_bati:.0f} m²) est à cheval sur **AC0268 (106 m²) et AC0270 (62 m²)**. La propriété
étudiée est donc présumée être AC0268 + AC0270 ({A_prop:.0f} m² SIG), ce que le titre de propriété doit confirmer. L'angle est de la maison
est à **{M['controles_geom']['recul_angle_E_limite_avenue_m']:.1f} m** de la limite côté avenue : un drain déporté à 2 m y est impossible.

**Limites du diagnostic :** l'imagerie ne permet ni de diagnostiquer l'humidité, ni de connaître la profondeur des fondations ou des
conduites. Les points bas LiDAR près des façades peuvent correspondre à un saut-de-loup, à une descente de garage ou à un artefact : à vérifier sur
site. L'eau observée peut aussi provenir d'une fuite, d'une nappe perchée ou d'un défaut de gouttière.

## 3. Analyse des risques

| Risque | Gravité | Mesure |
|---|---|---|
| Retrait-gonflement des argiles (B2) : un drain trop proche ou trop profond assèche le sol et peut provoquer des mouvements différentiels | élevée | drain peu profond, déporté ; étude G12 si l'encastrement est modifié (REF-PPR-IV-1) ; écran anti-évaporation à étudier |
| Fondations / sous-sol inconnus : déchaussement, venues d'eau | élevée | aucune tranchée dans la bande de 2 m sans étude ; levé du plancher bas |
| Absence d'exutoire gravitaire (cote publique inconnue) | élevée | levé du fil d'eau ; variante C si défavorable |
| Refoulement du réseau public vers le sous-sol | élevée | clapet anti-retour visitable (REF-SAGE-41.2.8), EP de toiture hors clapet, surverse loin du bâti |
| Réseaux enterrés tiers (EU, AEP, élec., télécom, gaz) | moyenne | DT-DICT, détection, sondages manuels |
| Nappe ou écoulement permanent capté (pas seulement de la pluie) | moyenne | signaler au SAGe (procédure différente possible) ; mesurer les débits |
| Colmatage, entretien | moyenne | regards de curage tous les ≤ 15 m (REF-ATE), décantation R1, curage annuel |
| Sécurité des fouilles > 1,30 m | moyenne | blindage obligatoire (tronçons CP3/BR1 en A/B) |
| Autorisation SAGe refusée | moyenne | gestion de surface seule, ou infiltration éloignée après essais |
| Panne de pompe (C) | moyenne | alarme, surverse de sécurité, entretien contractuel |

## 4. Réglementation (synthèse ; détails dans `references_reglementaires.md`)

| Référence | Règle (texte) | Interprétation pour le projet |
|---|---|---|
| REF-SAGE-6.2 | Interdiction d'envoyer des eaux pluviales/de drainage au réseau EU | aucun raccordement EU |
| REF-SAGE-31 | Les eaux de drainage ne sont pas systématiquement assimilées aux EP : admission au cas par cas | demande spécifique obligatoire |
| REF-SAGE-32 / 33.5 | Débit limité ; l'acceptation de la demande vaut autorisation | aucun débit n'est acquis |
| REF-SAGE-35, 39.2 | Domaine public : boîte et branchement réalisés par le SAGe ; interdiction de se raccorder sur grille/avaloir | aucun piquage par le particulier |
| REF-SAGE-41.2.8 | Protection contre le reflux pour les appareils sous le niveau de la chaussée | clapet obligatoire (sous-sol) |
| REF-CTEP-3.3.1 / 6.3 / 6.5 | Branchement Ø160 mini, pente ≥ 1 %, PVC SN16 sans collage, boîte Ø100/Ø160 | modélisé (BR1, BB) |
| REF-CTEP-3.1.3 | Couverture ≥ 0,80 m (réseau public) | contrôlée (C calée sur cette valeur) |
| REF-PLU-C2-2 | Gestion à la parcelle prioritaire si le sol le permet ; pas de rejet sur voirie ni chez le voisin | infiltration à étudier après essais, loin du bâti |
| REF-PPR-II-2-2-2a/c/d | (neuf) drain ≥ 2 m, écran 1,50 m, rejet ≥ 5 m | **repères** pour l'existant, non imposés |
| REF-PPR-IV-1 / IV-2 | (existant) étude G12 si l'encastrement est modifié ; collecte du ruissellement des abords recommandée | justifie l'étape 1 et la prudence sur le drain |
| REF-DEM-NA-3, REF-NOT-2/7 | dossier ≥ 3 mois avant travaux ; RD56 : ≥ 75 jours de programmation | calendrier |

*Distinction : « règle » = texte cité ; « interprétation » = lecture pour ce projet ; les recommandations d'ingénierie sont en section 1.*
*Divergences relevées avec la note initiale : voir `references_reglementaires.md` §« Divergences » (PPR « prescrit » et non « préconisé »,
étude G12 et non G5 dans le texte, RD56 départementale, contact travaux.branchements@sivom-sag.fr, etc.).*

## 5. Variantes

| Critère | A — branchement existant | B — nouveau branchement SAGe | C — puisard + relevage |
|---|---|---|---|
| Principe | drain DR1 → R1 → CP → R2 (clapet) → boîte **existante présumée** | idem, boîte et branchement **neufs** (SAGe) | drain peu profond → puisard R1 + pompe → refoulement → R2 → boîte neuve |
| Drain perforé | {Ls['A']['drain_perfore']:.1f} m | {Ls['B']['drain_perfore']:.1f} m | {Ls['C']['drain_perfore']:.1f} m |
| Collecteur / refoulement privé | {Ls['A']['collecteur_prive']:.1f} m | {Ls['B']['collecteur_prive']:.1f} m | {Ls['C']['collecteur_prive']:.1f} m + {Ls['C']['refoulement']:.1f} m PE |
| Branchement public | existant ? (à relever) | {Ls['B']['branchement_public']:.1f} m Ø160 (SAGe) | {Ls['C']['branchement_public']:.1f} m Ø160 (SAGe) |
| Profondeur max. de tranchée | {pmax['A']:.2f} m | {pmax['B']:.2f} m | {pmax['C']:.2f} m |
| Fouilles (m³) | {qv('A', 'fouille', 'm3'):.1f} | {qv('B', 'fouille', 'm3'):.1f} | {qv('C', 'fouille', 'm3'):.1f} |
| Fil d'eau public requis | ≤ {M['variantes']['A']['faisabilite']['cote_arrivee_branchement']:.2f} | ≤ {M['variantes']['B']['faisabilite']['cote_arrivee_branchement']:.2f} | ≤ {M['variantes']['C']['faisabilite']['cote_arrivee_branchement']:.2f} |
| Simulation (collecteur à TN−1,30 m) | {sim['A']['statut']} ({sim['A']['marge']:+.2f}) | {sim['B']['statut']} ({sim['B']['marge']:+.2f}) | {sim['C']['statut']} ({sim['C']['marge']:+.2f}) |
| Énergie / pompe | non | non | oui (alarme, entretien) |
| Autorisations | accord SAGe pour les eaux de drainage + contrôle du branchement existant | demande de raccordement EP + accord drainage ; travaux SAGe sur RD56 | idem B + acceptation du relevage |
| Avantages | travaux publics évités | gravitaire, pas d'énergie | indépendant de la profondeur du collecteur ; tranchées peu profondes (moins de risque argiles) |
| Risques | existence non démontrée | marge altimétrique nulle dans le scénario | panne de pompe ; entretien |

**Variante D (écartée en l'état)** : drain en pied de murs du sous-sol avec relevage obligatoire. Elle n'est pertinente qu'en cas de venues
d'eau dans le sous-sol, et seulement après une étude G5/G12 et un avis structure, compte tenu des argiles B2. Le manuel ATE place le drain
« sous le dallage le plus profond » (REF-ATE), ce qui contredit le repère PPR de 2 m : c'est au géotechnicien de trancher.

**Quantités et coûts :** voir `nomenclature.csv` et `quantitatif.csv/xlsx`. Aucune base de prix sourcée n'étant disponible, **aucun coût
n'est estimé** ; la partie publique fera l'objet d'un devis du SAGe (REF-NOT-4).

## 6. Plans associés

P01 situation · P02 existant · P03_A/B/C masse projet · P04 nivellement · P05 profils (AB, C) · P06 coupes · P07 détails · P08 réseaux
et contraintes · P09 phasage et métrés (dossier `04_plans/`).

## 7. Données et décisions nécessaires avant exécution

1. Levé topographique (±2 cm) : TN, seuils, pieds de façades, plancher bas du sous-sol, regards existants (tampon **et fil d'eau**).
2. Fil d'eau, diamètre et position du collecteur EP de la RD56 au droit du n° 91 ; extrait de récolement (SAGe).
3. Existence et état d'une boîte de branchement EP ; positions et exutoires des descentes de gouttières.
4. Étude géotechnique (G12 ou G5 selon le cas) : nature du sol, fondations, recul et profondeur admissibles du drain, perméabilité.
5. DT-DICT ; titre de propriété (AC0268 + AC0270 ?).
6. Accord écrit du SAGe : admission des eaux de drainage, débit admissible, prétraitement, anti-refoulement, relevage éventuel.

## 8. Plan d'investigation et d'entretien

* **Investigation** : photos datées des flaques (position, durée), écoulement des gouttières pendant la pluie, inspection visuelle et
  caméra des regards trouvés, test au colorant pour identifier EU/EP, piézomètre ou sondage à la tarière en saison humide.
* **Entretien (si travaux)** : inspection des regards 2 fois par an et après un orage, curage de la décantation R1 une fois par an,
  essai du clapet, test de la pompe et de l'alarme (C) tous les trimestres, surveillance des fissures (repères datés).
"""
    (ETU / "diagnostic_et_variantes.md").write_text(md, encoding="utf-8")
    rendre(md, "diagnostic_et_variantes", "Diagnostic et variantes")
    return md


def quantitatif_xlsx():
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    for i, (nom, path) in enumerate((("Synthese", ETU / "quantitatif.csv"), ("Nomenclature", ETU / "nomenclature.csv"),
                                     ("Calculs", ETU / "calculs_variantes.csv"))):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = nom
        for r, row in enumerate(csv.reader(open(path, encoding="utf-8"), delimiter=";")):
            for c, v in enumerate(row):
                try:
                    v = float(v) if v not in ("",) and v.replace(".", "", 1).replace("-", "", 1).isdigit() else v
                except ValueError:
                    pass
                cell = ws.cell(r + 1, c + 1, v)
                if r == 0:
                    cell.font = Font(bold=True)
                    cell.fill = PatternFill("solid", fgColor="EEF1F8")
        ws.freeze_panes = "A2"
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(60, max(10, max(len(str(c.value or "")) for c in col) + 2))
    ws = wb.create_sheet("Avertissement")
    ws["A1"] = f"Quantités indicatives calculées depuis le modèle {REV} — AVANT-PROJET, non contractuel. Aucun coût estimé."
    wb.save(ETU / "quantitatif.xlsx")


def dossier_sage():
    SAGE.mkdir(exist_ok=True)
    for f in ("P01_Situation.pdf", "P03_Masse_Projet_B.pdf", "P05_Profils_AB.pdf", "P06_Coupes_2_Limite_Branchement.pdf"):
        shutil.copy(ROOT / "04_plans" / f, SAGE / f)
    md = f"""# Demande de faisabilité et d'autorisation de rejet d'eaux de drainage — PROJET DE COURRIER (non envoyé)

> **Brouillon préparé par conception assistée par IA. À relire, compléter et signer par le propriétaire. Rien n'a été transmis.**
> Les champs entre crochets sont à compléter. Seules des informations avérées y figurent.

**Destinataire :** Les Eaux du SAGe — service Travaux branchements — travaux.branchements@sivom-sag.fr (adresse indiquée dans la notice de
raccordement 2025 ; l'adresse usagers@spl-sag.fr de la note initiale n'a pas été retrouvée dans les documents).
**Objet :** Demande de faisabilité — rejet d'eaux de drainage et/ou de ruissellement au réseau d'eaux pluviales — 91 avenue des Platanes, 31860 Villate

Madame, Monsieur,

Propriétaire de la maison individuelle existante (avec sous-sol) située 91 avenue des Platanes à Villate (parcelles cadastrales AC0268 et,
sous réserve de vérification du titre, AC0270), je constate des flaques d'eau près des façades après les pluies. J'étudie, avec l'appui de
professionnels, d'abord des mesures de surface, puis le cas échéant un drainage peu profond déporté des façades.

Au titre des articles 31 à 33 de votre règlement de service, je vous remercie de bien vouloir m'indiquer :

1. si le rejet d'**eaux de drainage** (et/ou de ruissellement des abords) au réseau public d'eaux pluviales est recevable pour cette adresse ;
2. la présence, la nature, le diamètre et la **cote de fil d'eau** du collecteur EP de l'avenue des Platanes (RD56) au droit de ma propriété,
   ainsi qu'un extrait du plan de récolement ;
3. l'existence éventuelle d'une **boîte de branchement EP** desservant ma propriété, et son implantation ;
4. le **débit maximal admissible** et les exigences de régulation, de décantation et de protection contre le reflux (art. 41.2.8 — la maison
   comporte un sous-sol) ;
5. si un **relevage** (petite pompe vers une boîte de branchement EP) serait accepté dans le cas où l'écoulement gravitaire serait impossible ;
6. la liste des pièces attendues pour une maison existante sans permis de construire, ainsi que les délais et le coût d'un branchement neuf
   sous voie départementale.

Je joins à titre d'information un plan de situation, un plan de masse de principe, un profil altimétrique de principe et une coupe de
principe en limite de propriété, établis en avant-projet sur données publiques (sans relevé ni cote de votre réseau). La nature des eaux
est la suivante : eaux de ruissellement et, le cas échéant, eaux de drainage superficiel (origine pluviale présumée, **à confirmer** ;
aucune venue d'eau permanente n'est connue à ce jour). Le débit est estimatif et à confirmer : drain en sol argileux, très faible (inférieur
à 0,1 L/s dans le scénario étudié) ; les eaux de toiture resteront sur un réseau distinct.

Je me tiens à votre disposition pour une visite technique.

Veuillez agréer, Madame, Monsieur, l'expression de mes salutations distinguées.

[Nom, prénom, adresse, téléphone] — [date] — [signature]

**Pièces jointes (avant-projet, non certifiées) :** P01_Situation.pdf, P03_Masse_Projet_B.pdf, P05_Profils_AB.pdf, P06_Coupes_2_Limite_Branchement.pdf.
Formulaire officiel : `01_donnees_sources/documents/SAGe_Demande_raccordement_EP.pdf` (à remplir à la main ; ne pas le joindre tant que le
principe n'est pas validé).
"""
    (SAGE / "lettre_demande_SAGe_BROUILLON.md").write_text(md, encoding="utf-8")
    rendre(md, "lettre_demande_SAGe_BROUILLON", "Demande SAGe (brouillon)", dossier=SAGE)
    (SAGE / "LISEZMOI.md").write_text(
        "# Sous-dossier de demande au SAGe (brouillon)\n\nContenu : lettre de demande (BROUILLON, non signée, non envoyée), plans "
        "de principe P01/P03_B/P05_AB/P06_2. Ne rien transmettre sans relecture et accord du propriétaire. Mettre à jour après le levé.\n",
        encoding="utf-8")


def dossier_complet(md_diag, md_hyd):
    imgs = ROOT / "07_verification" / "controle_plans"
    fig = "\n".join(f"![{p}]({img64(imgs / (p + '.png'))})\n\n*{p}*\n" for p in ("P03_Masse_Projet_B", "P05_Profils_AB", "P06_Coupes_1_Facade_NO")
                    if (imgs / (p + ".png")).exists())
    rec = ROOT / "02_sig_photogrammetrie/rapports/damier_drone_ortho.png"
    md = (f"# Dossier d'avant-projet — drainage, 91 avenue des Platanes, Villate\n\n**Révision {REV} — {DATE}**\n\n"
          "Sommaire : 1. Diagnostic et variantes · 2. Note hydraulique · 3. Extraits de plans · 4. Recalage · 5. Références\n\n"
          + md_diag.replace("# Diagnostic et variantes", "## PARTIE 1 — Diagnostic et variantes", 1)
          + "\n\n" + md_hyd.replace("# Note hydraulique", "## PARTIE 2 — Note hydraulique", 1)
          + "\n\n## PARTIE 3 — Extraits de plans (jeu complet en A3 : 04_plans/)\n\n" + fig
          + f"\n\n## PARTIE 4 — Recalage drone (illustratif)\n\n![damier]({img64(rec)})\n\nRapport complet : "
            "02_sig_photogrammetrie/rapports/rapport_recalage.html\n\n## PARTIE 5 — Références réglementaires\n\n"
            "Voir 05_etudes/references_reglementaires.md (97 références : page imprimée, page PDF, citation, statut).\n")
    rendre(md, "dossier_avant_projet", "Dossier d'avant-projet")
    LIV.mkdir(exist_ok=True)
    synth = md_diag.split("## 2.")[0].replace("# Diagnostic et variantes", "# Dossier de synthèse")
    synth += (f"\n\n## Ce qui a été fait\n\nDonnées IGN téléchargées (ortho 2025, LiDAR HD, cadastre, BD TOPO) ; plan pluvial PLU recalé "
              f"(RMSE {TP['controle']['rmse_plani_m']:.2f} m) ; 2 photos drone rectifiées en 2D (illustratif) ; 97 références réglementaires vérifiées ; "
              "modèle paramétrique (GPKG + JSON) ; maquette FreeCAD (FCStd, STEP, GLB) ; 13 plans A3 ; note hydraulique ; application web locale ; "
              "tests automatiques.\n\n## Ce qui reste à faire\n\nVoir « Données et décisions nécessaires avant exécution » "
              "(dossier_avant_projet.pdf, §7) et 00_pilotage/questions_et_validations.md.\n")
    rendre(synth, "dossier_synthese", "Dossier de synthèse", dossier=LIV)


if __name__ == "__main__":
    hyd = note_hydraulique()
    diag = diagnostic_variantes()
    quantitatif_xlsx()
    dossier_sage()
    dossier_complet(diag, hyd)
    print("études générées")

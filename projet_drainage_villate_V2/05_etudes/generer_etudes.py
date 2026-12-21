#!/usr/bin/env python3
"""Génère les études (Markdown -> HTML -> PDF via Chrome headless) depuis le modèle commun — révision AVP-0.2.

Sorties : 05_etudes/note_hydraulique.{md,html,pdf}, diagnostic_et_variantes.{md,html,pdf},
          dossier_avant_projet.{html,pdf}, quantitatif.xlsx, dossier_demande_SAGe/*,
          08_livraison/dossier_synthese.{html,pdf}
Toutes les valeurs chiffrées sont recalculées ici à partir de modele_donnees.json et villate/hydraulique.py.

V2 : terrain = parcelle AC0268 seule (maisons jumelées, mur mitoyen avec AC0270), exutoire présumé = pluvial de
l'impasse du Haumont (VOI-18) via AC0131 (déclarée publique, à vérifier). Variantes : A infiltration (pas de COLL ni de
cote d'arrivée), B gravitaire nord, C relevage nord.
"""
import base64
import csv
import datetime as dt
import json
import pathlib
import re
import shutil
import subprocess
import sys

import markdown
from shapely.geometry import LineString, Point, Polygon

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from villate import hydraulique as hy  # noqa: E402

ETU = ROOT / "05_etudes"
SAGE = ETU / "dossier_demande_SAGe"
LIV = ROOT / "08_livraison"
PLANS = ROOT / "04_plans"
IMGS = ROOT / "07_verification" / "controle_plans"
M = json.loads((ROOT / "03_freecad/parametres/modele_donnees.json").read_text())
PAR = {k: v["valeur"] for k, v in M["parametres"].items()}
REV = M["revision"]
DATE = dt.date.today().strftime("%d/%m/%Y")
CHROME = shutil.which("google-chrome") or shutil.which("chromium")
TR = json.loads((ROOT / "02_sig_photogrammetrie/transformations/transformation_drone.json").read_text())
TP = json.loads((ROOT / "02_sig_photogrammetrie/transformations/transformation_plan_pluvial.json").read_text())

# Valeurs de la révision précédente AVP-0.1 (modèle V1 figé, dossier ../projet_drainage_villate/) — pour la comparaison uniquement.
V1 = dict(propriete="AC0268 + AC0270 (présumée)", surface_prop=927, surface_maison=168, drain=26.5, collecteur_prive_B=33.8,
          branchement_public=4.3, exutoire="pluvial présumé de l'avenue des Platanes (RD56, départementale)",
          zB=167.04, margeB=-0.02, statutB="INDETERMINE", zC=167.38, margeC=0.32, statutC="FAVORABLE_SOUS_RESERVE",
          fouille_B=22.3, A="réutilisation d'un branchement EP existant (existence non démontrée)")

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
BANNIERE = (f"<div class='statut'>AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA — révision {REV}. "
            "Ni plan d'exécution, ni étude géotechnique, ni autorisation de raccordement. "
            "Toute valeur marquée hypothèse/simulation doit être remplacée par des mesures avant décision.</div>")


def img64(p):
    return "data:image/png;base64," + base64.b64encode(pathlib.Path(p).read_bytes()).decode()


def rendre(md_text, out_stem, titre, dossier=ETU, pdf=True):
    html_body = markdown.markdown(md_text, extensions=["tables", "toc", "sane_lists"])
    html = (f"<!doctype html><html lang='fr'><head><meta charset='utf-8'><title>{titre}</title><style>{CSS}</style>"
            f"</head><body>{BANNIERE}{html_body}<p class='pied'>Projet drainage Villate — révision {REV} — généré le {DATE} "
            f"par 05_etudes/generer_etudes.py — AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA.</p></body></html>")
    h = dossier / f"{out_stem}.html"
    h.write_text(html, encoding="utf-8")
    if pdf and CHROME:
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        f"--print-to-pdf={dossier / (out_stem + '.pdf')}", h.as_uri()], check=True,
                       capture_output=True, timeout=180)
    return h


# ----------------------------------------------------------------------------- plans (noms tolérants)
def index_plans():
    try:
        return json.loads((PLANS / "index_plans.json").read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {"plans": []}


IDX = index_plans()


def plan(motif):
    """Premier plan PDF (nom sans extension) dont le nom correspond au motif regex : index_plans.json puis dossier 04_plans."""
    noms = [p["fichier"].rsplit(".", 1)[0] for p in IDX.get("plans", [])] + sorted(p.stem for p in PLANS.glob("P*.pdf"))
    for n in noms:
        if re.match(motif, n) and (PLANS / f"{n}.pdf").exists():
            return n
    return None


def png(motif):
    """Première image de contrôle (07_verification/controle_plans) correspondant au motif ; None si absente."""
    for p in sorted(IMGS.glob("P*.png")):
        if re.match(motif, p.stem):
            return p
    return None


def liste_plans_md():
    pl = IDX.get("plans", [])
    if not pl:
        return "Index des plans indisponible : voir le dossier `04_plans/`."
    lignes = ["| Plan | Titre | Échelle |", "|---|---|---|"]
    for p in pl:
        lignes.append(f"| {p['fichier'].rsplit('.', 1)[0]} | {p.get('titre', '')} | {p.get('echelle', '')} |")
    note = "" if IDX.get("revision") == REV else (f"\n\n> Index des plans en révision {IDX.get('revision', '?')} "
                                                   f"(différente de {REV}) : régénérer les plans.")
    return "\n".join(lignes) + note


# ----------------------------------------------------------------------------- utilitaires variantes
def chemin(V):
    d = M["variantes"][V]
    nxt = {s["de"]: s for s in d["troncons"]}
    cur, out = f"{V}-RC1", []
    while cur in nxt:
        out.append(nxt[cur])
        cur = nxt[cur]["vers"]
    return out


def noeud(V, cle):
    return next(n for n in M["variantes"][V]["noeuds"] if n["id"] == f"{V}-{cle}")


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


def fmt_k(k):
    return f"{k:.0e}".replace("e-0", "e-")


# ----------------------------------------------------------------------------- calculs d'appui
prop = Polygon(M["propriete"])
maison = Polygon(M["maison"]["polygone"])
voisine = Polygon(M["maison_voisine"]["polygone"])
A_prop, A_bati, A_voisine = prop.area, maison.area, voisine.area
A_libre = A_prop - A_bati
CG = M["controles_geom"]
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

# --- variantes B et C (réseau nord) : cote d'arrivée et sensibilité à la profondeur du collecteur
coll_tn = noeud("B", "COLL")["tn"]
zB = M["variantes"]["B"]["faisabilite"]["cote_arrivee_branchement"]
zC = M["variantes"]["C"]["faisabilite"]["cote_arrivee_branchement"]
simB = M["variantes"]["B"]["faisabilite"]["simulation"]
simC = M["variantes"]["C"]["faisabilite"]["simulation"]
sens = []
for prof in (1.0, 1.2, 1.3, 1.5, 1.8):
    zc = coll_tn - prof
    sens.append((prof, zc) + tuple(hy.faisabilite_gravitaire(z, zc, PAR["incertitude_mnt"]) for z in (zB, zC)))

# --- variante A (infiltration) : valeurs du modèle + sensibilité à la perméabilité (mêmes formules que
#     villate/conception.py::faisabilite_infiltration)
FA = M["variantes"]["A"]["faisabilite"]
simA = FA["simulation"]
PI = noeud("A", "PI")
k_min = simA["permeabilite_min"]
T_max = PAR["duree_vidange_max"]
V_u, S_inf, V_in = PI["volume_utile_m3"], PI["surface_infiltration_m2"], simA["volume_entrant_m3"]


def infiltration(k):
    Q = k * S_inf
    T = V_u / Q / 3600 if Q > 0 else float("inf")
    if k < k_min:
        st = "DEFAVORABLE"
    elif T > T_max or V_u < V_in:
        st = "INDETERMINE"
    else:
        st = "FAVORABLE_SOUS_RESERVE"
    return Q * 3.6e6, T, st


sens_k = [(k,) + infiltration(k) for k in (1e-7, 1e-6, 1e-5, 1e-4)]
# contrôle de cohérence avec la simulation du modèle (k scénario)
_q, _t, _st = infiltration(simA["permeabilite_scenario"])
assert abs(_t - simA["duree_vidange_h"]) < 0.5 and _st == simA["statut"], "écart avec faisabilite_infiltration du modèle"
pi_pt = Point(PI["x"], PI["y"])
d_pi_voisine = pi_pt.distance(voisine)
d_pi_mitoyen = pi_pt.distance(LineString(M["limite_mitoyenne"]))
r1 = noeud("B", "R1")
d_r1_voisine = Point(r1["x"], r1["y"]).distance(voisine)
k_vidange = V_u / (T_max * 3600) / S_inf  # perméabilité donnant une vidange de T_max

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
r1c = noeud("C", "R1")
r2c = noeud("C", "R2")
Hgeo = r2c["fe_entree"] - r1c["fond_puisard"]
HMT = Hgeo + J * L_ref * 1.2

Ls = {V: {t: sum(s["longueur"] for s in M["variantes"][V]["troncons"] if s["type"] == t)
          for t in ("drain_perfore", "collecteur_prive", "branchement_public", "refoulement")} for V in "ABC"}
Q_CSV = list(csv.DictReader(open(ETU / "quantitatif.csv", encoding="utf-8"), delimiter=";"))


def qv(V, po, u, dom=None):
    return sum(float(r["quantite"]) for r in Q_CSV
               if r["variante"] == V and r["poste"] == po and r["unite"] == u and (dom is None or r["domaine"] == dom))


# ----------------------------------------------------------------------------- textes communs
def section_evolutions(niveau="##", num="2."):
    return f"""{niveau} {num} Évolutions par rapport à la V1 (révision AVP-0.1)

Révision {REV} établie le 20/12/2026 à la demande du propriétaire. Ce qui change, pourquoi, et l'effet chiffré :

| Sujet | V1 (AVP-0.1) | V2 ({REV}) | Pourquoi |
|---|---|---|---|
| Terrain du projet | {V1['propriete']}, ≈ {V1['surface_prop']} m² SIG | **AC0268 seule**, {A_prop:.0f} m² SIG (591 m² au cadastre) | précision du propriétaire |
| Bâti | maison « à cheval » sur AC0268 et AC0270 ({V1['surface_maison']} m²) | **maisons jumelées** : maison du propriétaire = partie NO sur AC0268 ({A_bati:.0f} m²) ; partie sur AC0270 = maison voisine (BATV-JUM, {A_voisine:.0f} m², hors projet) ; **mur mitoyen** D–E de {CG['longueur_mur_mitoyen_m']:.1f} m | le bâtiment cadastral est coupé par la limite AC0268/AC0270 |
| Exutoire présumé | {V1['exutoire']} | **pluvial présumé de l'impasse du Haumont** (axe BD TOPO VOI-18), côté nord, via la parcelle AC0131 déclarée publique (à vérifier) | AC0268 donne sur l'impasse (limite de {CG['longueur_limite_impasse_m']:.1f} m) ; l'avenue n'est plus accessible sans traverser AC0270 |
| Drain DR1 | {V1['drain']} m | **{L_drain:.1f} m**, façade NO seule (A–B), d'ouest (RC1) en est (R1) | façade NO de la seule maison du propriétaire ({CG['facade_NO_m']:.1f} m) |
| Collecteur privé (B) | {V1['collecteur_prive_B']} m | **{Ls['B']['collecteur_prive']:.1f} m** | exutoire plus proche |
| Branchement public (B) | {V1['branchement_public']} m sous la RD56 | **{Ls['B']['branchement_public']:.1f} m** sous l'impasse (BB à {CG['distance_BB_axe_impasse_m']:.1f} m de l'axe VOI-18) | position présumée du collecteur (plan PLU 2018, ±5 m) |
| Fil d'eau public requis (B) | ≤ {V1['zB']:.2f} m NGF | **≤ {zB:.2f} m NGF** (+{zB - V1['zB']:.2f} m) | trajet privé plus court : moins de chute à 1 % |
| Simulation B (collecteur à TN−1,30 m) | {V1['statutB']} ({V1['margeB']:+.2f} m) | **{simB['statut']} ({simB['marge']:+.2f} m)** | gain sur la cote d'arrivée ; TN de l'impasse au droit du raccordement {coll_tn:.2f} m NGF |
| Variante A | {V1['A']} | **puisard d'infiltration sur AC0268, sans rejet au réseau** ; simulation {simA['statut']} | aucun branchement connu côté nord ; gestion à la parcelle prioritaire (REF-PLU-C2-2) |
| Variante C (relevage) | arrivée {V1['zC']:.2f} m NGF, {V1['statutC']} ({V1['margeC']:+.2f} m) : gain altimétrique | arrivée **{zC:.2f} m NGF** = B ; {simC['statut']} ({simC['marge']:+.2f} m) : **aucun gain altimétrique** | la couverture de {PAR['couverture_min_public']:.2f} m du branchement public impose la même profondeur ; C ne sert que si la partie privée ne peut pas être gravitaire |
| Fouilles (B) | ≈ {V1['fouille_B']:.1f} m³ | **{qv('B', 'fouille', 'm3'):.1f} m³** | tracé plus court |
| Voirie | RD56 départementale : ≥ 75 jours de programmation, permission CD31 | impasse **sans classement départemental** dans la BD TOPO (donnée IGN, hors corpus réglementaire) : voie communale ou communautaire présumée, **à confirmer en mairie** ; ≥ 45 jours (REF-CTEP-2.7) et règlement de voirie Muretain (REF-VOI-1.1, 1.2) si confirmé | changement d'exutoire |
| Nouvelle contrainte | — | aucun ouvrage à moins de {PAR['distance_min_limite_mitoyenne']:.1f} m de la limite AC0270 (HYPOTHÈSE) ; R1 à {CG['distance_R1_limite_mitoyenne_m']:.2f} m de cette limite | mur mitoyen, fondations de la maison voisine inconnues |

Ce qui ne change pas : étape 1 = mesures de surface ; drain peu profond déporté de {PAR['recul_drain_facade']:.2f} m (HYPOTHÈSE) ;
variante D (drain en pied de fondation) écartée ; cote du collecteur public **INCONNUE** ; aucun coût estimé.
"""


# ----------------------------------------------------------------------------- note hydraulique
def note_hydraulique():
    sens_rows = "\n".join(f"| {p:.1f} m | {zc:.2f} | {b[0]} ({b[1]:+.2f} m) | {c[0]} ({c[1]:+.2f} m) |" for p, zc, b, c in sens)
    k_rows = "\n".join(f"| {fmt_k(k)} m/s | {q:.2f} L/h | {t:,.1f} h".replace(",", " ") +
                       f" | {'≤' if t <= T_max else '>'} {T_max:.0f} h | {'oui' if V_u >= V_in else 'non'} ({V_u:.2f} / {V_in:.2f} m³) | **{st}** |"
                       for k, q, t, st in sens_k)
    tp_txt = ""
    if tp:
        try:
            tp_txt = (f"Test de modification dans une copie ({tp['modification']}) : cote d'arrivée requise variante B "
                      f"{tp['cote_arrivee_branchement_B']['reference']:.2f} → {tp['cote_arrivee_branchement_B']['modifie']:.2f} m NGF ; "
                      f"volume de fouille B {tp['volume_fouille_B_m3']['reference']} → {tp['volume_fouille_B_m3']['modifie']} m³ "
                      f"(résultat du test : {tp['verdict']}).")
        except (KeyError, TypeError):
            tp_txt = ""
    md = f"""# Note hydraulique et altimétrique — avant-projet

**Projet :** drainage des eaux à faible profondeur, maison avec sous-sol (maison jumelée, partie NO sur la parcelle AC0268),
91 avenue des Platanes, 31860 Villate.
**Révision du modèle :** {REV}. **Date :** {DATE}. **Auteur :** conception assistée par IA. **Relecture :** à faire par un BET VRD/hydraulique.

## 1. Objet et limites

Cette note examine la **faisabilité altimétrique** des variantes B et C (rejet au pluvial présumé de l'impasse du Haumont), la
**faisabilité d'infiltration** de la variante A (puisard sur AC0268, sans rejet au réseau) et l'**ordre de grandeur hydraulique**.
Aucune cote du réseau public, aucune cote de fondation, aucune perméabilité ni aucun niveau de nappe n'ont été mesurés. Les altitudes de
terrain proviennent du MNT LiDAR HD de l'IGN (pas 0,5 m, NGF-IGN69, incertitude retenue ±{PAR['incertitude_mnt']:.2f} m).
**Aucun profil n'est définitif.** Les évolutions par rapport à la V1 sont détaillées au §2 du diagnostic.

## 2. Données et hypothèses (extrait de `parametres_projet.csv`)

| Paramètre | Valeur | Statut | Source |
|---|---|---|---|
| Recul drain / façade | {PAR['recul_drain_facade']:.2f} m | HYPOTHÈSE | repère PPR titre II (neuf), à faire vérifier G12/G5 |
| Distance min. à la limite mitoyenne (AC0270) | {PAR['distance_min_limite_mitoyenne']:.2f} m | HYPOTHÈSE | mur mitoyen, fondations voisines inconnues |
| Profondeur min. fil d'eau drain (A/B ; C) | {PAR['profondeur_min_drain']:.2f} m ; 0,35 m | HYPOTHÈSE | drain peu profond (ruissellement) |
| Pente min. drain | {PAR['pente_min_drain'] * 100:.1f} % | DOCUMENTÉ | REF-ATE (support ≥ 0,5 %) |
| Pente collecteur privé | {PAR['pente_collecteur'] * 100:.1f} % | HYPOTHÈSE | ≥ 1 % recommandé |
| Pente min. branchement public | {PAR['pente_min_branchement_public'] * 100:.1f} % | DOCUMENTÉ | REF-CTEP-3.3.1 |
| Couverture min. réseau public | {PAR['couverture_min_public']:.2f} m | DOCUMENTÉ | REF-CTEP-3.1.3 |
| Cote fil d'eau collecteur public (impasse du Haumont) | **INCONNUE** | À RELEVER | SAGe / géomètre |
| Profondeur collecteur (simulation) | {PAR['profondeur_collecteur_public_scenario']:.2f} m | SCÉNARIO | non mesurée |
| Intensité de pluie (simulation) | {i_sc:.0f} mm/h | SCÉNARIO | **non sourcée** : remplacer par Montana Météo-France (Toulouse-Blagnac), T = 20 ans (REF-CTEP-2.1) |
| Hauteur de pluie (simulation, infiltration) | {PAR['hauteur_pluie_scenario']:.0f} mm | SCÉNARIO | non sourcée |
| Perméabilité du sol (simulation) | {fmt_k(PAR['permeabilite_sol_scenario'])} m/s | SCÉNARIO | ordre de grandeur argile — essai à réaliser |
| Perméabilité minimale pour infiltrer | {fmt_k(PAR['permeabilite_min_infiltration'])} m/s | DOCUMENTÉ | REF-ANN-6 (seuil sol perméable / peu perméable) |
| Durée de vidange maximale | {T_max:.0f} h | HYPOTHÈSE | règle de l'art |
| Puisard d'infiltration A-PI | Ø{PAR['diam_puisard_infiltration']:.2f} m, fond à TN−{PAR['profondeur_puisard_infiltration']:.2f} m | HYPOTHÈSE | pré-dimensionnement |
| Distance min. puisard / construction ; / limite | {PAR['distance_min_rejet_bati']:.0f} m ; {PAR['distance_min_puisard_limite']:.0f} m | DOCUMENTÉ ; HYPOTHÈSE | REF-PPR-II-2-2-2a ; choix de conception |

## 3. Méthode de calcul des fils d'eau

Les fils d'eau sont propagés de l'amont (RC1, ouest) vers l'aval (est puis nord) : `z_i = min(z_sortie(i-1) − i_min·L_i ; TN_i − prof_min)`,
avec une chute de 2 cm par regard et de 5 cm au regard anti-refoulement R2. La pente est contrôlée par
`i = (fe amont − fe aval) / longueur horizontale`. Les cotes tampon (TN), fil d'eau (fe) et génératrice ne sont jamais confondues :
les profondeurs sont données au fil d'eau.

### 3.1 Variante A (drain + puisard d'infiltration A-PI)

{tableau_troncons('A')}

### 3.2 Variante B (branchement gravitaire neuf, impasse du Haumont)

{tableau_troncons('B')}

### 3.3 Variante C (puisard + relevage vers l'impasse du Haumont)

{tableau_troncons('C')}

## 4. Variantes B et C — condition de raccordement gravitaire (point critique)

* Variante B : le branchement arrive au collecteur présumé de l'impasse du Haumont à **{zB:.2f} m NGF**. Un écoulement gravitaire
  n'est envisageable que si le **fil d'eau du collecteur public au point de raccordement est ≤ {zB:.2f} m NGF**, avec une incertitude
  d'au moins ±{PAR['incertitude_mnt']:.2f} m.
* Variante C : l'arrivée se fait aussi à **{zC:.2f} m NGF**. La couverture minimale publique de {PAR['couverture_min_public']:.2f} m
  du branchement (REF-CTEP-3.1.3) impose la même profondeur dans les deux cas : **en V2, le relevage n'apporte aucun gain
  altimétrique** sur la partie publique. Il ne sert que si le levé montre que la partie privée ne peut pas être gravitaire.
* Le TN de la chaussée de l'impasse au droit du raccordement présumé vaut {coll_tn:.2f} m NGF (LiDAR). Sensibilité à la profondeur inconnue du collecteur :

| Profondeur collecteur sous chaussée | Fil d'eau supposé | Variante B | Variante C |
|---|---|---|---|
{sens_rows}

**Lecture :** dans le scénario de référence (collecteur à TN−{PAR['profondeur_collecteur_public_scenario']:.2f} m = {simB['cote_collecteur_scenario']:.2f} m NGF),
la marge simulée est de **{simB['marge']:+.2f} m** ({simB['statut']}, SIMULATION). Un collecteur à moins d'environ 1,2 m sous la chaussée
rendrait la variante gravitaire indéterminée ou défavorable. Les statuts « FAVORABLE_SOUS_RESERVE » ne valent ni autorisation ni
garantie. {tp_txt}

## 5. Variante A — infiltration à la parcelle (puisard A-PI)

**Implantation (modèle) :** puisard A-PI en buses béton perforées Ø{PI['diametre']:.2f} m, fond à {PI['fond_puisard']:.2f} m NGF
(TN {PI['tn']:.2f}, soit TN−{PI['tn'] - PI['fond_puisard']:.2f} m), arrivée du collecteur A-CP1 à {PI['fe_entree']:.2f} m NGF.
Placé automatiquement au point de la zone admissible le plus éloigné des bâtiments : axe à **{PI['distance_bati_m']:.2f} m** de la maison
(≥ {PAR['distance_min_rejet_bati']:.0f} m, REF-PPR-II-2-2-2a), {d_pi_voisine:.1f} m de la maison voisine jumelée, {d_pi_mitoyen:.1f} m de la limite
mitoyenne et **{PI['distance_limite_m']:.2f} m** de la limite de propriété la plus proche (≥ {PAR['distance_min_puisard_limite']:.0f} m, HYPOTHÈSE).
Volume utile {V_u:.2f} m³, surface d'infiltration {S_inf:.2f} m² (fond + parois sous l'arrivée, modèle).

**Méthode** (identique à `villate/conception.py`, fonction `faisabilite_infiltration`) :

* volume entrant du scénario `V_in = C_jardin × S_bassin × h_pluie` = {PAR['coef_ruissellement_jardin']:.2f} × {simA['surface_bassin_m2']:.1f} m² × {PAR['hauteur_pluie_scenario']:.0f} mm = **{V_in:.2f} m³** ;
* débit d'infiltration `Q = k × S_inf` ; durée de vidange `T = V_utile / Q` ;
* statut : DEFAVORABLE si k < {fmt_k(k_min)} m/s ; INDETERMINE si T > {T_max:.0f} h ou si V_utile < V_in ; sinon FAVORABLE_SOUS_RESERVE.

**Résultat du modèle (SIMULATION, k = {fmt_k(simA['permeabilite_scenario'])} m/s, ordre de grandeur argile) :** débit
{simA['debit_infiltration_l_h']:.2f} L/h, vidange **≈ {simA['duree_vidange_h']:.0f} h** pour {T_max:.0f} h maximum, volume utile
{V_u:.2f} m³ < volume entrant {V_in:.2f} m³ : **{simA['statut']}**. {simA['avertissement']}.

**Sensibilité à la perméabilité** (mêmes formules, même puisard, même pluie) :

| Perméabilité k | Débit d'infiltration | Durée de vidange | Critère {T_max:.0f} h | V_utile ≥ V_in ? | Statut (SIMULATION) |
|---|---|---|---|---|---|
{k_rows}

**Lecture :**

1. Sous {fmt_k(k_min)} m/s (argile probable), l'infiltration est **défavorable** (REF-ANN-6 : sol peu perméable → stockage-restitution).
2. Il faudrait k ≥ {k_vidange:.1e} m/s pour vider le puisard en {T_max:.0f} h.
3. Volume : le puisard Ø{PI['diametre']:.2f} m offre {V_u:.2f} m³ utiles pour {V_in:.2f} m³ entrants dans le scénario
   ({'suffisant' if V_u >= V_in else 'insuffisant'} pour cette pluie **non sourcée**). Le dimensionnement sera à reprendre avec la pluie
   de projet Montana et la perméabilité mesurée, et seulement si la nappe reste à au moins 1 m sous le fond
   (REF-CTEP-5, qui renvoie au §4.1 du cahier EP).
4. **Préalables obligatoires** : essai de perméabilité (Porchet ou Matsuo) au niveau du fond envisagé (TN−{PAR['profondeur_puisard_infiltration']:.2f} m)
   et sondage / piézomètre de nappe en saison humide. Faisabilité réelle : **{FA['reelle']['statut']}**.
5. Argiles B2 : infiltrer de l'eau concentrée dans un sol gonflant près d'une construction peut provoquer des mouvements différentiels.
   Le puisard reste à ≥ 5 m de la maison **et de la maison voisine jumelée** ; aucun rejet ni débordement vers les fonds voisins
   (REF-PLU-C2-2). Avis géotechnique requis.

## 6. Débits : ne pas confondre ruissellement et drainage

| Grandeur | Méthode | Valeur | Commentaire |
|---|---|---|---|
| Ruissellement de toiture ({A_bati:.0f} m², C = 0,95) | rationnelle Q = C·i·A | {Q_toit:.1f} L/s | eaux de gouttières : réseau EP séparé, jamais dans le drain |
| Ruissellement du jardin ({A_libre:.0f} m², C = {PAR['coef_ruissellement_jardin']:.2f}) | rationnelle | {Q_jardin:.1f} L/s | collecte de surface (pentes, caniveau) |
| Débit d'un drain en argile (k = {fmt_k(PAR['permeabilite_sol_scenario'])} m/s, L = {L_drain:.1f} m) | Darcy simplifié 2·k·i·h·L | {Q_drain:.4f} L/s | ordre de grandeur ; × 100 si k = 1e-5 ({Q_drain_hi:.2f} L/s) |
| Capacité collecteur Ø100 (Di {d_cp * 1000:.1f} mm, i = {PAR['pente_collecteur'] * 100:.1f} %, K = {PAR['rugosite_strickler_pvc']:.0f}) | Manning-Strickler, pleine section | {Q_cp:.1f} L/s | remplissage pour le drain à k = 1e-5 : y/D = {yd_drain:.2f} |
| Débit de fuite de référence 10 / 5 L/s/ha × {PAR['surface_parcellaire_reference']:.0f} m² | REF-CTEP-2.1 | {Q_fuite10:.2f} / {Q_fuite5:.2f} L/s | **indicatif**, ne vaut pas autorisation pour un drain |
| Volume pour écrêter le jardin à 10 L/s/ha pendant 30 min (borne simple) | (Qe − Qf)·t | {V_tampon_30:.1f} m³ | illustre pourquoi le ruissellement ne doit pas être envoyé tel quel au réseau |

**Conclusions :**

1. En sol argileux, un drain enterré ne capte qu'un débit très faible : il **ne résout pas** des flaques de surface. Le symptôme décrit
   (flaques après la pluie) relève d'abord du **ruissellement** : contrôle des descentes de gouttières (≈ {Q_toit:.1f} L/s en pointe de scénario,
   à éloigner des façades par un réseau étanche), contre-pente du terrain sur 2 m (MS1) et caniveau de collecte si besoin (REF-PPR-IV-2).
2. Les débits du drain sont très inférieurs à la capacité d'un Ø100 et au débit de fuite de référence : le dimensionnement est gouverné
   par l'altimétrie (B, C), la perméabilité (A), l'entretien et la protection anti-refoulement, pas par le diamètre.
3. Envoyer le ruissellement du jardin au réseau imposerait un stockage-régulation (ordre de {V_tampon_30:.0f} m³ dans le scénario) : à éviter,
   et à soumettre au SAGe le cas échéant (REF-SAGE-32).

## 7. Mise en charge du réseau public et refoulement (B, C)

Le sous-sol impose une protection anti-refoulement (REF-SAGE-41.2.8), prévue dans le regard R2, accessible et visitable. Un clapet
**bloque aussi la vidange du drain** tant que le collecteur est en charge : l'eau s'accumule alors dans le drain et dans R1. Mesures prévues :
fosse de décantation et volume de R1, surverse de sécurité **vers le jardin à plus de 5 m de la maison et de la maison voisine**
(jamais vers les fondations, le mur mitoyen ou les fonds voisins, REF-PLU-C2-2), et EP de toiture **sur une branche distincte** qui ne
traverse pas le clapet du drain. En cas de fermeture prolongée, la situation n'est pas plus défavorable qu'aujourd'hui, puisque la cuvette
du jardin se remplit déjà. Le niveau de mise en charge du collecteur de l'impasse est inconnu et doit être demandé au SAGe.

## 8. Relevage (variante C) — illustration conditionnelle

Puisard Ø800, volume utile {PAR['volume_puisard_relevage']:.2f} m³, pompe EP avec flotteur, alarme de niveau haut, clapet en sortie de
pompe. Refoulement PE Ø40 sur {L_ref:.1f} m. À 1 L/s : vitesse {v:.2f} m/s, perte linéaire {J * 1000:.0f} mm/m (Darcy, λ = 0,02),
hauteur géométrique {Hgeo:.2f} m, **HMT ≈ {HMT:.1f} m** (+20 % de singularités). Le volume utile offre {PAR['volume_puisard_relevage'] / max(Q_drain_hi / 1000, 1e-9) / 3600:.0f} h d'autonomie
au débit de drain le plus pessimiste du scénario (k = 1e-5). Panne : surverse de sécurité vers le jardin, loin du bâti et de la limite
mitoyenne. Rappel : en V2, C arrive à la même cote que B ({zC:.2f} m NGF) ; son seul intérêt est un drain moins profond (0,35 m) et
l'indépendance vis-à-vis du profil privé. À dimensionner après mesures, et à faire accepter par le SAGe.

## 9. Incertitudes et décisions

* TN : ±{PAR['incertitude_mnt']:.2f} m, plus fort au pied du bâti. Fil d'eau public de l'impasse : inconnu (écart possible > 0,5 m).
  Position du collecteur : plan PLU 2018 recalé, ±5 m.
* La marge de la section 4 (+{simB['marge']:.2f} m) est du même ordre que les incertitudes : **aucune décision de travaux gravitaires sans levé.**
* Variante A : aucune décision sans essai de perméabilité ni sondage de nappe ; la simulation est défavorable.
* Les données qui déclencheront la régénération du modèle (`./regenerer_tout.sh`) : fil d'eau du pluvial de l'impasse, cotes TN levées,
  perméabilité mesurée et niveau de nappe, positions des descentes EP et regards existants, cote du plancher bas et des fondations,
  statut foncier d'AC0131.
"""
    (ETU / "note_hydraulique.md").write_text(md, encoding="utf-8")
    rendre(md, "note_hydraulique", "Note hydraulique")
    return md


# ----------------------------------------------------------------------------- diagnostic et variantes
def diagnostic_variantes():
    tr = {t["image"]: t for t in TR}
    pmax = {V: max(max(s["profondeur_amont"], s["profondeur_aval"]) for s in M["variantes"][V]["troncons"]) for V in "ABC"}
    sim = {V: M["variantes"][V]["faisabilite"]["simulation"] for V in "ABC"}
    md = f"""# Diagnostic et variantes — drainage, 91 avenue des Platanes, Villate

**Révision {REV} — {DATE}.** Terrain du projet : **parcelle AC0268** ({A_prop:.0f} m² SIG, 591 m² au cadastre).

## 1. Résumé exécutif et décision conditionnelle

* **Symptôme** déclaré par le propriétaire : flaques près des façades après la pluie. La maison a un **sous-sol** de profondeur inconnue.
  C'est une **maison jumelée** : la maison du propriétaire est la partie nord-ouest du bâtiment cadastral, sur AC0268 ({A_bati:.0f} m²) ;
  la partie sur AC0270 est la maison voisine (hors projet). Le côté D–E est un **mur mitoyen** ({CG['longueur_mur_mitoyen_m']:.1f} m).
  Aucun regard EP/EU n'est identifié. Aucun relevé n'existe.
* **Diagnostic sur données publiques** : le jardin nord-ouest forme une **cuvette** (≈ 168,0–168,1 m NGF) plus basse que l'impasse du
  Haumont (≈ 168,2–168,3) et que les fonds voisins. Elle n'a pas d'exutoire naturel. La commune entière est classée en zone **B2** du PPR
  argiles (REF-PPR-CARTE). Un réseau EP busé est **présumé** sous l'impasse du Haumont (plan PLU 2018, tracé ±5 m), au nord d'AC0268 ;
  sa profondeur est **inconnue**. Entre AC0268 et la chaussée se trouve la parcelle AC0131 (aire goudronnée de l'impasse), **déclarée
  publique** par le propriétaire : à vérifier (une voie publique n'est normalement pas cadastrée ; rétrocession à la commune ?).

**Recommandation conditionnelle :**

1. **Étape 1 (immédiate, faible risque)** : **mesures de surface** : descentes de gouttières étanches et éloignées, contre-pente ≥ 3 %
   sur 2 m autour des façades (≈ {M['zone_reprofilage_m2']:.0f} m²), caniveau si nécessaire (REF-PPR-IV-2). Observer ensuite au moins un
   épisode pluvieux.
2. **Étape 2 (investigations)** : levé du **fil d'eau du pluvial de l'impasse du Haumont** au droit d'AC0268 (et récolement SAGe),
   **essai de perméabilité** (Porchet/Matsuo) et sondage de **nappe**, vérification du **statut d'AC0131** (mairie / service du cadastre),
   DT-DICT, avis G12/G5.
3. **Si les flaques persistent**, choisir selon les mesures :
    * **B** (gravitaire, impasse du Haumont) si le fil d'eau mesuré est ≤ {zB:.2f} m NGF moins une marge d'au moins
      {PAR['incertitude_mnt']:.2f} m, **après accord écrit du SAGe** (REF-SAGE-31 à 33) ;
    * **A** (infiltration) seulement si l'essai donne k ≥ {fmt_k(k_min)} m/s (REF-ANN-6) et si la nappe est basse ; dimensionnement à confirmer
      avec la pluie de projet (simulation actuelle : {sim['A']['statut']}) ;
    * **C** (relevage) seulement si la partie privée ne peut pas être gravitaire : en V2, C n'apporte aucun gain sur la cote d'arrivée.
4. **Ne pas réaliser** de drain en pied de fondation du sous-sol (variante D) sans étude géotechnique G12/G5 et avis structure.
5. Si aucune solution sûre n'est démontrée, **ne pas réaliser le drain** : s'en tenir aux mesures de surface.

{section_evolutions('##', '2.')}

## 3. Données utilisées et qualité

| Donnée | Source / date | Qualité | Usage |
|---|---|---|---|
| Orthophoto | IGN BD ORTHO HR, 16-17/06/2025, GSD 0,20 m | exactitude ~0,5–1 m | fond, recalage |
| MNT / MNS | IGN LiDAR HD, pas 0,5 m | ±0,10–0,15 m (dégradé au pied du bâti) | TN, points bas, profils |
| Parcelles, bâti | PCI Express IGN, BD TOPO V3 | limites indicatives, non bornées | emprise AC0268, maison jumelée |
| Voirie | BD TOPO (tronçon VOI-18, impasse du Haumont) | sans classement administratif ni gestionnaire renseigné | exutoire nord |
| Réseau EP | annexe pluviale PLU (données 2018) recalée | RMSE {TP['controle']['rmse_plani_m']:.2f} m sur bâti ; tracé schématique ±5 m | réseau présumé (impasse) |
| Photos drone | 2 images 2048×1152, sans EXIF | rectification 2D, contrôle indépendant médiane {tr['img_drone-001.jpg']['controle_independant']['mediane_m']:.2f}/{tr['img_drone-002.jpg']['controle_independant']['mediane_m']:.2f} m, RMSE {tr['img_drone-001.jpg']['controle_independant']['rmse_plani_m']:.2f}/{tr['img_drone-002.jpg']['controle_independant']['rmse_plani_m']:.2f} m | illustratif uniquement |
| Réglementation | règlement SAGe, cahier EP, PLU, PPR, voirie | 97 références vérifiées (page, citation) | voir references_reglementaires.md |

**Constats géométriques :** la limite AC0268/AC0270 coupe le bâtiment cadastral ; la maison du propriétaire en occupe la partie NO
({A_bati:.0f} m²), la maison voisine BATV-JUM la partie SE ({A_voisine:.0f} m²). Façade NO (A–B) : {CG['facade_NO_m']:.1f} m.
Limite AC0268/AC0131 (côté impasse) : {CG['longueur_limite_impasse_m']:.1f} m. Le regard R1 (extrémité est du drain) est à
{CG['distance_R1_limite_mitoyenne_m']:.2f} m de la limite mitoyenne (minimum retenu {PAR['distance_min_limite_mitoyenne']:.1f} m, HYPOTHÈSE)
et à {d_r1_voisine:.1f} m de la maison voisine : marge très faible, à confirmer par le levé et le bornage.

**Limites du diagnostic :** l'imagerie ne permet ni de diagnostiquer l'humidité, ni de connaître la profondeur des fondations (de la
maison et du mur mitoyen) ou des conduites. Les points bas LiDAR près des façades peuvent correspondre à un saut-de-loup, à une descente
de garage ou à un artefact : à vérifier sur site. L'eau observée peut aussi provenir d'une fuite, d'une nappe perchée ou d'un défaut de gouttière.

## 4. Analyse des risques

| Risque | Gravité | Mesure |
|---|---|---|
| Retrait-gonflement des argiles (B2) : un drain trop proche ou trop profond assèche le sol et peut provoquer des mouvements différentiels | élevée | drain peu profond, déporté ; étude G12 si l'encastrement est modifié (REF-PPR-IV-1) ; écran anti-évaporation à étudier |
| Infiltration concentrée (A) en sol argileux près de la maison, du mur mitoyen ou de la maison voisine | élevée | puisard à {PI['distance_bati_m']:.1f} m de la maison et {d_pi_voisine:.1f} m de la maison voisine ; essai de perméabilité et sondage de nappe préalables ; avis géotechnique ; aucun débordement vers les fonds voisins |
| Travaux en limite mitoyenne (R1 à {CG['distance_R1_limite_mitoyenne_m']:.2f} m de la limite, fondations voisines inconnues) | élevée | aucun ouvrage à moins de {PAR['distance_min_limite_mitoyenne']:.1f} m de la limite ; information du voisin ; constat d'huissier ou état des lieux avant travaux ; pas de fouille le long du mur mitoyen |
| Fondations / sous-sol inconnus : déchaussement, venues d'eau | élevée | aucune tranchée dans la bande de 2 m sans étude ; levé du plancher bas |
| Absence d'exutoire gravitaire (cote du pluvial de l'impasse inconnue) | élevée | levé du fil d'eau ; marge simulée +{simB['marge']:.2f} m seulement |
| Statut foncier d'AC0131 (déclarée publique, non vérifié) : si la parcelle est privée, le branchement la traverse sans droit | moyenne | vérification en mairie / cadastre ; à défaut, servitude de passage de canalisation |
| Refoulement du réseau public vers le sous-sol | élevée | clapet anti-retour visitable (REF-SAGE-41.2.8), EP de toiture hors clapet, surverse loin du bâti |
| Réseaux enterrés tiers dans l'impasse (EU, AEP, élec., télécom, gaz) | moyenne | DT-DICT, détection, sondages manuels |
| Nappe ou écoulement permanent capté (pas seulement de la pluie) | moyenne | signaler au SAGe ; mesurer les débits ; interdit l'infiltration si la nappe est haute (REF-CTEP-5) |
| Colmatage, entretien | moyenne | regards de curage, décantation R1, curage annuel |
| Sécurité des fouilles (puisard A à TN−{PAR['profondeur_puisard_infiltration']:.2f} m) | moyenne | blindage ou talutage au-delà de 1,30 m |
| Autorisation SAGe refusée | moyenne | gestion de surface seule, ou infiltration après essais favorables |
| Panne de pompe (C) | moyenne | alarme, surverse de sécurité, entretien contractuel |

## 5. Réglementation (synthèse ; détails dans `references_reglementaires.md`)

| Référence | Règle (texte) | Interprétation pour le projet |
|---|---|---|
| REF-SAGE-6.2 | Interdiction d'envoyer des eaux pluviales/de drainage au réseau EU | aucun raccordement EU |
| REF-SAGE-31 | Les eaux de drainage ne sont pas systématiquement assimilées aux EP : admission au cas par cas | demande spécifique obligatoire (B, C) |
| REF-SAGE-32 / 33.5 | Débit limité ; l'acceptation de la demande vaut autorisation | aucun débit n'est acquis |
| REF-SAGE-35, 39.2 | Domaine public : boîte et branchement réalisés par le SAGe ; interdiction de se raccorder sur grille/avaloir | aucun piquage par le particulier dans l'impasse ni sur AC0131 si elle est publique |
| REF-SAGE-41.2.8 | Protection contre le reflux pour les appareils sous le niveau de la chaussée | clapet obligatoire (sous-sol) |
| REF-CTEP-3.3.1 / 6.3 / 6.5 | Branchement Ø160 mini, pente ≥ 1 %, PVC sans collage, boîte Ø100/Ø160 | modélisé (BR1, BB) |
| REF-CTEP-3.1.3 | Couverture ≥ 0,80 m (réseau public) | contrôlée ; cale la cote d'arrivée de B et de C |
| REF-CTEP-2.7 | Raccordement par le SAGe ; programmation ≥ 45 jours sous voirie communale ou privée, ≥ 75 jours sous voirie départementale | impasse non départementale (BD TOPO) : 45 jours a priori, **à confirmer** |
| REF-NOT-2 / NOT-7, REF-DEM-NA-3 | DICT et permission de voirie par le SAGe ou son entreprise (communale : 6 semaines) ; dossier ≥ 3 mois avant travaux | calendrier |
| REF-VOI-1.1, 1.2 | Le règlement de voirie Muretain s'applique au domaine public routier communal et communautaire ; tout ouvrage exige une permission de voirie | **pertinent** si l'impasse (et AC0131) est communale ou communautaire — à confirmer en mairie ; partie publique portée par le SAGe |
| REF-PLU-C2-2 | Gestion à la parcelle prioritaire, infiltration privilégiée si le sol le permet ; « en aucun cas sur la voie publique ou sur les fonds voisins » | justifie l'étude de A ; aucun rejet ni débordement vers AC0270 ou l'impasse |
| REF-ANN-6 | Sol perméable (> 10⁻⁶ m/s) : stockage/infiltration ; sol peu perméable : stockage-restitution | seuil k ≥ 1e-6 m/s pour A |
| REF-CTEP-4.4 | Tranchées d'infiltration données « à titre informatif », autorisées pour les eaux de toiture | ne pas transposer telles quelles au drain ; utile pour les gouttières |
| REF-CTEP-5 | Rejet direct dans la nappe interdit (le cahier, §4.1, demande 1 m au-dessus de la nappe pour les ouvrages d'infiltration) | sondage de nappe obligatoire avant A |
| REF-PPR-II-2-2-2a | (neuf) rejets à ≥ 5 m de toute construction individuelle à défaut de réseau collectif | **repère** : puisard A à ≥ 5 m de la maison et de la maison voisine |
| REF-PPR-II-2-2-2c/d | (neuf) drain ≥ 2 m, écran 1,50 m | **repères** pour l'existant, non imposés |
| REF-PPR-IV-1 / IV-2 | (existant) étude G12 si l'encastrement est modifié ; collecte du ruissellement des abords recommandée | justifie l'étape 1 et la prudence sur le drain |

*Distinction : « règle » = texte cité ; « interprétation » = lecture pour ce projet ; les recommandations d'ingénierie sont en section 1.
Le classement de l'impasse est une donnée IGN (BD TOPO), hors corpus réglementaire.*
*Divergences relevées avec la note initiale : voir `references_reglementaires.md` §« Divergences ». La divergence D11 (RD56 départementale)
ne concerne plus l'exutoire en V2.*

## 6. Variantes

| Critère | A — infiltration sur AC0268 | B — branchement gravitaire neuf (impasse du Haumont) | C — puisard + relevage (impasse du Haumont) |
|---|---|---|---|
| Principe | drain DR1 → R1 (décantation) → A-CP1 → puisard A-PI Ø{PI['diametre']:.2f} m, **sans rejet au réseau** | DR1 → R1 → R3 → R2 (clapet) → boîte BB **neuve** (domaine public, AC0131) → collecteur | drain peu profond → puisard R1 + pompe → refoulement → R2 → boîte BB neuve |
| Drain perforé | {Ls['A']['drain_perfore']:.1f} m | {Ls['B']['drain_perfore']:.1f} m | {Ls['C']['drain_perfore']:.1f} m |
| Collecteur / refoulement privé | {Ls['A']['collecteur_prive']:.1f} m | {Ls['B']['collecteur_prive']:.1f} m | {Ls['C']['collecteur_prive']:.1f} m + {Ls['C']['refoulement']:.1f} m PE |
| Branchement public | aucun | {Ls['B']['branchement_public']:.1f} m Ø160 (SAGe) | {Ls['C']['branchement_public']:.1f} m Ø160 (SAGe) |
| Profondeur max. de tranchée | {pmax['A']:.2f} m (puisard : TN−{PI['tn'] - PI['fond_puisard']:.2f} m) | {pmax['B']:.2f} m | {pmax['C']:.2f} m |
| Fouilles (m³) | {qv('A', 'fouille', 'm3'):.1f} | {qv('B', 'fouille', 'm3'):.1f} | {qv('C', 'fouille', 'm3'):.1f} |
| Condition déterminante | k ≥ {fmt_k(k_min)} m/s, nappe ≥ 1 m sous le fond, vidange ≤ {T_max:.0f} h | fil d'eau public ≤ {zB:.2f} m NGF | fil d'eau public ≤ {zC:.2f} m NGF |
| Simulation | {sim['A']['statut']} (k = {fmt_k(sim['A']['permeabilite_scenario'])} m/s : vidange ≈ {sim['A']['duree_vidange_h']:.0f} h ; {V_u:.2f} m³ utiles < {V_in:.2f} m³ entrants) | {sim['B']['statut']} ({sim['B']['marge']:+.2f} m, collecteur à TN−1,30 m) | {sim['C']['statut']} ({sim['C']['marge']:+.2f} m, collecteur à TN−1,30 m) |
| Faisabilité réelle | INCONNU (perméabilité, nappe) | INCONNU (fil d'eau) | INCONNU (fil d'eau) |
| Énergie / pompe | non | non | oui (alarme, entretien) |
| Autorisations | aucune au SAGe a priori (pas de rejet) ; DT-DICT | demande de raccordement EP + accord drainage ; travaux SAGe sous l'impasse ; statut d'AC0131 | idem B + acceptation du relevage |
| Avantages | pas de travaux publics ; gestion à la parcelle (REF-PLU-C2-2) | gravitaire, pas d'énergie, tracé court | drain moins profond (0,35 m) ; indépendant du profil privé |
| Risques | argile probable : défavorable ; infiltration près des fondations ; nappe | marge simulée faible (+{sim['B']['marge']:.2f} m) ; position du collecteur ±5 m | **aucun gain altimétrique** sur B ; panne de pompe ; entretien |

**Variante D (écartée en l'état)** : drain en pied de murs du sous-sol avec relevage obligatoire. Elle n'est pertinente qu'en cas de venues
d'eau dans le sous-sol, et seulement après une étude G5/G12 et un avis structure, compte tenu des argiles B2 et du mur mitoyen. Le manuel
ATE place le drain « sous le dallage le plus profond » (REF-ATE), ce qui contredit le repère PPR de 2 m : c'est au géotechnicien de trancher.

**Variante V1 « branchement existant » supprimée** : aucun branchement EP connu côté nord. Si le levé en découvrait un, il serait à
examiner comme une option de B.

**Quantités et coûts :** voir `nomenclature.csv` et `quantitatif.csv/xlsx` (A inclut la fouille, le granulat et l'essai du puisard).
Aucune base de prix sourcée n'étant disponible, **aucun coût n'est estimé** ; la partie publique fera l'objet d'un devis du SAGe (REF-NOT-4).

## 7. Plans associés (dossier `04_plans/`)

{liste_plans_md()}

## 8. Données et décisions nécessaires avant exécution

1. Levé topographique (±2 cm) : TN, seuils, pieds de façades, plancher bas du sous-sol, regards existants (tampon **et fil d'eau**),
   limite AC0268/AC0270 au droit du mur mitoyen.
2. Fil d'eau, diamètre et position du collecteur EP de l'**impasse du Haumont** au droit d'AC0268 ; extrait de récolement (SAGe).
3. **Statut d'AC0131** (domaine public communal ou communautaire ? rétrocession ?) et classement de l'impasse (mairie).
4. **Essai de perméabilité** (Porchet/Matsuo) au niveau TN−{PAR['profondeur_puisard_infiltration']:.2f} m et **sondage de nappe** en saison humide.
5. Positions et exutoires des descentes de gouttières ; boîte EP existante éventuelle.
6. Étude géotechnique (G12 ou G5 selon le cas) : nature du sol, fondations (maison et mur mitoyen), recul et profondeur admissibles du drain,
   avis sur l'infiltration.
7. DT-DICT ; titre de propriété (AC0268) ; information du voisin (AC0270) avant tout travail près du mur mitoyen.
8. Accord écrit du SAGe (B, C) : admission des eaux de drainage, débit admissible, prétraitement, anti-refoulement, relevage éventuel.

## 9. Plan d'investigation et d'entretien

* **Investigation** : photos datées des flaques (position, durée), écoulement des gouttières pendant la pluie, inspection visuelle et
  caméra des regards trouvés, test au colorant pour identifier EU/EP, essai de perméabilité et piézomètre ou sondage à la tarière en
  saison humide, recherche du regard public de l'impasse le plus proche.
* **Entretien (si travaux)** : inspection des regards 2 fois par an et après un orage, curage de la décantation R1 une fois par an,
  essai du clapet (B, C), contrôle du niveau dans le puisard après pluie (A), test de la pompe et de l'alarme (C) tous les trimestres,
  surveillance des fissures, y compris sur le mur mitoyen (repères datés).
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
    ws = wb.create_sheet("Infiltration_A")
    ws.append(["permeabilite_m_s", "debit_infiltration_l_h", "duree_vidange_h", "statut_SIMULATION"])
    for k, q, t, st in sens_k:
        ws.append([k, round(q, 2), round(t, 1), st])
    ws.append([])
    ws.append([f"Puisard A-PI Ø{PI['diametre']} m : volume utile {V_u} m³, surface d'infiltration {S_inf} m², volume entrant scénario {V_in} m³ — SIMULATION"])
    ws = wb.create_sheet("Avertissement")
    ws["A1"] = (f"Quantités indicatives calculées depuis le modèle {REV} — AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA. "
                "Non contractuel. Aucun coût estimé.")
    wb.save(ETU / "quantitatif.xlsx")


# ----------------------------------------------------------------------------- dossier SAGe (brouillon)
PJ_SAGE = (("situation", r"^P01_Situation"), ("plan de masse variante B", r"^P03_Masse_Projet_B"),
           ("profil en long variante B", r"^P05_Profils?_[A-Z]*B"), ("coupe en limite / branchement", r"^P06_Coupes?_2"))


def dossier_sage():
    SAGE.mkdir(exist_ok=True)
    for old in SAGE.glob("P*.pdf"):  # plans de la révision précédente
        old.unlink()
    pj, manquants = [], []
    for role, motif in PJ_SAGE:
        n = plan(motif)
        if n:
            shutil.copy(PLANS / f"{n}.pdf", SAGE / f"{n}.pdf")
            pj.append(f"{n}.pdf")
        else:
            manquants.append(role)
    pj_txt = ", ".join(pj) if pj else "[plans à joindre]"
    if manquants:
        pj_txt += f" — **plans manquants à ajouter : {', '.join(manquants)}**"
    md = f"""# Demande de faisabilité et d'autorisation de rejet d'eaux de drainage — PROJET DE COURRIER (non envoyé)

> **BROUILLON préparé par conception assistée par IA (révision {REV}). À relire, compléter et signer par le propriétaire. Rien n'a été transmis.**
> Les champs entre crochets sont à compléter. Seules des informations avérées y figurent ; les points non vérifiés sont signalés comme tels.

**Destinataire :** Les Eaux du SAGe — service Travaux branchements — travaux.branchements@sivom-sag.fr (adresse indiquée dans la notice de
raccordement 2025).
**Objet :** Demande de faisabilité — rejet d'eaux de drainage et/ou de ruissellement au réseau d'eaux pluviales de l'impasse du Haumont —
91 avenue des Platanes, 31860 Villate (parcelle AC0268)

Madame, Monsieur,

Propriétaire de la maison individuelle existante (avec sous-sol) située 91 avenue des Platanes à Villate, sur la parcelle cadastrale
**AC0268**, je constate des flaques d'eau près des façades après les pluies. Ma maison est **jumelée** avec la maison voisine (parcelle
AC0270), dont elle est séparée par un mur mitoyen. Ma parcelle est bordée au nord par l'**impasse du Haumont** ; entre ma limite et la
chaussée se trouve la parcelle AC0131 (aire goudronnée de l'impasse), qui fait partie du domaine public à ma connaissance
[à confirmer]. J'étudie, avec l'appui de professionnels, d'abord des mesures de surface, puis le cas échéant un drainage peu profond
déporté de la façade nord-ouest.

Au titre des articles 31 à 33 de votre règlement de service, je vous remercie de bien vouloir m'indiquer :

1. si le rejet d'**eaux de drainage** (et/ou de ruissellement des abords) au réseau public d'eaux pluviales est recevable pour cette adresse ;
2. la présence, la nature, le diamètre et la **cote de fil d'eau** du collecteur EP de l'**impasse du Haumont au droit de la parcelle AC0268**,
   ainsi qu'un extrait du plan de récolement ;
3. la possibilité de créer un **branchement neuf** avec boîte de branchement en domaine public, en limite de ma propriété côté impasse, et si la parcelle AC0131
   relève bien du domaine public (ou, à défaut, les conditions d'une traversée) ;
4. le **débit maximal admissible** et les exigences de régulation, de décantation et de protection contre le reflux (art. 41.2.8 — la maison
   comporte un sous-sol) ;
5. si vous attendez qu'une **solution d'infiltration à la parcelle** soit d'abord étudiée (essai de perméabilité), compte tenu du sol
   argileux, et si cet essai doit accompagner la demande ;
6. si un **relevage** (petite pompe vers la boîte de branchement EP) serait accepté dans le cas où l'écoulement gravitaire serait impossible ;
7. la liste des pièces attendues pour une maison existante sans permis de construire, ainsi que les délais et le coût d'un branchement neuf
   sous l'impasse du Haumont (voie communale ou communautaire à ma connaissance [à confirmer]).

Je joins à titre d'information un plan de situation, un plan de masse de principe, un profil altimétrique de principe et une coupe de
principe en limite de propriété, établis en avant-projet sur données publiques (sans relevé ni cote de votre réseau). La nature des eaux
est la suivante : eaux de ruissellement et, le cas échéant, eaux de drainage superficiel (origine pluviale présumée, **à confirmer** ;
aucune venue d'eau permanente n'est connue à ce jour). Le débit est estimatif et à confirmer : drain en sol argileux, très faible (inférieur
à 0,1 L/s dans le scénario étudié) ; les eaux de toiture resteront sur un réseau distinct.

Je me tiens à votre disposition pour une visite technique.

Veuillez agréer, Madame, Monsieur, l'expression de mes salutations distinguées.

[Nom, prénom, adresse, téléphone] — [date] — [signature]

**Pièces jointes (avant-projet, non exécutoires, révision {REV}) :** {pj_txt}.
Formulaire officiel : `01_donnees_sources/documents/SAGe_Demande_raccordement_EP.pdf` (à remplir à la main ; ne pas le joindre tant que le
principe n'est pas accepté par le SAGe).
"""
    (SAGE / "lettre_demande_SAGe_BROUILLON.md").write_text(md, encoding="utf-8")
    rendre(md, "lettre_demande_SAGe_BROUILLON", "Demande SAGe (brouillon)", dossier=SAGE)
    (SAGE / "LISEZMOI.md").write_text(
        f"# Sous-dossier de demande au SAGe (brouillon, révision {REV})\n\nContenu : lettre de demande (BROUILLON, non signée, non "
        f"envoyée) relative au pluvial de l'impasse du Haumont ; plans de principe : {', '.join(pj) or 'aucun'}"
        + (f" ; plans manquants : {', '.join(manquants)}" if manquants else "")
        + ".\nNe rien transmettre sans relecture et accord du propriétaire. Mettre à jour après le levé, l'essai de perméabilité et "
          "la vérification du statut d'AC0131.\n", encoding="utf-8")
    return pj, manquants


# ----------------------------------------------------------------------------- dossier complet + synthèse
def dossier_complet(md_diag, md_hyd):
    fig = []
    for motif in (r"^P03_Masse_Projet_B", r"^P03_Masse_Projet_A", r"^P05_Profils?_[A-Z]*B", r"^P06_Coupes?_1", r"^P06_Coupes?_2"):
        p = png(motif)
        if p:
            fig.append(f"![{p.stem}]({img64(p)})\n\n*{p.stem}*\n")
    fig = "\n".join(fig) or "*Images de contrôle des plans indisponibles : voir 04_plans/.*"
    rec = ROOT / "02_sig_photogrammetrie/rapports/damier_drone_ortho.png"
    rec_txt = f"![damier]({img64(rec)})\n\n" if rec.exists() else ""
    md = (f"# Dossier d'avant-projet — drainage, 91 avenue des Platanes, Villate (parcelle AC0268)\n\n**Révision {REV} — {DATE}**\n\n"
          "Sommaire : 1. Diagnostic et variantes (dont évolutions V1 → V2) · 2. Note hydraulique · 3. Extraits de plans · 4. Recalage · "
          "5. Références\n\n"
          + md_diag.replace("# Diagnostic et variantes", "## PARTIE 1 — Diagnostic et variantes", 1)
          + "\n\n" + md_hyd.replace("# Note hydraulique", "## PARTIE 2 — Note hydraulique", 1)
          + "\n\n## PARTIE 3 — Extraits de plans (jeu complet en A3 : 04_plans/)\n\n" + fig
          + f"\n\n## PARTIE 4 — Recalage drone (illustratif)\n\n{rec_txt}Rapport complet : "
            "02_sig_photogrammetrie/rapports/rapport_recalage.html\n\n## PARTIE 5 — Références réglementaires\n\n"
            "Voir 05_etudes/references_reglementaires.md (97 références : page imprimée, page PDF, citation, statut).\n")
    rendre(md, "dossier_avant_projet", "Dossier d'avant-projet")
    LIV.mkdir(exist_ok=True)
    synth = md_diag.split("## 3.")[0].replace("# Diagnostic et variantes", "# Dossier de synthèse")
    n_plans = len(IDX.get("plans", [])) or len(list(PLANS.glob("P*.pdf")))
    synth += (f"\n\n## Ce qui a été fait\n\nDonnées IGN téléchargées (ortho 2025, LiDAR HD, cadastre, BD TOPO) ; plan pluvial PLU recalé "
              f"(RMSE {TP['controle']['rmse_plani_m']:.2f} m) ; 2 photos drone rectifiées en 2D (illustratif) ; 97 références réglementaires vérifiées ; "
              f"modèle paramétrique (GPKG + JSON) révision {REV} ; maquette FreeCAD (FCStd, STEP, GLB) ; {n_plans} plans A3 ; note hydraulique "
              "avec calcul d'infiltration ; application web locale ; tests automatiques.\n\n## Ce qui reste à faire\n\nVoir « Données et "
              "décisions nécessaires avant exécution » (dossier_avant_projet.pdf, §8) et 00_pilotage/questions_et_validations.md.\n")
    rendre(synth, "dossier_synthese", "Dossier de synthèse", dossier=LIV)


if __name__ == "__main__":
    hyd = note_hydraulique()
    diag = diagnostic_variantes()
    quantitatif_xlsx()
    pj, manquants = dossier_sage()
    dossier_complet(diag, hyd)
    print("études générées ; pièces jointes SAGe :", pj, "; manquantes :", manquants or "aucune")

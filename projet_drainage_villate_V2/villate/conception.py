"""Modèle de l'existant + conception paramétrique des variantes (source de vérité commune).

Entrées : données IGN brutes (01_donnees_sources/donnees_sig_brutes), couches recalées (02_*),
          paramètres (03_freecad/parametres/parametres_projet.csv).
Sorties : - 02_sig_photogrammetrie/vecteurs/projet_villate.gpkg (Lambert-93, une couche par thème)
          - 03_freecad/parametres/modele_donnees.json (coordonnées locales m, lu par FreeCAD et les plans)
          - 06_webapp/public/data/*.geojson|json (WGS84) pour l'application
          - 05_etudes/nomenclature.csv, 05_etudes/quantitatif.csv, 05_etudes/calculs_variantes.csv
Les identifiants (ex. B-DR1, B-R1) sont identiques dans tous les livrables.
"""
import csv
import datetime as dt
import json
import math
import pathlib

import geopandas as gpd
import numpy as np
import rasterio
import shapely
from shapely.geometry import LineString, Point, Polygon, shape

from . import hydraulique as hy
from .referentiel import E0, N0, TRANSFORMATION, l93_to_wgs, wgs_to_l93

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "01_donnees_sources" / "donnees_sig_brutes"
VEC = ROOT / "02_sig_photogrammetrie" / "vecteurs"
PAR = ROOT / "03_freecad" / "parametres"
WEB = ROOT / "06_webapp" / "public" / "data"
ETU = ROOT / "05_etudes"

STATUTS = ["OBSERVE", "MESURE", "DOCUMENTE", "ESTIME", "A_VERIFIER", "PROJETE", "AUTORISE"]


# ----------------------------------------------------------------------------- paramètres
def lire_parametres(path=None):
    path = path or PAR / "parametres_projet.csv"
    out = {}
    for r in csv.DictReader(open(path, encoding="utf-8"), delimiter=";"):
        v = r["valeur"].strip()
        try:
            val = float(v) if v else None
        except ValueError:
            val = v
        out[r["cle"]] = dict(valeur=val, unite=r["unite"], statut=r["statut"], source=r["source"],
                             description=r["description"])
    return out


def P(par, k):
    return par[k]["valeur"]


# ----------------------------------------------------------------------------- utilitaires
def to_local(g):
    return shapely.transform(g, lambda c: np.array(wgs_to_l93(c[:, 0], c[:, 1])).T - [E0, N0])


def local_to_l93(g):
    return shapely.transform(g, lambda c: c + [E0, N0])


def local_to_wgs(g):
    return shapely.transform(g, lambda c: np.array(l93_to_wgs(c[:, 0] + E0, c[:, 1] + N0)).T)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v)


class Terrain:
    """Échantillonnage bilinéaire du MNT LiDAR HD (NGF-IGN69)."""

    def __init__(self):
        self.ds = rasterio.open(RAW / "mnt_lidarhd_0m50.tif")
        self.a = self.ds.read(1)
        self.tr = self.ds.transform

    def z(self, x, y):
        col, row = ~self.tr * (x + E0, y + N0)
        col -= 0.5
        row -= 0.5
        c0, r0 = int(math.floor(col)), int(math.floor(row))
        fc, fr = col - c0, row - r0
        a = self.a
        v = (a[r0, c0] * (1 - fc) * (1 - fr) + a[r0, c0 + 1] * fc * (1 - fr) + a[r0 + 1, c0] * (1 - fc) * fr
             + a[r0 + 1, c0 + 1] * fc * fr)
        return float(v)


# ----------------------------------------------------------------------------- existant
PARCELLE = "AC0268"          # terrain du projet (déclaration du propriétaire, 20/12/2026)
PARCELLE_JUMELLE = "AC0270"  # maison jumelée voisine (même bâtiment cadastral)
PARCELLE_VOIE = "AC0131"     # impasse du Haumont (déclarée domaine public par le propriétaire — à vérifier)


def _poly(g):
    if hasattr(g, "geoms"):
        g = max(g.geoms, key=lambda x: x.area)
    return g


def charger_existant():
    def feats(name):
        return json.load(open(RAW / f"{name}.geojson"))["features"]

    parc = {f["properties"]["section"] + f["properties"]["numero"]: (to_local(shape(f["geometry"])), f["properties"])
            for f in feats("pci_parcelle")}
    g268 = _poly(parc[PARCELLE][0])
    batiment = None
    for f in feats("pci_batiment"):
        g = to_local(shape(f["geometry"]))
        if f["properties"].get("type") == "Bâtiment en dur" and g.intersects(g268):
            batiment = _poly(g)
    # V2 : maisons jumelées — la maison du projet est la partie du bâtiment cadastral située sur AC0268,
    # la partie sur AC0270 est la maison voisine (mur mitoyen le long de la limite cadastrale).
    house = _poly(batiment.intersection(g268))
    house = shapely.Polygon(shapely.simplify(house, 0.02).exterior.coords)
    voisine = _poly(batiment.intersection(_poly(parc[PARCELLE_JUMELLE][0])))
    bdtopo = None
    for f in feats("bdtopo_batiment"):
        g = to_local(shapely.force_2d(shape(f["geometry"])))
        if g.intersection(batiment).area > 100:
            bdtopo = f["properties"]
    routes = [(to_local(shapely.force_2d(shape(f["geometry"]))), f["properties"]) for f in feats("bdtopo_troncon_de_route")]
    batis = [to_local(shape(f["geometry"])) for f in feats("pci_batiment")]
    batis = [b for b in batis if b.intersection(batiment).area < 1] + [voisine]
    reseau = json.load(open(VEC / "reseau_pluvial_plan_PLU_emprise_l93.geojson"))["features"]
    clip = shapely.box(-60, -40, 110, 110)  # zone d'étude (repère local, m)
    # les tirets du tracé pointillé sont fusionnés en bande continue (dilatation 6,5 m puis érosion 6 m ; tirets espacés ~12 m)
    props0 = reseau[0]["properties"] if reseau else {}
    bande = shapely.unary_union([shapely.transform(shape(f["geometry"]), lambda c: c - [E0, N0]) for f in reseau])
    bande = bande.buffer(6.5).buffer(-6.0).intersection(clip)
    reseau = [(g, dict(props0, id=f"EP-PUB-PLAN-{i:02d}", note="bande continue issue des tirets du plan (fusion 6,5 m)"))
              for i, g in enumerate(getattr(bande, "geoms", [bande]))]
    reseau = [(g.geoms[0] if g.geom_type == "MultiPolygon" and len(g.geoms) == 1 else g, p) for g, p in reseau
              if not g.is_empty and g.area > 1]
    reseau = [(gg, p) for g, p in reseau for gg in getattr(g, "geoms", [g]) if gg.geom_type == "Polygon"]
    return dict(parcelles=parc, maison=house, batiment_complet=batiment, maison_voisine=voisine, maison_bdtopo=bdtopo,
                routes=routes, batis=batis, reseau_plan=reseau)


def geometrie_maison(house):
    """Sommets nommés de la maison (partie AC0268 du bâtiment jumelé) et normales extérieures.

    Anneau horaire depuis le sommet le plus à l'ouest : F (angle ouest) -> A (angle nord) -> B -> C (décrochement)
    -> D -> E ; D-E = MUR MITOYEN sur la limite AC0268/AC0270 ; A-B = façade NO (côté jardin et impasse du Haumont).
    """
    ring = shapely.geometry.polygon.orient(house, sign=-1.0)
    c = np.array(ring.exterior.coords)[:-1]
    if len(c) != 6:
        raise ValueError("emprise inattendue : %d sommets (6 attendus)" % len(c))
    iF = int(np.argmin(c[:, 0]))
    c = np.roll(c, -iF, axis=0)
    names = dict(zip("FABCDE", c))
    cent = np.array(house.centroid.coords[0])
    dAB = unit(names["B"] - names["A"])
    nNW = np.array([-dAB[1], dAB[0]])
    if (names["A"] - cent) @ nNW < 0:
        nNW = -nNW
    dFE = unit(names["E"] - names["F"])
    nSE = -nNW if dFE @ dAB > 0.9 else np.array([dFE[1], -dFE[0]])
    nW = -dAB
    return names, dAB, nNW, nSE, nW


def trace_reseau_nord(ex, voie):
    """Tracé présumé du pluvial de l'impasse du Haumont : polyligne des centres des tirets du plan PLU
    situés à moins de 6 m de l'axe VOI-18, ordonnés le long de l'axe (incertitude ±5 m)."""
    c = [(voie.project(g.centroid), g.centroid) for g, p in ex["reseau_plan"] if g.centroid.distance(voie) < 6 and g.area < 200]
    c.sort(key=lambda t: t[0])
    return LineString([pt.coords[0] for _, pt in c])


def emplacement_puisard(prop, batis, d_bati, d_lim, T):
    """Point de la parcelle qui maximise min(distance bâti / d_bati, distance limite / d_lim) (grille 0,25 m)."""
    bat = shapely.unary_union(batis)
    x0, y0, x1, y1 = prop.bounds
    best = None
    for x in np.arange(math.floor(x0), x1, 0.25):
        for y in np.arange(math.floor(y0), y1, 0.25):
            p = Point(x, y)
            if not prop.contains(p):
                continue
            db, dl = p.distance(bat), p.distance(prop.exterior)
            s = min(db / d_bati, dl / d_lim)
            if best is None or s > best[0] + 1e-9:
                best = (s, db, dl, float(x), float(y))
    zone = prop.buffer(-d_lim).difference(bat.buffer(d_bati))
    return np.array(best[3:]), dict(distance_bati_m=round(best[1], 2), distance_limite_m=round(best[2], 2)), zone


# ----------------------------------------------------------------------------- conception
def concevoir(par=None):
    par = par or lire_parametres()
    ex = charger_existant()
    T = Terrain()
    h = ex["maison"]
    S, dAB, nNW, nSE, nW = geometrie_maison(h)
    rec = P(par, "recul_drain_facade")
    prop = _poly(ex["parcelles"][PARCELLE][0])
    lim_jum = prop.boundary.intersection(_poly(ex["parcelles"][PARCELLE_JUMELLE][0]).buffer(0.05))
    lim_jum = shapely.line_merge(lim_jum) if lim_jum.geom_type == "MultiLineString" else lim_jum
    # axe de l'impasse du Haumont le plus proche du terrain (VOI-18)
    voies = [g for g, p in ex["routes"] if (p.get("nom_voie_ban_gauche") or p.get("nom_1_gauche") or "").startswith("Impasse du Haumont")]
    axe = min(voies, key=lambda g: g.distance(prop))
    axe_av = [g for g, p in ex["routes"] if (p.get("nom_voie_ban_gauche") or p.get("nom_1_gauche") or "").startswith("Avenue des Platanes")]
    axe_av = shapely.line_merge(shapely.unary_union(axe_av))
    if axe_av.geom_type == "MultiLineString":
        axe_av = min(axe_av.geoms, key=lambda g: g.distance(Point(20, 20)))
    trace = trace_reseau_nord(ex, axe)
    # limite riveraine de l'impasse (AC0268 / AC0131) : f0 = angle commun avec AC0270
    g131 = _poly(ex["parcelles"][PARCELLE_VOIE][0])
    pc = np.array(prop.exterior.coords)
    segs = [(pc[i], pc[i + 1]) for i in range(len(pc) - 1)]
    front = [s for s in segs if np.linalg.norm(s[1] - s[0]) > 3 and Point(*((s[0] + s[1]) / 2)).distance(g131) < 0.3]
    front.sort(key=lambda s: -np.linalg.norm(s[1] - s[0]))
    f0, f1 = front[0]
    if Point(*f0).distance(lim_jum) > Point(*f1).distance(lim_jum):
        f0, f1 = f1, f0
    df = unit(f1 - f0)
    n_in = np.array([-df[1], df[0]])
    if not prop.contains(Point(*(f0 + df * 2 + n_in * 0.5))):
        n_in = -n_in
    q = f0 + df * P(par, "position_bb_frontage_m")

    d_mit = P(par, "distance_min_limite_mitoyenne")
    pts = {"RC1": S["A"] - dAB * rec + nNW * rec}   # amont : angle nord (côté ouest de la façade NO)
    t = 0.3
    while True:  # regard R1 au bout est de la façade NO, à >= d_mit de la limite mitoyenne
        r1 = S["B"] + nNW * rec + dAB * t
        if Point(*r1).distance(lim_jum) >= d_mit or t < -6:
            break
        t -= 0.1
    pts["R1"] = r1
    pts["R2"] = q + n_in * 1.0
    pts["BB"] = q - n_in * 0.3
    pts["R3"] = q + n_in * 3.0          # regard de visite : alignement R3-R2-BB perpendiculaire à la limite
    pts["COLL"] = np.array(trace.interpolate(trace.project(Point(*pts["BB"]))).coords[0])
    pi, dist_pi, zone_infiltration = emplacement_puisard(prop, ex["batis"] + [h], P(par, "distance_min_rejet_bati"),
                                                         P(par, "distance_min_puisard_limite"), T)
    pts["PI"] = pi
    L_drain = float(np.linalg.norm(pts["RC1"] - pts["R1"]))
    n_int = int(math.ceil(L_drain / P(par, "espacement_max_regards_drain"))) - 1
    for k in range(n_int):  # regards de curage intermédiaires (espacement <= 15 m)
        pts[f"RC{k + 2}"] = pts["RC1"] + (pts["R1"] - pts["RC1"]) * (k + 1) / (n_int + 1)

    ctrl = {
        "distance_R1_limite_mitoyenne_m": float(Point(*pts["R1"]).distance(lim_jum)),
        "longueur_mur_mitoyen_m": float(np.linalg.norm(S["E"] - S["D"])),
        "distance_BB_axe_impasse_m": float(Point(*pts["BB"]).distance(axe)),
        "distance_puisard_bati_m": dist_pi["distance_bati_m"],
        "distance_puisard_limite_m": dist_pi["distance_limite_m"],
        "longueur_limite_impasse_m": float(np.linalg.norm(f1 - f0)),
        "longueur_drain_m": L_drain,
        "facade_NO_m": float(np.linalg.norm(S["B"] - S["A"])),
    }
    tn = {k: T.z(*v) for k, v in pts.items()}

    def noeud(vid, key, typ, statut, extra=None):
        d = dict(id=vid, cle=key, type=typ, x=float(pts[key][0]), y=float(pts[key][1]), tn=round(tn[key], 3),
                 statut=statut, tn_source="MNT LiDAR HD IGN 0,5 m (±%.2f m)" % P(par, "incertitude_mnt"))
        d.update(extra or {})
        return d

    NOTE_COLL = ("position et cote du collecteur INCONNUES (plan PLU 2018 indicatif, ±5 m) — pluvial présumé sous "
                 "l'impasse du Haumont (VOI-18)")
    MAT_BR = "PVC SN16 Ø160 emboîtement non collé — réalisé par le SAGe"
    MAT_CP = "PVC assainissement Ø100 plein, joints élastomère"
    variantes = {}
    chain_rc = sorted([k for k in pts if k.startswith("RC")], key=lambda k: int(k[2:]))
    for V in ("A", "B", "C"):
        nodes, secs = [], []
        dmin_drain = P(par, "profondeur_min_drain") if V != "C" else 0.35
        # --- drain perforé (amont RC1 -> R1)
        order = chain_rc + ["R1"]
        zin, zout = hy.propager_fils_eau([tn[k] for k in order],
                                         [float(np.linalg.norm(pts[order[i + 1]] - pts[order[i]])) for i in range(len(order) - 1)],
                                         tn["RC1"] - dmin_drain, P(par, "pente_min_drain"), dmin_drain,
                                         [P(par, "chute_regard")] * len(order))
        for i, k in enumerate(order):
            typ = ("regard_curage_amont" if k == "RC1" else "regard_curage" if k.startswith("RC") else
                   ("regard_collecte_decantation" if V != "C" else "puisard_relevage"))
            nodes.append(noeud(f"{V}-{k}", k, typ, "PROJETE", dict(fe_entree=round(zin[i], 3), fe_sortie=round(zout[i], 3),
                                                                  diametre=P(par, "diam_regard"))))
        for i in range(len(order) - 1):
            secs.append(dict(id=f"{V}-DR1" + (f".{i + 1}" if len(order) > 2 else ""), de=f"{V}-{order[i]}", vers=f"{V}-{order[i + 1]}",
                             type="drain_perfore", materiau="drain bâtiment Ø90 SN4 à cunette (ex. BATIFIBRE) — à valider",
                             d_ext=P(par, "diam_drain_ext"), d_int=0.080, K=P(par, "rugosite_strickler_drain"),
                             z_amont=round(zout[i], 3), z_aval=round(zin[i + 1], 3), statut="PROJETE",
                             profondeur_min=dmin_drain))
        if V == "A":  # puisard d'infiltration sur la parcelle, sans rejet au réseau
            r1 = nodes[-1]
            r1["fe_sortie"] = round(r1["fe_entree"] - P(par, "chute_regard"), 3)
            r1["fond_decantation"] = round(r1["fe_sortie"] - P(par, "profondeur_decantation"), 3)
            L = float(np.linalg.norm(pts["PI"] - pts["R1"]))
            zi = min(r1["fe_sortie"] - P(par, "pente_collecteur") * L, tn["PI"] - P(par, "profondeur_min_collecteur"))
            secs.append(dict(id="A-CP1", de="A-R1", vers="A-PI", type="collecteur_prive", materiau=MAT_CP,
                             d_ext=P(par, "diam_collecteur_ext"),
                             d_int=P(par, "diam_collecteur_ext") - 2 * P(par, "epaisseur_collecteur"),
                             K=P(par, "rugosite_strickler_pvc"), z_amont=r1["fe_sortie"], z_aval=round(zi, 3), statut="PROJETE"))
            D = P(par, "diam_puisard_infiltration")
            fond = tn["PI"] - P(par, "profondeur_puisard_infiltration")
            hu = max(zi - fond, 0.0)
            V_utile = math.pi * D ** 2 / 4 * hu
            A_inf = math.pi * D ** 2 / 4 + math.pi * D * hu / 2   # fond + moitié de la paroi mouillée (convention)
            nodes.append(noeud("A-PI", "PI", "puisard_infiltration", "PROJETE — sous réserve d'essai de perméabilité",
                               dict(fe_entree=round(zi, 3), fond_puisard=round(fond, 3), diametre=D,
                                    volume_utile_m3=round(V_utile, 2), surface_infiltration_m2=round(A_inf, 2),
                                    distance_bati_m=dist_pi["distance_bati_m"], distance_limite_m=dist_pi["distance_limite_m"],
                                    note=f"buses béton perforées Ø{D * 1000:.0f} sur lit de gravier lavé, géotextile en pourtour ; "
                                         "nappe et perméabilité INCONNUES")))
        elif V == "B":  # branchement gravitaire au pluvial de l'impasse du Haumont
            r1 = nodes[-1]
            r1["fe_sortie"] = round(r1["fe_entree"] - P(par, "chute_regard"), 3)
            r1["fond_decantation"] = round(r1["fe_sortie"] - P(par, "profondeur_decantation"), 3)
            seq = ["R1", "R3", "R2", "BB", "COLL"]
            L = [float(np.linalg.norm(pts[seq[i + 1]] - pts[seq[i]])) for i in range(len(seq) - 1)]
            pent = [P(par, "pente_collecteur")] * 3 + [P(par, "pente_min_branchement_public")]
            # en BB, la sortie doit garantir la couverture du branchement public (REF-CTEP-3.1.3)
            dmin = [P(par, "profondeur_min_collecteur")] * 2 + [
                max(P(par, "profondeur_min_collecteur"), P(par, "couverture_min_public") + P(par, "diam_branchement_public_ext")
                    - P(par, "chute_regard")), 0.0]
            z = r1["fe_sortie"]
            zins = {}
            prev = "R1"
            for i, k in enumerate(seq[1:]):
                zi = min(z - pent[i] * L[i], tn[k] - dmin[i]) if k != "COLL" else z - pent[i] * L[i]
                zins[k] = zi
                chute = P(par, "chute_clapet") if k == "R2" else P(par, "chute_regard") if k in ("R3", "BB") else 0
                secs.append(dict(
                    id="B-" + {"R3": "CP1", "R2": "CP2", "BB": "CP3", "COLL": "BR1"}[k], de=f"B-{prev}", vers=f"B-{k}",
                    type="branchement_public" if k == "COLL" else "collecteur_prive",
                    materiau=MAT_BR if k == "COLL" else MAT_CP,
                    d_ext=P(par, "diam_branchement_public_ext") if k == "COLL" else P(par, "diam_collecteur_ext"),
                    d_int=(0.160 - 2 * 0.0062) if k == "COLL" else P(par, "diam_collecteur_ext") - 2 * P(par, "epaisseur_collecteur"),
                    K=P(par, "rugosite_strickler_pvc"), z_amont=round(z, 3), z_aval=round(zi, 3),
                    statut="PROJETE — travaux SAGe sous autorisation" if k == "COLL" else "PROJETE",
                    public=(k == "COLL")))
                z = zi - chute
                if k == "COLL":
                    nodes.append(noeud("B-COLL", "COLL", "raccordement_collecteur_public_presume", "A_VERIFIER",
                                       dict(fe_arrivee_branchement=round(zi, 3), incertitude_plani_m=5.0, note=NOTE_COLL)))
                else:
                    typ = {"R3": "regard_visite", "R2": "regard_jonction_anti_refoulement", "BB": "boite_branchement_public"}[k]
                    st = "PROJETE — ouvrage SAGe (domaine public, impasse du Haumont)" if k == "BB" else "PROJETE"
                    nodes.append(noeud(f"B-{k}", k, typ, st, dict(fe_entree=round(zi, 3), fe_sortie=round(z, 3),
                                                                  diametre=P(par, "diam_regard") if k != "BB" else 0.40)))
                prev = k
        else:  # Variante C : puisard de relevage + refoulement PE, puis gravitaire court R2 -> BB -> pluvial nord
            r1 = nodes[-1]
            r1["fond_puisard"] = round(r1["fe_entree"] - 0.8, 3)
            r1["volume_utile_m3"] = P(par, "volume_puisard_relevage")
            r1["diametre"] = 0.80
            prev = "R1"
            for k in ("R3", "R2"):
                secs.append(dict(id=f"C-RF{1 if k == 'R3' else 2}", de=f"C-{prev}", vers=f"C-{k}", type="refoulement",
                                 materiau="PE100 Ø40 PN10 (refoulement), clapet en sortie de pompe", d_ext=0.040, d_int=0.0326,
                                 K=110, z_amont=round(tn[prev] - 0.5, 3), z_aval=round(tn[k] - 0.5, 3), statut="PROJETE"))
                nodes.append(noeud(f"C-{k}", k, "regard_visite" if k == "R3" else "regard_jonction_anti_refoulement", "PROJETE",
                                   dict(fe_entree=round(tn[k] - 0.5, 3), fe_sortie=round(tn[k] - 0.5 - P(par, "chute_clapet"), 3),
                                        diametre=P(par, "diam_regard"))))
                prev = k
            # départ calé pour respecter la couverture minimale du branchement public (REF-CTEP-3.1.3)
            L_bb = float(np.linalg.norm(pts["BB"] - pts["R2"]))
            z_cov = (tn["BB"] - P(par, "couverture_min_public") - P(par, "diam_branchement_public_ext")
                     + P(par, "pente_collecteur") * L_bb + P(par, "chute_regard"))
            z = min(tn["R2"] - 0.5 - P(par, "chute_clapet"), z_cov)
            nodes[-1]["fe_sortie"] = round(z, 3)
            for k, sid in (("BB", "C-CP3"), ("COLL", "C-BR1")):
                Lk = float(np.linalg.norm(pts[k] - pts[prev]))
                pe = P(par, "pente_collecteur") if k == "BB" else P(par, "pente_min_branchement_public")
                zi = z - pe * Lk
                secs.append(dict(id=sid, de=f"C-{prev}", vers=f"C-{k}",
                                 type="branchement_public" if k == "COLL" else "collecteur_prive",
                                 materiau=MAT_BR if k == "COLL" else MAT_CP,
                                 d_ext=0.160 if k == "COLL" else P(par, "diam_collecteur_ext"),
                                 d_int=(0.160 - 2 * 0.0062) if k == "COLL" else P(par, "diam_collecteur_ext") - 2 * P(par, "epaisseur_collecteur"),
                                 K=P(par, "rugosite_strickler_pvc"), z_amont=round(z, 3), z_aval=round(zi, 3),
                                 statut="PROJETE — travaux SAGe sous autorisation" if k == "COLL" else "PROJETE", public=True if k == "COLL" else False))
                if k == "BB":
                    nodes.append(noeud("C-BB", "BB", "boite_branchement_public", "PROJETE — ouvrage SAGe (domaine public, impasse du Haumont)",
                                       dict(fe_entree=round(zi, 3), fe_sortie=round(zi - P(par, "chute_regard"), 3), diametre=0.40)))
                    z = zi - P(par, "chute_regard")
                else:
                    nodes.append(noeud("C-COLL", "COLL", "raccordement_collecteur_public_presume", "A_VERIFIER",
                                       dict(fe_arrivee_branchement=round(zi, 3), incertitude_plani_m=5.0, note=NOTE_COLL)))
                prev = k
        # --- géométrie et calculs des tronçons
        nd = {n["id"]: n for n in nodes}
        for s in secs:
            a, b = nd[s["de"]], nd[s["vers"]]
            s["longueur"] = round(math.hypot(b["x"] - a["x"], b["y"] - a["y"]), 3)
            s["pente"] = round(hy.pente(s["z_amont"], s["z_aval"], s["longueur"]), 5) if s["type"] != "refoulement" else None
            s["tn_amont"], s["tn_aval"] = a["tn"], b["tn"]
            s["profondeur_amont"] = round(a["tn"] - s["z_amont"], 3)
            s["profondeur_aval"] = round(b["tn"] - s["z_aval"], 3)
            s["couverture_min"] = round(min(s["profondeur_amont"], s["profondeur_aval"]) - s["d_ext"], 3)
            if s["type"] != "refoulement":
                qq = hy.manning_strickler_plein(s["d_int"], max(s["pente"], 0), s["K"])
                s["capacite_pleine_l_s"] = round(qq * 1000, 2)
            ctl = []
            if s["type"] != "refoulement" and s["pente"] is not None:
                if s["pente"] <= 0:
                    ctl.append("CONTRE-PENTE")
                elif s["type"] == "drain_perfore" and s["pente"] < P(par, "pente_min_drain") - 1.5e-3 / s["longueur"]:
                    ctl.append("pente < minimum drain")
                elif s["type"] != "drain_perfore" and s["pente"] < 0.005 - 1.5e-3 / s["longueur"]:
                    ctl.append("pente < 0,5 %")
            if s["type"] == "branchement_public":
                cov_req = P(par, "couverture_min_public")
                if s["couverture_min"] < cov_req:
                    ctl.append(f"couverture < {cov_req} m (domaine public)")
            if s["profondeur_amont"] > 1.3 or s["profondeur_aval"] > 1.3:
                ctl.append("tranchée > 1,30 m : blindage obligatoire")
            ln = LineString([(a["x"], a["y"]), (b["x"], b["y"])])
            if ln.intersects(h) or ln.intersects(ex["maison_voisine"]):
                ctl.append("COLLISION AVEC LE BÂTI")
            elif s["type"] != "drain_perfore" and not s.get("public") and ln.distance(h) < 1.5:
                ctl.append("à moins de 1,5 m du bâti")
            if not s.get("public") and ln.distance(lim_jum) < d_mit - 0.05:
                ctl.append("à moins de %.1f m de la limite mitoyenne AC0270" % d_mit)
            if not s.get("public") and b["cle"] not in ("BB", "COLL") and not prop.buffer(0.05).contains(ln):
                ctl.append("HORS PARCELLE AC0268")
            s["distance_bati_m"] = round(min(ln.distance(h), ln.distance(ex["maison_voisine"])), 2)
            s["controles"] = ctl or ["OK géométrique (sous hypothèses)"]
            s["geom_local"] = [[a["x"], a["y"]], [b["x"], b["y"]]]
            npt = max(2, int(s["longueur"] / 0.5) + 1)
            s["profil_tn"] = [[round(s["longueur"] * k / (npt - 1), 2),
                               round(T.z(a["x"] + (b["x"] - a["x"]) * k / (npt - 1), a["y"] + (b["y"] - a["y"]) * k / (npt - 1)), 3)]
                              for k in range(npt)]
        if V == "A":
            variantes[V] = dict(noeuds=nodes, troncons=secs, exutoire="infiltration",
                                faisabilite=faisabilite_infiltration(par, nd["A-PI"], prop, h))
            continue
        # faisabilité de raccordement (réelle : cote inconnue ; simulation : scénario étiqueté)
        coll = nd[f"{V}-COLL"]
        z_reel = P(par, "cote_fe_collecteur_public")
        st_reel, m_reel = hy.faisabilite_gravitaire(coll["fe_arrivee_branchement"], z_reel, P(par, "incertitude_mnt"))
        z_scen = coll["tn"] - P(par, "profondeur_collecteur_public_scenario")
        st_s, m_s = hy.faisabilite_gravitaire(coll["fe_arrivee_branchement"], z_scen, P(par, "incertitude_mnt"))
        variantes[V] = dict(noeuds=nodes, troncons=secs, exutoire="reseau_ep_impasse_du_haumont", faisabilite=dict(
            type="gravitaire",
            reelle=dict(statut=st_reel, marge=m_reel, cote_collecteur=z_reel),
            simulation=dict(statut=st_s, marge=round(m_s, 3), cote_collecteur_scenario=round(z_scen, 3),
                            avertissement="SIMULATION — cote du collecteur supposée à TN-%.2f m, NON MESURÉE"
                                          % P(par, "profondeur_collecteur_public_scenario")),
            cote_arrivee_branchement=coll["fe_arrivee_branchement"],
            niveau_raccordement_minimal_requis=("Le fil d'eau du collecteur public de l'impasse du Haumont au point de "
                                               f"raccordement doit être ≤ {coll['fe_arrivee_branchement']:.2f} m NGF (marge "
                                               f"d'incertitude ±{P(par, 'incertitude_mnt'):.2f} m) pour un écoulement gravitaire.")))
    return dict(par=par, existant=ex, sommets=S, pts=pts, tn=tn, controles_geom=ctrl, variantes=variantes,
                propriete=prop, frontage=[f0.tolist(), f1.tolist()], axe=axe, axe_avenue=axe_av, trace_reseau=trace,
                limite_mitoyenne=lim_jum, zone_infiltration=zone_infiltration, terrain=T,
                normales=dict(dAB=dAB.tolist(), nNW=nNW.tolist(), nSE=nSE.tolist(), nW=nW.tolist()))


def surface_bassin_drain(prop, h):
    """Surface libre de la parcelle côté façade NO (jardin en cuvette drainé par la variante) — ordre de grandeur."""
    S, dAB, nNW, _, _ = geometrie_maison(h)
    far = 200
    demi = Polygon([S["A"] - dAB * far, S["A"] + dAB * far, S["A"] + dAB * far + nNW * far, S["A"] - dAB * far + nNW * far])
    return float(prop.intersection(demi).difference(h).area)


def faisabilite_infiltration(par, pi, prop, h):
    """Variante A : la faisabilité dépend de la perméabilité (non mesurée), de la nappe (inconnue) et de la vidange."""
    k_min = P(par, "permeabilite_min_infiltration")
    k_sc = P(par, "permeabilite_sol_scenario")
    A_b = surface_bassin_drain(prop, h)
    V_in = P(par, "coef_ruissellement_jardin") * A_b * P(par, "hauteur_pluie_scenario") / 1000
    Q_inf = k_sc * pi["surface_infiltration_m2"]
    T_vid = pi["volume_utile_m3"] / Q_inf / 3600 if Q_inf > 0 else float("inf")
    if k_sc < k_min:
        st = "DEFAVORABLE"
    elif T_vid > P(par, "duree_vidange_max") or pi["volume_utile_m3"] < V_in:
        st = "INDETERMINE"
    else:
        st = "FAVORABLE_SOUS_RESERVE"
    return dict(
        type="infiltration",
        reelle=dict(statut="INCONNU", marge=None, permeabilite_mesuree=None,
                    note="perméabilité et niveau de nappe NON MESURÉS (essai de perméabilité et sondage à réaliser)"),
        simulation=dict(statut=st, marge=None, permeabilite_scenario=k_sc, permeabilite_min=k_min,
                        surface_bassin_m2=round(A_b, 1), volume_entrant_m3=round(V_in, 2),
                        volume_utile_m3=pi["volume_utile_m3"], surface_infiltration_m2=pi["surface_infiltration_m2"],
                        debit_infiltration_l_h=round(Q_inf * 3.6e6, 2), duree_vidange_h=round(T_vid, 1),
                        avertissement="SIMULATION — perméabilité %.0e m/s (ordre de grandeur argile), pluie %.0f mm : "
                                      "valeurs NON MESURÉES / NON SOURCÉES" % (k_sc, P(par, "hauteur_pluie_scenario"))),
        cote_arrivee_branchement=None,
        niveau_raccordement_minimal_requis=(
            f"Infiltration envisageable seulement si la perméabilité mesurée au niveau du fond (TN−"
            f"{P(par, 'profondeur_puisard_infiltration'):.2f} m) est ≥ {k_min:.0e} m/s (REF-ANN-6), si la nappe reste à ≥ 1 m sous "
            f"le fond (REF-CTEP-5, qui renvoie au §4.1 du cahier) et si la vidange se fait en ≤ {P(par, 'duree_vidange_max'):.0f} h ; "
            f"puisard à ≥ {P(par, 'distance_min_rejet_bati'):.0f} m de toute construction (REF-PPR-II-2-2-2a)."))


# ----------------------------------------------------------------------------- quantités
PRIX = None  # aucune base de prix sourcée : coûts non estimés (voir 05_etudes/diagnostic_et_variantes.md)


def quantites(res):
    par = res["par"]
    rows = []
    lt = P(par, "largeur_tranchee")
    lp = P(par, "lit_pose")
    for V, d in res["variantes"].items():
        for s in d["troncons"]:
            prof = (s["profondeur_amont"] + s["profondeur_aval"]) / 2 + lp
            L = s["longueur"]
            public = bool(s.get("public"))
            base = dict(variante=V, id=s["id"], type=s["type"], longueur_m=round(L, 2), domaine="public (SAGe)" if public else "privé")
            rows.append(dict(base, poste="canalisation", designation=s["materiau"], quantite=round(L * 1.05, 1), unite="m",
                             statut_quantite="CALCULEE (+5 % chutes)"))
            rows.append(dict(base, poste="fouille", designation=f"tranchée l={lt:.2f} m, prof. moy. {prof:.2f} m",
                             quantite=round(hy.volume_tranchee(L, lt, prof), 2), unite="m3", statut_quantite="CALCULEE (TN LiDAR ±0,15 m)"))
            if s["type"] == "drain_perfore":
                h_enr = 0.30
                rows.append(dict(base, poste="granulat", designation="gravier roulé 10/20 lavé (enrobage drain) — si drain avec granulat",
                                 quantite=round(L * lt * h_enr, 2), unite="m3", statut_quantite="ESTIMEE (mode de pose à choisir)"))
                rows.append(dict(base, poste="geotextile", designation="géotextile filtrant anticontaminant (si enrobage granulaire)",
                                 quantite=round(hy.surface_geotextile_tranchee(L, lt, h_enr) * 1.15, 1), unite="m2",
                                 statut_quantite="ESTIMEE (+15 % recouvrements)"))
            elif s["type"] != "refoulement":
                rows.append(dict(base, poste="lit_pose", designation="sable/gravillon 4/6 lit de pose + enrobage 0,10 m",
                                 quantite=round(L * lt * (lp + s["d_ext"] + 0.10), 2), unite="m3", statut_quantite="CALCULEE"))
            rows.append(dict(base, poste="grillage", designation="grillage avertisseur (vert EP)", quantite=round(L, 1), unite="m",
                             statut_quantite="CALCULEE"))
        for n in d["noeuds"]:
            if n["type"].startswith("raccordement"):
                continue
            des = {"regard_curage_amont": "regard de curage Ø315 PP + tampon (bouchon de tête drain)",
                   "regard_curage": "regard de curage Ø315 PP + tampon",
                   "regard_collecte_decantation": "regard de collecte/décantation Ø315 fond étanche, décantation 0,30 m",
                   "puisard_relevage": "puisard tampon Ø800 + pompe vide-cave/relevage EP, flotteur, alarme niveau haut",
                   "regard_visite": "regard de visite Ø315 PP à fond préformé",
                   "regard_jonction_anti_refoulement": "regard de jonction Ø315/400 avec clapet anti-retour visitable (NF EN 13564-1) — séparé des EP toiture",
                   "boite_branchement_public": "boîte de branchement EP Ø100/Ø160 PVC CR4 min. (SAGe, domaine public — impasse du Haumont)",
                   "puisard_infiltration": "puisard d'infiltration Ø%.0f (buses béton perforées), fond TN-%.2f m, gravier lavé 20/40 + géotextile, tampon"
                   % (P(par, "diam_puisard_infiltration") * 1000, P(par, "profondeur_puisard_infiltration"))}[n["type"]]
            rows.append(dict(variante=V, id=n["id"], type=n["type"], longueur_m="", domaine="public (SAGe)" if n["cle"] == "BB" else "privé",
                             poste="ouvrage", designation=des, quantite=1, unite="u", statut_quantite="CALCULEE"))
            if n["type"] == "puisard_infiltration":
                D, hp = n["diametre"], n["tn"] - n["fond_puisard"]
                rows.append(dict(variante=V, id=n["id"], type=n["type"], longueur_m="", domaine="privé", poste="fouille",
                                 designation=f"fouille puisard Ø{D + 0.6:.1f} m (D + 2 × 0,30 m de gravier), profondeur {hp + 0.2:.2f} m",
                                 quantite=round(math.pi * (D + 0.6) ** 2 / 4 * (hp + 0.2), 2), unite="m3", statut_quantite="CALCULEE"))
                rows.append(dict(variante=V, id=n["id"], type=n["type"], longueur_m="", domaine="privé", poste="granulat",
                                 designation="gravier roulé lavé 20/40 (couronne 0,30 m + lit 0,20 m)",
                                 quantite=round(math.pi * ((D + 0.6) ** 2 - D ** 2) / 4 * hp + math.pi * (D + 0.6) ** 2 / 4 * 0.2, 2),
                                 unite="m3", statut_quantite="CALCULEE"))
                rows.append(dict(variante=V, id=n["id"], type=n["type"], longueur_m="", domaine="privé", poste="essai",
                                 designation="essai de perméabilité (Porchet/Matsuo) au niveau du fond + sondage nappe — AVANT tout travaux",
                                 quantite=1, unite="forfait", statut_quantite="PREALABLE OBLIGATOIRE"))
        # mesures de surface communes (étape 1)
        rows.append(dict(variante=V, id=f"{V}-MS1", type="mesure_surface", longueur_m="", domaine="privé", poste="reprofilage",
                         designation="reprofilage du TN en pente >= 3 % vers l'extérieur sur 2 m autour des façades (terre végétale)",
                         quantite=round(res["zone_reprofilage_m2"], 1), unite="m2", statut_quantite="CALCULEE (emprise propriété présumée)"))
        rows.append(dict(variante=V, id=f"{V}-MS2", type="mesure_surface", longueur_m="", domaine="privé", poste="gouttieres",
                         designation="contrôle/étanchéité descentes EP, raccord à un collecteur EP distinct (positions À RELEVER)",
                         quantite=1, unite="forfait", statut_quantite="A_VERIFIER"))
    return rows


# ----------------------------------------------------------------------------- export
def exporter(res=None):
    res = res or concevoir()
    ex = res["existant"]
    par = res["par"]
    VEC.mkdir(parents=True, exist_ok=True)
    WEB.mkdir(parents=True, exist_ok=True)
    gpkg = VEC / "projet_villate.gpkg"
    if gpkg.exists():
        gpkg.unlink()
    h = ex["maison"]
    prop = res["propriete"]
    zone_recul = h.buffer(P(par, "recul_drain_facade"), join_style="mitre").difference(h)
    res["zone_reprofilage_m2"] = float(zone_recul.intersection(prop).area)
    layers = {}

    def add(layer, geoms_props):
        rows = [dict(p, geometry=local_to_l93(g)) for g, p in geoms_props]
        layers[layer] = gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:2154")

    near = Point(20, 30).buffer(90)
    add("parcelles", [(g, dict(id=k, contenance_m2=p["contenance"], surface_sig_m2=round(g.area, 1), statut="DOCUMENTE",
                               source="PCI Express IGN (cadastre, non bornage)"))
                      for k, (g, p) in ex["parcelles"].items() if g.intersects(near)])
    add("propriete_presumee", [(prop, dict(id="PROP-1", parcelles="AC0268", surface_m2=round(prop.area, 1),
                                           statut="DOCUMENTE",
                                           note="Terrain du projet = parcelle AC0268 seule (déclaration du propriétaire, 20/12/2026) ; "
                                                "limites cadastrales non bornées"))])
    bt = ex["maison_bdtopo"] or {}
    add("maison", [(h, dict(id="BAT-01", surface_m2=round(h.area, 1), statut="DOCUMENTE",
                            note="maison jumelée : partie AC0268 du bâtiment cadastral, mur mitoyen sur la limite AC0270",
                            source="PCI Express (emprise cadastrale découpée par la limite AC0268/AC0270, précision ~0,5-1 m) ; BD TOPO " + str(bt.get("cleabs")),
                            hauteur_bdtopo_m=bt.get("hauteur"), alt_max_toit_bdtopo=bt.get("altitude_maximale_toit"),
                            sous_sol="OUI (déclaration propriétaire 20/12/2026) — profondeur INCONNUE",
                            fondations="INCONNUES — non mesurées"))])
    add("batiments_voisins", [(g, dict(id="BATV-JUM" if g.equals(ex["maison_voisine"]) else f"BATV-{i:03d}", statut="DOCUMENTE",
                                       source="PCI Express" + (" (maison jumelée voisine, AC0270)" if g.equals(ex["maison_voisine"]) else "")))
                              for i, g in enumerate(ex["batis"]) if g.intersects(near)])
    add("voirie_axes", [(g, dict(id=f"VOI-{i:02d}", nom=p.get("nom_voie_ban_gauche") or p.get("nom_1_gauche"),
                                 nature=p.get("nature"), gestion=p.get("gestionnaire") or p.get("gestion"),
                                 numero=p.get("cpx_numero") or p.get("numero"), statut="DOCUMENTE", source="BD TOPO V3"))
                        for i, (g, p) in enumerate(ex["routes"]) if g.intersects(near)])
    add("reseau_ep_public_presume", [(g, dict(p, statut="A_VERIFIER")) for g, p in ex["reseau_plan"] if g.intersects(near)])
    add("contraintes", [
        (zone_recul, dict(id="CT-01", type="zone_sensible_fondations", statut="ESTIME",
                          note="Bande de 2 m autour de la maison : pas de tranchée sans étude G12/G5 (PPR IV-1, sous-sol)")),
        (LineString(res["frontage"]), dict(id="CT-02", type="limite_domaine_public", statut="A_VERIFIER",
                                           note="Limite AC0268 / AC0131 (impasse du Haumont, déclarée publique par le propriétaire ; "
                                                "parcelle cadastrée : vérifier sa rétrocession à la commune) — non bornée")),
        (res["limite_mitoyenne"].buffer(P(par, "distance_min_limite_mitoyenne"), cap_style="flat").intersection(prop),
         dict(id="CT-03", type="limite_mitoyenne", statut="ESTIME",
              note="Limite AC0268 / AC0270 (maison jumelée voisine, mur mitoyen) : aucun ouvrage à moins de %.1f m"
                   % P(par, "distance_min_limite_mitoyenne"))),
        (res["zone_infiltration"], dict(id="CT-04", type="zone_admissible_infiltration", statut="ESTIME",
                                        note="Zone à >= %.0f m de toute construction et >= %.0f m des limites (variante A)"
                                             % (P(par, "distance_min_rejet_bati"), P(par, "distance_min_puisard_limite")))),
    ])
    # points bas / terrain
    T = res["terrain"]
    xs = np.arange(-5, 50, 1.0)
    ys = np.arange(5, 60, 1.0)
    pts_tn = [(Point(x, y), dict(id=f"TN-{int(x)}-{int(y)}", z=round(T.z(x, y), 2), statut="MESURE",
                                 source="MNT LiDAR HD IGN 0,5 m", precision="±0,15 m (plus faible au pied du bâti)"))
              for x in xs[::3] for y in ys[::3] if prop.buffer(6).contains(Point(x, y)) and not h.buffer(0.5).contains(Point(x, y))]
    add("terrain_points_cotes", pts_tn)
    # point bas du jardin (minimum lissé dans la propriété hors bâti)
    cand = [(T.z(x, y), x, y) for x in np.arange(0, 45, 0.5) for y in np.arange(10, 55, 0.5)
            if prop.contains(Point(x, y)) and not h.buffer(1.0).contains(Point(x, y))]
    cand.sort()
    lows = []
    for z, x, y in cand:
        if all(math.hypot(x - a, y - b) > 6 for _, a, b in lows):
            lows.append((z, x, y))
        if len(lows) == 3:
            break
    add("points_bas", [(Point(x, y), dict(id=f"PB-{i + 1}", z=round(z, 2), statut="ESTIME",
                                          note="point bas MNT LiDAR — à confirmer sur site (artefacts possibles près du bâti)"))
                       for i, (z, x, y) in enumerate(lows)])
    # variantes
    for V, d in res["variantes"].items():
        add(f"variante_{V}_noeuds", [(Point(n["x"], n["y"]), {k: v for k, v in n.items() if k not in ("x", "y")}) for n in d["noeuds"]])
        add(f"variante_{V}_troncons", [(LineString(s["geom_local"]),
                                        {k: (", ".join(v) if isinstance(v, list) and k == "controles" else v)
                                         for k, v in s.items() if k not in ("geom_local", "profil_tn")}) for s in d["troncons"]])
    for name, gdf in layers.items():
        gdf.to_file(gpkg, layer=name, driver="GPKG")
        gdf.to_crs(4326).to_file(WEB / f"{name}.geojson", driver="GeoJSON")
    # JSON local pour FreeCAD / plans / web
    S = res["sommets"]
    model = dict(
        genere_le=dt.datetime.now().isoformat(timespec="seconds"), revision=P(par, "revision"),
        transformation=TRANSFORMATION,
        parametres={k: v for k, v in par.items()},
        maison=dict(id="BAT-01", polygone=[list(map(float, c)) for c in h.exterior.coords],
                    sommets={k: list(map(float, v)) for k, v in S.items()}, hauteur_estimee=bt.get("hauteur"),
                    alt_toit_max=bt.get("altitude_maximale_toit"),
                    tn_moyen_pourtour=round(float(np.mean([T.z(*c) for c in np.array(h.buffer(1.5).exterior.coords)])), 2)),
        propriete=[list(map(float, c)) for c in prop.exterior.coords],
        parcelles={k: [list(map(float, c)) for c in gc.exterior.coords]
                   for k, (g, p) in ex["parcelles"].items()
                   for gc in [shapely.box(-25, -15, 70, 70).intersection(g.geoms[0] if hasattr(g, "geoms") else g)]
                   if gc.geom_type == "Polygon" and gc.area > 1},
        maison_voisine=dict(id="BATV-JUM", polygone=[list(map(float, c)) for c in ex["maison_voisine"].exterior.coords],
                            note="maison jumelée voisine (AC0270) — hors projet"),
        batiment_complet=[list(map(float, c)) for c in ex["batiment_complet"].exterior.coords],
        limite_mitoyenne=[list(map(float, c)) for c in res["limite_mitoyenne"].coords],
        zone_infiltration=[list(map(float, c)) for c in _poly(res["zone_infiltration"]).exterior.coords] if not res["zone_infiltration"].is_empty else [],
        trace_reseau_nord=[list(map(float, c)) for c in res["trace_reseau"].coords],
        frontage=res["frontage"], axe_rd56=[list(map(float, c)) for c in shapely.box(-40, -30, 90, 80).intersection(res["axe_avenue"]).coords],
        axe_impasse=[list(map(float, c)) for c in shapely.box(-40, -30, 90, 120).intersection(res["axe"]).coords],
        controles_geom=res["controles_geom"], zone_reprofilage_m2=res["zone_reprofilage_m2"],
        reseau_plan=[[list(map(float, c)) for c in (g.exterior.coords if g.geom_type == "Polygon" else g.geoms[0].exterior.coords)]
                     for g, p in ex["reseau_plan"] if g.intersects(near)],
        points_bas=[dict(id=f"PB-{i + 1}", x=x, y=y, z=round(z, 2)) for i, (z, x, y) in enumerate(lows)],
        variantes=res["variantes"])
    # grille de terrain (MNT LiDAR) pour la maquette 3D : pas 1,5 m, emprise locale [-12, 51] x [-3, 60]
    gx = np.arange(-12, 51.01, 1.5)
    gy = np.arange(-3, 60.01, 1.5)
    model["terrain_grille"] = dict(x=gx.tolist(), y=gy.tolist(), z=[[round(T.z(x, y), 3) for x in gx] for y in gy],
                                   source="MNT LiDAR HD IGN 0,5 m rééchantillonné 1,5 m (NGF-IGN69)",
                                   remarque="sous l'emprise du bâti : valeurs interpolées par l'IGN, non représentatives")
    (PAR / "modele_donnees.json").write_text(json.dumps(model, indent=1, ensure_ascii=False, default=float))
    (WEB / "modele_donnees.json").write_text(json.dumps(model, ensure_ascii=False, default=float))
    # tableaux
    q = quantites(res)
    with open(ETU / "nomenclature.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(q[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(q)
    agg = {}
    for r in q:
        k = (r["variante"], r["poste"], r["unite"], r["domaine"])
        agg[k] = agg.get(k, 0) + (r["quantite"] or 0)
    with open(ETU / "quantitatif.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["variante", "poste", "domaine", "quantite", "unite"])
        for (V, po, u, dom), v in sorted(agg.items()):
            w.writerow([V, po, dom, round(v, 2), u])
    with open(ETU / "calculs_variantes.csv", "w", newline="", encoding="utf-8") as f:
        keys = ["id", "type", "de", "vers", "longueur", "z_amont", "z_aval", "pente", "tn_amont", "tn_aval",
                "profondeur_amont", "profondeur_aval", "couverture_min", "d_ext", "d_int", "capacite_pleine_l_s", "controles", "statut"]
        w = csv.writer(f, delimiter=";")
        w.writerow(["variante"] + keys)
        for V, d in res["variantes"].items():
            for s in d["troncons"]:
                w.writerow([V] + [("; ".join(s[k]) if k == "controles" else s.get(k)) for k in keys])
    (WEB / "nomenclature.json").write_text(json.dumps(q, ensure_ascii=False))
    return res, model, q

# -*- coding: utf-8 -*-
"""Génération de la maquette paramétrique FreeCAD (exécuter avec freecadcmd, FreeCAD 1.1.x).

    freecadcmd 03_freecad/generation/generer_maquette.py            (sortie : 03_freecad/)
    VILLATE_OUT=<dossier> freecadcmd ...                              (copie de test)

Entrée : 03_freecad/parametres/modele_donnees.json (produit par regenerer_donnees.py).
Unités : mm ; repère local X=Est, Y=Nord, Z=altitude NGF-IGN69 (Z0 = 0), origine (E0, N0) Lambert-93.
Chaque objet porte les propriétés ID, Statut, Source. Les diamètres, largeurs de tranchée et diamètres de
regards sont liés par expression au tableur « Parametres » ; les tracés/cotes sont recalculés par la chaîne
de régénération (paramètres -> conception -> FreeCAD) sans intervention manuelle.
"""
import json
import math
import os
import sys

import FreeCAD as App
import Part

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.environ.get("VILLATE_OUT", os.path.join(ROOT, "03_freecad"))
MODEL = os.environ.get("VILLATE_MODEL", os.path.join(ROOT, "03_freecad", "parametres", "modele_donnees.json"))
M = json.load(open(MODEL, encoding="utf-8"))
PAR = M["parametres"]
V3 = App.Vector
mm = 1000.0

COUL = {  # couleurs stables partagées avec plans et application (RGB 0-1)
    "terrain": (0.62, 0.70, 0.52), "maison": (0.85, 0.82, 0.76), "incertain": (0.90, 0.30, 0.30),
    "propriete": (0.95, 0.75, 0.10), "parcelle": (0.6, 0.6, 0.6), "ep_public": (0.20, 0.45, 0.85),
    "contrainte": (0.95, 0.45, 0.10), "drain_perfore": (0.10, 0.65, 0.30), "collecteur_prive": (0.10, 0.40, 0.90),
    "branchement_public": (0.45, 0.20, 0.75), "refoulement": (0.85, 0.15, 0.55), "regard": (0.25, 0.25, 0.25),
    "tranchee": (0.60, 0.45, 0.30), "boite": (0.45, 0.20, 0.75), "fleche": (0.0, 0.0, 0.0),
    "voisin": (0.70, 0.70, 0.70), "infiltration": (0.15, 0.60, 0.60), "mitoyen": (0.80, 0.10, 0.60),
}
EXPORT = []  # (objet, couleur, transparence, groupe, ID)


def props(o, id_, statut, source, extra=None):
    for name, val in (("ID", id_), ("Statut", statut), ("Source", source)):
        o.addProperty("App::PropertyString", name, "Villate", name)
        setattr(o, name, str(val))
    for k, v in (extra or {}).items():
        o.addProperty("App::PropertyString", k, "Villate", k)
        setattr(o, k, str(v))
    return o


def reg(o, coul, transp=0.0, grp=None):
    EXPORT.append((o, coul, transp, grp.Label if grp else "", getattr(o, "ID", o.Label)))
    if grp:
        grp.addObject(o)
    return o


doc = App.newDocument("Drainage_Villate")
doc.Meta = {"Auteur": "conception assistée par IA", "Statut": "AVANT-PROJET — NON EXÉCUTOIRE", "Revision": M["revision"]}
G = {}
for name in ("00_References", "01_Terrain", "02_Maison_Existant", "03_Parcelle", "04_Reseaux_Existants",
             "05_Contraintes", "06_Variante_A", "07_Variante_B", "08_Variante_C", "09_Plans_TechDraw"):
    G[name] = doc.addObject("App::DocumentObjectGroup", "G" + name)
    G[name].Label = name

# ------------------------------------------------------------------ tableur de paramètres
sh = doc.addObject("Spreadsheet::Sheet", "Parametres")
G["00_References"].addObject(sh)
sh.set("A1", "cle"); sh.set("B1", "valeur"); sh.set("C1", "unite"); sh.set("D1", "statut"); sh.set("E1", "source")
row = 2
for k, p in PAR.items():
    v = p["valeur"]
    sh.set(f"A{row}", k)
    if isinstance(v, (int, float)) and v is not None:
        sh.set(f"B{row}", repr(float(v)))
        try:
            sh.setAlias(f"B{row}", k)
        except Exception:
            pass
    else:
        sh.set(f"B{row}", "'" + ("" if v is None else str(v)))
    sh.set(f"C{row}", "'" + p["unite"]); sh.set(f"D{row}", "'" + p["statut"]); sh.set(f"E{row}", "'" + p["source"][:120])
    row += 1
T = M["transformation"]
sh.set(f"A{row + 1}", "'transformation"); sh.set(f"B{row + 1}", "'" + T["directe"])
sh.set(f"A{row + 2}", "'origine_L93"); sh.set(f"B{row + 2}", "'E0=%.2f N0=%.2f (EPSG:2154), Z NGF-IGN69" % tuple(T["origine_locale_l93_m"]))
doc.recompute()

# ------------------------------------------------------------------ références
o = doc.addObject("Part::Feature", "Origine_locale")
o.Shape = Part.makeSphere(150, V3(0, 0, 168000))
props(o, "REF-ORIG", "DOCUMENTE", "référentiel local (villate/referentiel.py)", {"L93": "E0=%.2f N0=%.2f" % tuple(T["origine_locale_l93_m"])})
reg(o, COUL["fleche"], 0, G["00_References"])
nord = Part.makeCone(600, 0, 2500, V3(-6000, 55000, 168500), V3(0, 1, 0))
o = doc.addObject("Part::Feature", "Fleche_Nord")
o.Shape = nord
props(o, "REF-NORD", "DOCUMENTE", "Nord Lambert-93 (grille) ; convergence des méridiens ~ -1,1°")
reg(o, COUL["fleche"], 0, G["00_References"])

# ------------------------------------------------------------------ terrain
tg = M["terrain_grille"]
xs, ys, zs = tg["x"], tg["y"], tg["z"]
faces = []
for j in range(len(ys) - 1):
    for i in range(len(xs) - 1):
        p = [V3(xs[i] * mm, ys[j] * mm, zs[j][i] * mm), V3(xs[i + 1] * mm, ys[j] * mm, zs[j][i + 1] * mm),
             V3(xs[i + 1] * mm, ys[j + 1] * mm, zs[j + 1][i + 1] * mm), V3(xs[i] * mm, ys[j + 1] * mm, zs[j + 1][i] * mm)]
        faces.append(Part.Face(Part.makePolygon([p[0], p[1], p[2], p[0]])))
        faces.append(Part.Face(Part.makePolygon([p[0], p[2], p[3], p[0]])))
o = doc.addObject("Part::Feature", "Terrain_MNT_LiDAR")
o.Shape = Part.makeShell(faces)
props(o, "TN-MNT", "MESURE (IGN) — ±0,15 m ; interpolé sous le bâti", tg["source"])
reg(o, COUL["terrain"], 35, G["01_Terrain"])

# ------------------------------------------------------------------ maison
mz = M["maison"]
tn_m = mz["tn_moyen_pourtour"]
hauteur = float(mz.get("hauteur_estimee") or 3.0)
poly = [V3(x * mm, y * mm, tn_m * mm) for x, y in mz["polygone"]]
fbase = Part.Face(Part.makePolygon(poly))
o = doc.addObject("Part::Feature", "BAT01_Volume_simplifie")
o.Shape = fbase.extrude(V3(0, 0, hauteur * mm))
props(o, "BAT-01", "DOCUMENTE (emprise PCI) / ESTIME (hauteur BD TOPO %.1f m, toiture non modélisée)" % hauteur,
      "PCI Express + BD TOPO V3", {"SousSol": "OUI — profondeur INCONNUE", "Fondations": "INCONNUES — non mesurées"})
reg(o, COUL["maison"], 20, G["02_Maison_Existant"])
# enveloppe d'incertitude du sous-sol : volume volontairement « non réaliste », marqué non mesuré
o = doc.addObject("Part::Feature", "BAT01_SousSol_ENVELOPPE_NON_RENSEIGNEE")
o.Shape = Part.Face(Part.makePolygon([V3(x * mm, y * mm, (tn_m - 3.0) * mm) for x, y in mz["polygone"]])).extrude(V3(0, 0, 3.0 * mm))
props(o, "BAT-01-SS", "NON MESURÉ — enveloppe d'incertitude 0 à 3 m sous TN (pas une géométrie de sous-sol)",
      "déclaration propriétaire 20/12/2026 (sous-sol), profondeur inconnue")
reg(o, COUL["incertain"], 80, G["02_Maison_Existant"])
# maison jumelée voisine (AC0270) — contexte, hors projet
mv = M["maison_voisine"]
o = doc.addObject("Part::Feature", "BATV_JUM_Maison_voisine_AC0270")
o.Shape = Part.Face(Part.makePolygon([V3(x * mm, y * mm, tn_m * mm) for x, y in mv["polygone"]])).extrude(V3(0, 0, hauteur * mm))
props(o, "BATV-JUM", "DOCUMENTE (emprise PCI) — HORS PROJET", "PCI Express (partie AC0270 du bâtiment jumelé)",
      {"Note": "maison voisine ; mur mitoyen sur la limite AC0268/AC0270"})
reg(o, COUL["voisin"], 40, G["02_Maison_Existant"])

# ------------------------------------------------------------------ parcelle / propriété


def wire(coords, z):
    return Part.makePolygon([V3(x * mm, y * mm, z * mm) for x, y in coords])


o = doc.addObject("Part::Feature", "Propriete_AC0268")
o.Shape = wire(M["propriete"], tn_m + 0.05)
props(o, "PROP-1", "DOCUMENTE (déclaration du propriétaire 20/12/2026 : terrain = AC0268)", "PCI Express — limites indicatives non bornées")
reg(o, COUL["propriete"], 0, G["03_Parcelle"])
for k, c in M["parcelles"].items():
    o = doc.addObject("Part::Feature", "Parcelle_" + k)
    o.Shape = wire(c, tn_m)
    props(o, k, "DOCUMENTE", "PCI Express IGN")
    reg(o, COUL["parcelle"], 0, G["03_Parcelle"])

# ------------------------------------------------------------------ réseaux existants
for i, c in enumerate(M["reseau_plan"]):
    try:
        f = Part.Face(wire(c, 168.30))
    except Exception:
        continue
    o = doc.addObject("Part::Feature", f"EP_public_presume_emprise_{i:02d}")
    o.Shape = f
    props(o, f"EP-PUB-PLAN-{i:02d}", "A_VERIFIER — tracé schématique PLU 2018, ±5 m, profondeur INCONNUE",
          "Annexe sanitaire pluviale PLU Villate p.1, recalée (RMSE 0,58 m sur bâti)")
    reg(o, COUL["ep_public"], 60, G["04_Reseaux_Existants"])
o = doc.addObject("Part::Feature", "Axe_RD56_Avenue_des_Platanes")
o.Shape = Part.makePolygon([V3(x * mm, y * mm, 168.35 * mm) for x, y in M["axe_rd56"]])
props(o, "VOI-RD56", "DOCUMENTE", "BD TOPO V3 (axe, précision métrique) — contexte, pas d'exutoire en V2")
reg(o, COUL["fleche"], 0, G["04_Reseaux_Existants"])
o = doc.addObject("Part::Feature", "Axe_VOI18_Impasse_du_Haumont")
o.Shape = Part.makePolygon([V3(x * mm, y * mm, 168.30 * mm) for x, y in M["axe_impasse"]])
props(o, "VOI-18", "DOCUMENTE", "BD TOPO V3 (axe, précision métrique) ; AC0131 déclarée domaine public (à vérifier)")
reg(o, COUL["fleche"], 0, G["04_Reseaux_Existants"])
o = doc.addObject("Part::Feature", "EP_public_presume_trace_impasse_du_Haumont")
o.Shape = Part.makePolygon([V3(x * mm, y * mm, 168.28 * mm) for x, y in M["trace_reseau_nord"]])
props(o, "EP-PUB-NORD", "A_VERIFIER — tracé présumé (centres des tirets du plan PLU 2018), ±5 m, cote INCONNUE",
      "Annexe sanitaire pluviale PLU Villate p.1, recalée")
reg(o, COUL["ep_public"], 0, G["04_Reseaux_Existants"])

# ------------------------------------------------------------------ contraintes
hp = Part.Face(Part.makePolygon([V3(x * mm, y * mm, (tn_m + 0.02) * mm) for x, y in mz["polygone"]]))
rec = PAR["recul_drain_facade"]["valeur"] * mm
zone = hp.makeOffset2D(rec, 2, False, False, False).cut(hp)
o = doc.addObject("Part::Feature", "CT01_Zone_sensible_fondations_2m")
o.Shape = zone
props(o, "CT-01", "ESTIME", "PPR B2 titre IV art. IV-1 (étude si encastrement modifié) ; sous-sol",
      {"Note": "pas de tranchée dans cette bande sans étude G12/G5"})
reg(o, COUL["contrainte"], 70, G["05_Contraintes"])
d_mit = PAR["distance_min_limite_mitoyenne"]["valeur"]
fprop = Part.Face(wire(M["propriete"], tn_m + 0.03))
bande = Part.makePolygon([V3(x * mm, y * mm, (tn_m + 0.03) * mm) for x, y in M["limite_mitoyenne"]])
bande = Part.Wire(bande.Edges).makeOffset2D(d_mit * mm, 0, True, False, False).common(fprop)
o = doc.addObject("Part::Feature", "CT03_Bande_limite_mitoyenne_AC0270")
o.Shape = bande
props(o, "CT-03", "ESTIME", "choix de conception (distance_min_limite_mitoyenne)",
      {"Note": "aucun ouvrage à moins de %.1f m de la limite AC0270 (maison jumelée voisine, mur mitoyen)" % d_mit})
reg(o, COUL["mitoyen"], 60, G["05_Contraintes"])
if M.get("zone_infiltration"):
    o = doc.addObject("Part::Feature", "CT04_Zone_admissible_infiltration")
    o.Shape = Part.Face(wire(M["zone_infiltration"], tn_m + 0.04))
    props(o, "CT-04", "ESTIME", "REF-PPR-II-2-2-2a (5 m des constructions) + 3 m des limites (hypothèse)",
          {"Note": "emplacement possible du puisard d'infiltration (variante A), sous réserve d'essai de perméabilité"})
    reg(o, COUL["infiltration"], 70, G["05_Contraintes"])


# ------------------------------------------------------------------ variantes
def cylindre(label, p0, p1, rayon_expr, rayon_val, id_, statut, source, extra, grp, coul):
    v = p1.sub(p0)
    c = doc.addObject("Part::Cylinder", label)
    c.Radius = rayon_val
    c.Height = v.Length
    rot = App.Rotation(V3(0, 0, 1), v)
    c.Placement = App.Placement(p0, rot)
    if rayon_expr:
        c.setExpression("Radius", rayon_expr)
    props(c, id_, statut, source, extra)
    return reg(c, coul, 0, grp)


for V, gname in (("A", "06_Variante_A"), ("B", "07_Variante_B"), ("C", "08_Variante_C")):
    grp = G[gname]
    d = M["variantes"][V]
    nd = {n["id"]: n for n in d["noeuds"]}
    for s in d["troncons"]:
        a, b = nd[s["de"]], nd[s["vers"]]
        r = s["d_ext"] / 2 * mm
        p0 = V3(a["x"] * mm, a["y"] * mm, s["z_amont"] * mm + r)
        p1 = V3(b["x"] * mm, b["y"] * mm, s["z_aval"] * mm + r)
        key = {"drain_perfore": "diam_drain_ext", "collecteur_prive": "diam_collecteur_ext",
               "branchement_public": "diam_branchement_public_ext"}.get(s["type"])
        expr = f"Parametres.{key} * 1000 / 2" if key else None
        cylindre(s["id"].replace("-", "_").replace(".", "_"), p0, p1, expr, r, s["id"], s["statut"],
                 "conception paramétrique (villate/conception.py)",
                 {"Type": s["type"], "Materiau": s["materiau"], "Longueur_m": "%.2f" % s["longueur"],
                  "Pente": "" if s["pente"] is None else "%.4f" % s["pente"],
                  "FilEau_amont_aval": "%.3f / %.3f" % (s["z_amont"], s["z_aval"]),
                  "Controles": "; ".join(s["controles"])}, grp, COUL[s["type"]])
        # tranchée (volume de fouille), largeur liée au tableur
        L = math.hypot(b["x"] - a["x"], b["y"] - a["y"]) * mm
        ang = math.degrees(math.atan2(b["y"] - a["y"], b["x"] - a["x"]))
        z_bas = min(s["z_amont"], s["z_aval"]) - PAR["lit_pose"]["valeur"]
        z_haut = max(a["tn"], b["tn"])
        bx = doc.addObject("Part::Box", "Tranchee_" + s["id"].replace("-", "_").replace(".", "_"))
        bx.Length = L
        bx.Width = PAR["largeur_tranchee"]["valeur"] * mm
        bx.setExpression("Width", "Parametres.largeur_tranchee * 1000")
        bx.Height = (z_haut - z_bas) * mm
        bx.setExpression(".Placement.Base.y", None) if False else None
        rot = App.Rotation(V3(0, 0, 1), ang)
        off = rot.multVec(V3(0, -bx.Width.Value / 2, 0))
        bx.Placement = App.Placement(V3(a["x"] * mm, a["y"] * mm, z_bas * mm).add(off), rot)
        props(bx, "TR-" + s["id"], "PROJETE — enveloppe de fouille (fond plat au point bas)",
              "largeur = Parametres.largeur_tranchee")
        reg(bx, COUL["tranchee"], 75, grp)
        # flèche de sens d'écoulement à mi-tronçon
        mid = p0.add(p1).multiply(0.5).add(V3(0, 0, 400))
        dirv = p1.sub(p0)
        dirv.z = 0
        dirv.normalize()
        o = doc.addObject("Part::Feature", "Sens_" + s["id"].replace("-", "_").replace(".", "_"))
        o.Shape = Part.makeCone(150, 0, 500, mid, dirv)
        props(o, "FL-" + s["id"], "PROJETE", "sens d'écoulement")
        reg(o, COUL["fleche"], 0, grp)
    for n in d["noeuds"]:
        if n["type"].startswith("raccordement"):
            o = doc.addObject("Part::Feature", n["id"].replace("-", "_") + "_presume")
            o.Shape = Part.makeSphere(250, V3(n["x"] * mm, n["y"] * mm, n["fe_arrivee_branchement"] * mm))
            props(o, n["id"], n["statut"], "position présumée ±5 m ; cote INCONNUE", {"Note": n.get("note", "")})
            reg(o, COUL["incertain"], 30, grp)
            continue
        dia = n.get("diametre", 0.315)
        fond = n.get("fond_puisard", n.get("fond_decantation", (n.get("fe_sortie") or n.get("fe_entree", n["tn"])) - 0.05))
        c = doc.addObject("Part::Cylinder", n["id"].replace("-", "_"))
        c.Radius = dia / 2 * mm
        if n["type"] == "puisard_infiltration":
            c.setExpression("Radius", "Parametres.diam_puisard_infiltration * 1000 / 2")
        elif n["type"] not in ("boite_branchement_public", "puisard_relevage"):
            c.setExpression("Radius", "Parametres.diam_regard * 1000 / 2")
        c.Height = (n["tn"] - fond) * mm
        c.Placement = App.Placement(V3(n["x"] * mm, n["y"] * mm, fond * mm), App.Rotation())
        props(c, n["id"], n["statut"], "conception paramétrique",
              {"Type": n["type"], "TN": "%.3f (LiDAR ±0,15)" % n["tn"],
               "FilEau_entree_sortie": "%s / %s" % (n.get("fe_entree"), n.get("fe_sortie"))})
        reg(c, COUL["boite"] if n["type"] == "boite_branchement_public" else COUL["infiltration"]
            if n["type"] == "puisard_infiltration" else COUL["regard"], 10, grp)

doc.recompute()

# ------------------------------------------------------------------ contrôles
bad = [o.Label for o in doc.Objects if hasattr(o, "Shape") and o.TypeId != "Spreadsheet::Sheet"
       and not o.Shape.isNull() and not o.Shape.isValid()]
errs = [o.Label for o in doc.Objects if "Invalid" in o.State or "Error" in o.State]
rapport = {"objets": len(doc.Objects), "geometries_invalides": bad, "objets_en_erreur": errs}
# collisions tronçon / bâti
bat = doc.getObject("BAT01_Volume_simplifie").Shape
ss = doc.getObject("BAT01_SousSol_ENVELOPPE_NON_RENSEIGNEE").Shape
voisin = doc.getObject("BATV_JUM_Maison_voisine_AC0270").Shape
coll = []
for o, *_ in EXPORT:
    if o.TypeId == "Part::Cylinder" and getattr(o, "Type", "") in ("drain_perfore", "collecteur_prive", "refoulement", "branchement_public"):
        if o.Shape.common(bat).Volume > 1 or o.Shape.common(ss).Volume > 1 or o.Shape.common(voisin).Volume > 1:
            coll.append(o.ID)
rapport["collisions_reseau_bati_ou_enveloppe_sous_sol"] = coll

# ------------------------------------------------------------------ TechDraw : une vue en plan par variante
try:
    import TechDraw
    tpl_path = os.path.join(App.getResourceDir(), "Mod", "TechDraw", "Templates", "ISO", "A3_Landscape_blank.svg")
    for V, gname in (("A", "06_Variante_A"), ("B", "07_Variante_B"), ("C", "08_Variante_C")):
        page = doc.addObject("TechDraw::DrawPage", f"P03_{V}_TechDraw")
        tpl = doc.addObject("TechDraw::DrawSVGTemplate", f"Cartouche_{V}")
        tpl.Template = tpl_path
        page.Template = tpl
        src = [o for o in G[gname].Group if o.TypeId == "Part::Cylinder"] + [doc.getObject("BAT01_Volume_simplifie"),
                                                                              doc.getObject("Propriete_AC0268")]
        vw = doc.addObject("TechDraw::DrawViewPart", f"Vue_plan_{V}")
        page.addView(vw)
        vw.Source = src
        vw.Direction = V3(0, 0, 1)
        vw.XDirection = V3(1, 0, 0)
        vw.ScaleType = "Custom"
        vw.Scale = 1.0 / 200
        vw.X, vw.Y = 200, 150
        G["09_Plans_TechDraw"].addObject(page)
        G["09_Plans_TechDraw"].addObject(tpl)
        G["09_Plans_TechDraw"].addObject(vw)
    doc.recompute()
    os.makedirs(os.path.join(OUT, "exports"), exist_ok=True)
    for V in "ABC":
        TechDraw.writeDXFPage(doc.getObject(f"P03_{V}_TechDraw"), os.path.join(OUT, "exports", f"P03_{V}_TechDraw_vue_plan.dxf"))
    rapport["techdraw"] = "3 pages (vue en plan 1:200) ; DXF exportés ; PDF/SVG TechDraw nécessitent l'interface graphique"
except Exception as e:  # noqa: BLE001
    rapport["techdraw"] = "échec : %s" % e

# ------------------------------------------------------------------ sauvegarde et exports
os.makedirs(os.path.join(OUT, "exports"), exist_ok=True)
fc = os.path.join(OUT, "Drainage_Villate.FCStd")
doc.saveAs(fc)
solids = [o for o, *_ in EXPORT if o.Shape.Solids]
import Import  # noqa: E402

Import.export(solids, os.path.join(OUT, "exports", "Drainage_Villate.step"))
# maillages par objet (pour GLB avec noms/ID/couleurs, conversion documentée dans convertir_glb.py)
meshes = []
for o, coul, transp, grp, id_ in EXPORT:
    shp = o.Shape
    if shp.isNull():
        continue
    if shp.Faces:
        v, f = shp.tessellate(30.0 if "Terrain" not in o.Label else 200.0)
        if not f:
            continue
        meshes.append(dict(nom=o.Label, id=id_, groupe=grp, couleur=coul, transparence=transp,
                           statut=getattr(o, "Statut", ""), type=getattr(o, "Type", ""),
                           v=[[round(p.x / mm, 4), round(p.y / mm, 4), round(p.z / mm, 4)] for p in v], f=[list(t) for t in f]))
    elif shp.Edges:
        pts = [[round(p.x / mm, 4), round(p.y / mm, 4), round(p.z / mm, 4)] for e in shp.Edges for p in e.discretize(2)]
        meshes.append(dict(nom=o.Label, id=id_, groupe=grp, couleur=coul, transparence=transp,
                           statut=getattr(o, "Statut", ""), lignes=pts))
json.dump(dict(revision=M["revision"], unite="m (repère local, Z NGF)", objets=meshes),
          open(os.path.join(OUT, "exports", "maillages_objets.json"), "w"))
rapport["fichier"] = fc
rapport["revision"] = M["revision"]
json.dump(rapport, open(os.path.join(OUT, "exports", "rapport_generation.json"), "w"), indent=1, ensure_ascii=False)
print("RAPPORT", json.dumps(rapport, ensure_ascii=False))

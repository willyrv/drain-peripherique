#!/usr/bin/env python3
"""Recalage du plan pluvial (annexe sanitaire PLU 2018/2022, raster A3 300 dpi) sur le bâti cadastral PCI.

Méthode (documentée dans 02_sig_photogrammetrie/rapports/recalage_plan_pluvial.md) :
 1. Extraction du raster d'origine du PDF (non modifié).
 2. Masque « bâti » du plan (aplats orange) et masque du bâti PCI Express rasterisé au même pas.
 3. Recherche grossière échelle/translation (corrélation de masques), puis affinage ECC (modèle
    similitude/affine). Contrôle : résidus sur des centroïdes de bâtiments appariés (points de contrôle
    indépendants de l'ECC, mesurés automatiquement).
 4. Extraction des pixels bleus (réseau busé pointillé / canalisation continue), squelettisation,
    vectorisation, transformation en Lambert-93. La couche est INDICATIVE (trait de 1,9 pt ≈ 4 m
    au sol, schéma non récolé) : incertitude affichée ±5 m minimum.
"""
import json
import pathlib
import sys

import cv2
import numpy as np
import pymupdf
import rasterio
import requests
import shapely
from rasterio import features
from rasterio.transform import from_origin
from shapely.geometry import LineString, mapping, shape

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "02_sig_photogrammetrie" / "scripts"))
from referentiel import BAN_E, BAN_N, l93_to_wgs, wgs_to_l93  # noqa: E402

SRC = ROOT / "01_donnees_sources" / "documents" / "PLU_Villate_Annexe_pluviale_et_plan.pdf"
RAW = ROOT / "01_donnees_sources" / "donnees_sig_brutes"
OUTR = ROOT / "02_sig_photogrammetrie" / "rasters"
OUTV = ROOT / "02_sig_photogrammetrie" / "vecteurs"
OUTT = ROOT / "02_sig_photogrammetrie" / "transformations"
OUTP = ROOT / "02_sig_photogrammetrie" / "rapports"
for d in (OUTR, OUTV, OUTT, OUTP):
    d.mkdir(parents=True, exist_ok=True)

GUESS_U, GUESS_V = 766, 2816  # position approchée de l'adresse sur le plan (px), repérée à la main
RES = 0.5  # m/pixel de la grille de travail Lambert-93
HALF = 450  # demi-emprise (m) autour de l'adresse


def l93(g):
    return shapely.transform(g, lambda c: np.array(wgs_to_l93(c[:, 0], c[:, 1])).T)


def pci_buildings():
    p = RAW / "pci_batiment_contexte.geojson"
    if not p.exists():
        lo0, la0 = l93_to_wgs(BAN_E - HALF, BAN_N - HALF)
        lo1, la1 = l93_to_wgs(BAN_E + HALF, BAN_N + HALF)
        r = requests.get("https://data.geopf.fr/wfs/ows", params=dict(
            SERVICE="WFS", VERSION="2.0.0", REQUEST="GetFeature",
            TYPENAMES="CADASTRALPARCELS.PARCELLAIRE_EXPRESS:batiment",
            BBOX=f"{la0},{lo0},{la1},{lo1},urn:ogc:def:crs:EPSG::4326",
            OUTPUTFORMAT="application/json", COUNT=5000), timeout=180)
        r.raise_for_status()
        p.write_text(r.text)
    return [l93(shape(f["geometry"])) for f in json.loads(p.read_text())["features"]]


def main():
    doc = pymupdf.open(SRC)
    xref = doc[0].get_images(full=True)[0][0]
    img_path = OUTR / "annexe_pluviale_p1_raster_original.jpg"
    img_path.write_bytes(doc.extract_image(xref)["image"])
    A = cv2.imread(str(img_path))
    hsv = cv2.cvtColor(A, cv2.COLOR_BGR2HSV)
    # aplats orange du bâti (teinte ~10-20, saturation moyenne)
    bat = cv2.inRange(hsv, (5, 60, 150), (22, 200, 255))
    bat = cv2.morphologyEx(bat, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    # bleu réseau (72,123,182 RGB)
    b, g, r = [A[..., i].astype(int) for i in range(3)]
    blue = ((np.abs(r - 72) < 40) & (np.abs(g - 123) < 40) & (np.abs(b - 182) < 40) & (b - r > 70)).astype(np.uint8) * 255

    # Grille de travail L93
    x0, y1 = BAN_E - HALF, BAN_N + HALF
    W = H = int(2 * HALF / RES)
    tr = from_origin(x0, y1, RES, RES)
    blds = pci_buildings()
    ref = features.rasterize([(g, 255) for g in blds], out_shape=(H, W), transform=tr, dtype="uint8")

    # 1) Recherche grossière : le plan (extrait ~300 m autour de la position approchée de l'adresse)
    #    sert de gabarit cherché dans le bâti PCI (tous les bâtiments du plan 2018 existent au PCI ;
    #    l'inverse est faux à cause des lotissements récents).
    u0, v0, half_px = GUESS_U, GUESS_V, 300
    tpl_full = bat[v0 - half_px:v0 + half_px, u0 - half_px:u0 + half_px]
    sref = cv2.GaussianBlur(ref, (0, 0), 2)
    best = None
    for k in np.arange(0.96, 1.08, 0.005):  # px grille par px plan (théorique 0,508/0,5 = 1,016)
        tpl = cv2.GaussianBlur(cv2.resize(tpl_full, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), (0, 0), 2)
        res = cv2.matchTemplate(sref, tpl, cv2.TM_CCORR_NORMED)
        _, mv, _, ml = cv2.minMaxLoc(res)
        if best is None or mv > best[0]:
            best = (mv, k, ml)
    mv, k, (cx, cy) = best
    print(f"grossier : score={mv:.3f} k={k:.3f} position grille=({cx},{cy})")
    # grille -> plan : u = (col - cx)/k + u0-half ; v = (row - cy)/k + v0-half
    warp = np.array([[1 / k, 0, u0 - half_px - cx / k], [0, 1 / k, v0 - half_px - cy / k]], dtype=np.float64)

    def to_grid(M, im):
        return cv2.warpAffine(im, M.astype(np.float32), (W, H), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP)

    # 2) Affinage ICP sur centroïdes (plan -> PCI), modèle affine, estimation robuste RANSAC
    pci_c = np.array([(g.centroid.x, g.centroid.y) for g in blds if 10 < g.area < 1500])
    n, lab, stats, cent = cv2.connectedComponentsWithStats((bat > 127).astype(np.uint8))
    keep = [i for i in range(1, n) if 30 < stats[i, 4] < 6000]
    plan_uv = cent[keep]
    Minv = lambda M: cv2.invertAffineTransform(M.astype(np.float64))
    for it in range(15):
        G = Minv(warp)  # plan px -> grille px
        gpx = plan_uv @ G[:, :2].T + G[:, 2]
        en = np.array([tr * (c[0], c[1]) for c in gpx])
        inside = (np.abs(en[:, 0] - BAN_E) < 350) & (np.abs(en[:, 1] - BAN_N) < 350)
        d = np.hypot(en[inside, None, 0] - pci_c[None, :, 0], en[inside, None, 1] - pci_c[None, :, 1])
        j = d.argmin(1)
        ok = d[np.arange(len(j)), j] < (8.0 if it < 5 else 4.0)
        src = plan_uv[inside][ok].astype(np.float32)
        tgt = np.array([~tr * tuple(pci_c[jj]) for jj in j[ok]], dtype=np.float32)
        A2, inl = cv2.estimateAffine2D(src, tgt, method=cv2.RANSAC, ransacReprojThreshold=6)
        warp = Minv(A2)
    cc = float(ok.mean())
    print("ICP : appariés", int(ok.sum()), "inliers", int(inl.sum()), "\n", warp)

    # 3) Contrôle : centroïdes de bâtiments plan vs PCI (appariement plus proche voisin < 3 m)
    batg = to_grid(warp, bat)
    n, lab, stats, cent = cv2.connectedComponentsWithStats((batg > 127).astype(np.uint8))
    plan_c = [(tr * (c[0], c[1])) for i, c in enumerate(cent) if i > 0 and 40 < stats[i, 4] < 4000]
    pci_c = np.array([(g.centroid.x, g.centroid.y) for g in blds if 10 < g.area < 1000])
    res_pts = []
    for (e, nn) in plan_c:
        d = np.hypot(pci_c[:, 0] - e, pci_c[:, 1] - nn)
        k = d.argmin()
        if d[k] < 3.0:
            res_pts.append((e, nn, pci_c[k, 0], pci_c[k, 1], d[k]))
    res_pts = np.array(res_pts)
    dx = res_pts[:, 0] - res_pts[:, 2]
    dy = res_pts[:, 1] - res_pts[:, 3]
    stats_q = dict(nb_points=int(len(res_pts)), rmse_x_m=float(np.sqrt((dx ** 2).mean())),
                   rmse_y_m=float(np.sqrt((dy ** 2).mean())),
                   rmse_plani_m=float(np.sqrt((dx ** 2 + dy ** 2).mean())),
                   mediane_m=float(np.median(res_pts[:, 4])), max_m=float(res_pts[:, 4].max()),
                   remarque=("Centroïdes de bâtiments dessinés sur le plan vs PCI Express, appariés à < 3 m "
                             "(seuil qui tronque les grandes erreurs ; contrôle de cohérence, pas une "
                             "validation indépendante du tracé réseau)."))
    print(stats_q)

    # 4) Réseau : bleu -> grille -> squelette -> polylignes
    blueg = to_grid(warp, blue)
    blueg = cv2.morphologyEx((blueg > 100).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    lines = []
    cnts, _ = cv2.findContours(blueg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for c in cnts:
        if cv2.contourArea(c) < 30:
            continue
        poly = shapely.Polygon([tr * (p[0][0] + .5, p[0][1] + .5) for p in c]).buffer(0)
        lines.append(poly)
    zone = shapely.unary_union(lines)
    # GeoTIFF du plan recalé (grille L93) pour la carte
    rgb = np.stack([to_grid(warp, A[..., i]) for i in (2, 1, 0)])
    with rasterio.open(OUTR / "annexe_pluviale_recalee_l93.tif", "w", driver="GTiff", width=W, height=H,
                       count=3, dtype="uint8", crs="EPSG:2154", transform=tr, compress="deflate") as dst:
        dst.write(rgb)
    gj = {"type": "FeatureCollection", "crs_note": "EPSG:2154", "features": [
        {"type": "Feature", "geometry": mapping(g), "properties": {
            "id": f"EP-PUB-PLAN-{i:02d}", "type": "emprise_trace_reseau_pluvial_plan_PLU",
            "statut": "PRÉSUMÉ — tracé schématique numérisé, non récolé",
            "source": "Annexe sanitaire pluviale PLU Villate (données 2018), p.1",
            "incertitude_plani_m": 5.0, "profondeur": "inconnue", "diametre": "inconnu"}}
        for i, g in enumerate(getattr(zone, "geoms", [zone]))]}
    (OUTV / "reseau_pluvial_plan_PLU_emprise_l93.geojson").write_text(json.dumps(gj))
    (OUTT / "transformation_plan_pluvial.json").write_text(json.dumps({
        "source": str(SRC.name), "raster": img_path.name,
        "modele": "affine, ICP sur centroïdes de bâtiments + RANSAC, initialisé par corrélation de masques bâti",
        "grille_l93": {"origine_haut_gauche": [x0, y1], "pas_m": RES, "largeur": W, "hauteur": H},
        "warp_grille_vers_plan_px": warp.tolist(), "taux_appariement_derniere_iteration": cc,
        "controle": stats_q}, indent=2, ensure_ascii=False))
    np.savetxt(ROOT / "02_sig_photogrammetrie" / "points_controle" / "plan_pluvial_residus_batiments.csv",
               res_pts, delimiter=";", header="E_plan;N_plan;E_pci;N_pci;ecart_m", comments="", fmt="%.3f")


if __name__ == "__main__":
    main()

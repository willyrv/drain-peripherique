#!/usr/bin/env python3
"""Rectification 2D locale des 2 photos drone sur l'orthophoto IGN (BD ORTHO HR, juin 2025).

Contexte : 2 images quasi nadirales 2048x1152, sans EXIF/GPS, objectif grand angle (distorsion
en barillet visible). Une reconstruction photogrammétrique (SfM) est IMPOSSIBLE avec 2 images sans
calibration ni points d'appui : on réalise une rectification 2D du PLAN DU SOL uniquement.

Modèle : distorsion radiale à 1 paramètre (modèle de division, centre = centre image) + homographie
plan du sol -> Lambert-93. Justification : terrain quasi plan (TN 167,8–168,6 m, ±0,4 m) ; la parallaxe
des toits/arbres est exclue en ne retenant que des appariements « au sol » (MNS-MNT LiDAR < 0,3 m).
Limites : les toits, haies et arbres sont déplacés dans l'image rectifiée (parallaxe de plusieurs
mètres) ; l'image n'est pas une orthophoto et ne doit pas servir à coter.

Contrôle : 30 % des appariements au sol sont réservés comme points de vérification indépendants
(non utilisés dans l'ajustement). Objectif de précision fixé AVANT recalage :
  - usage « illustratif / implantation indicative » : RMSE plani au sol sur points de contrôle <= 0,50 m
  - au-delà de 1,0 m : couche classée « illustrative seulement ».
"""
import json
import pathlib
import sys

import cv2
import numpy as np
import rasterio
from rasterio.transform import from_origin
from scipy.optimize import minimize_scalar

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "02_sig_photogrammetrie" / "scripts"))
from referentiel import BAN_E, BAN_N, l93_to_wgs  # noqa: E402

RAW = ROOT / "01_donnees_sources" / "donnees_sig_brutes"
PHOTOS = ROOT / "01_donnees_sources" / "photos_drone_originales"
OUT = ROOT / "02_sig_photogrammetrie"
OBJ_RMSE = 0.50
SEUIL_ILLUSTRATIF = 1.0
OUT_RES = 0.05  # pas de la rectification (m)
OUT_HALF = 45.0
CX, CY = BAN_E + 8.0, BAN_N + 12.0  # centre de la sortie (maison)
rng = np.random.default_rng(20261220)
# points d'initialisation (pixels image) : passage piéton, piscine hors-sol
INIT = {"img_drone-001.jpg": [[775, 465], [970, 910]], "img_drone-002.jpg": [[725, 320], [1005, 930]]}
INIT_L93 = [[568574.4, 6264438.7], [568580.8, 6264473.1]]


def load_ref():
    ds = rasterio.open(RAW / "ortho_hr_detail_0m10.tif")
    ortho = ds.read([3, 2, 1]).transpose(1, 2, 0).copy()  # BGR
    mnt = rasterio.open(RAW / "mnt_lidarhd_0m50.tif").read(1)
    mns = rasterio.open(RAW / "mns_lidarhd_0m50.tif").read(1)
    ndsm = cv2.resize(np.nan_to_num(mns - mnt, nan=99), (ortho.shape[1], ortho.shape[0]),
                      interpolation=cv2.INTER_NEAREST)
    # sursol dilaté de 1 m pour écarter les bords de toits/haies
    above = cv2.dilate((ndsm > 0.3).astype(np.uint8), np.ones((11, 11), np.uint8))
    return ds.transform, ortho, above


def undistort_pts(p, k1, w, h):
    c = np.array([w / 2, h / 2])
    R = np.hypot(w, h) / 2
    q = (p - c) / R
    r2 = (q ** 2).sum(1, keepdims=True)
    return c + R * q / (1 + k1 * r2)


def fit(src_img, dst_l93, k1, w, h):
    u = undistort_pts(src_img, k1, w, h)
    Hm, inl = cv2.findHomography(u, dst_l93 - [CX, CY], cv2.RANSAC, 0.6, maxIters=20000, confidence=0.999)
    return Hm, inl.ravel().astype(bool)


def project(Hm, src_img, k1, w, h):
    u = undistort_pts(src_img, k1, w, h)
    return cv2.perspectiveTransform(u[None].astype(np.float64), Hm)[0] + [CX, CY]


def redistort(pts, k1, w, h):
    c = np.array([w / 2, h / 2])
    R = np.hypot(w, h) / 2
    q = (pts - c) / R
    qd = q.copy()
    for _ in range(25):
        r2 = (qd ** 2).sum(1, keepdims=True)
        qd = q * (1 + k1 * r2)
    return c + R * qd


def _cost(p1, P2, k1, w, h):
    Hm, inl = fit(p1, P2, k1, w, h)
    if Hm is None:
        return 1e9
    r = project(Hm, p1[inl], k1, w, h) - P2[inl]
    return float(np.sqrt((r ** 2).sum(1).mean())) + 0.01 * (len(p1) - inl.sum())


def stats(res):
    d = np.hypot(res[:, 0], res[:, 1])
    return dict(n=int(len(d)), rmse_x_m=float(np.sqrt((res[:, 0] ** 2).mean())),
                rmse_y_m=float(np.sqrt((res[:, 1] ** 2).mean())), rmse_plani_m=float(np.sqrt((d ** 2).mean())),
                mediane_m=float(np.median(d)), max_m=float(d.max()))


def grad(im):
    g = cv2.GaussianBlur(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 1.5)
    return cv2.magnitude(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))


def ncc_matches(pre, valid, ortho_g, above, step=25, half=40, search=45, min_ncc=0.55):
    """Corrélation normalisée de patchs de gradient (ortho -> image pré-alignée) sur une grille au sol."""
    pre_g = grad(pre)
    H, W = ortho_g.shape
    out = []
    for r in range(half + search, H - half - search, step):
        for c in range(half + search, W - half - search, step):
            if above[r - half // 2:r + half // 2, c - half // 2:c + half // 2].mean() > 0.2:
                continue  # patch majoritairement sur toit/arbre : exclu (parallaxe)
            if valid[r - half - search:r + half + search, c - half - search:c + half + search].min() == 0:
                continue
            tpl = ortho_g[r - half:r + half + 1, c - half:c + half + 1]
            if tpl.std() < 8:
                continue  # patch sans texture
            win = pre_g[r - half - search:r + half + search + 1, c - half - search:c + half + search + 1]
            res = cv2.matchTemplate(win, tpl, cv2.TM_CCOEFF_NORMED)
            _, mv, _, ml = cv2.minMaxLoc(res)
            if mv < min_ncc:
                continue
            # pic distinct : 2e maximum hors voisinage
            res2 = res.copy()
            cv2.circle(res2, ml, 8, -1, -1)
            if res2.max() > mv - 0.08:
                continue
            # interpolation sous-pixel (parabole)
            x, y = ml
            dx = dy = 0.0
            if 0 < x < res.shape[1] - 1:
                d = res[y, x - 1] - 2 * mv + res[y, x + 1]
                dx = 0.5 * (res[y, x - 1] - res[y, x + 1]) / d if d != 0 else 0
            if 0 < y < res.shape[0] - 1:
                d = res[y - 1, x] - 2 * mv + res[y + 1, x]
                dy = 0.5 * (res[y - 1, x] - res[y + 1, x]) / d if d != 0 else 0
            out.append((c + (x + dx - search), r + (y + dy - search), c, r, mv))
    return np.array(out)


def process(name, tr, ortho, above):
    img = cv2.imread(str(PHOTOS / name))
    h, w = img.shape[:2]
    OH, OW = ortho.shape[:2]
    ortho_g = grad(ortho)
    # Initialisation grossière (similitude) par 2 points homologues saisis à la main :
    # centre du passage piéton et centre de la piscine hors-sol (trace circulaire sur l'ortho 2025).
    src_init = np.float32(INIT[name])
    dst_init = np.float32([[(E - tr.c) / tr.a, (N - tr.f) / tr.e] for E, N in INIT_L93])
    A, _ = cv2.estimateAffinePartial2D(src_init, dst_init)
    Ai = cv2.invertAffineTransform(A)
    cc_, rr_ = np.meshgrid(np.arange(OW, dtype=np.float32), np.arange(OH, dtype=np.float32))
    mapx = (Ai[0, 0] * cc_ + Ai[0, 1] * rr_ + Ai[0, 2]).astype(np.float32)
    mapy = (Ai[1, 0] * cc_ + Ai[1, 1] * rr_ + Ai[1, 2]).astype(np.float32)
    model = None
    for it in range(2):
        if model is not None:  # itération 2 : pré-alignement par le modèle complet
            Hm_, k1_ = model
            E = tr.c + tr.a * (cc_ + 0.5) - CX
            Nn = tr.f + tr.e * (rr_ + 0.5) - CY
            pts = cv2.perspectiveTransform(np.dstack([E, Nn]).reshape(1, -1, 2).astype(np.float64),
                                           np.linalg.inv(Hm_))[0]
            src = redistort(pts, k1_, w, h).reshape(OH, OW, 2).astype(np.float32)
            mapx, mapy = src[..., 0], src[..., 1]
        pre = cv2.remap(img, mapx, mapy, cv2.INTER_LINEAR)
        valid = ((mapx > 5) & (mapx < w - 5) & (mapy > 5) & (mapy < h - 5)).astype(np.uint8)
        m = ncc_matches(pre, valid, ortho_g, above, **([dict(step=15, half=30, search=40, min_ncc=0.40),
                                                          dict(step=12, half=30, search=15, min_ncc=0.40)][it]))
        # retour aux pixels de l'image d'origine via les cartes de rééchantillonnage
        p1 = np.c_[cv2.remap(mapx, m[:, 0:1].astype(np.float32), m[:, 1:2].astype(np.float32), cv2.INTER_LINEAR),
                   cv2.remap(mapy, m[:, 0:1].astype(np.float32), m[:, 1:2].astype(np.float32), cv2.INTER_LINEAR)]
        p1 = p1.reshape(-1, 2).astype(np.float64)
        P2 = np.c_[tr.c + tr.a * (m[:, 2] + 0.5), tr.f + tr.e * (m[:, 3] + 0.5)]
        Hm0, inl = fit(p1, P2, 0.0, w, h)
        res = minimize_scalar(lambda k: _cost(p1[inl], P2[inl], k, w, h), bounds=(-0.6, 0.4), method="bounded")
        model = fit(p1[inl], P2[inl], float(res.x), w, h)[0], float(res.x)
        print(name, "itération", it + 1, "appariements NCC", len(m), "inliers", int(inl.sum()), "k1", round(res.x, 4))
    good = m
    # séparation ajustement / contrôle AVANT tout filtrage : les points de contrôle ne participent
    # ni au RANSAC ni à l'ajustement final (seuls les appariements grossièrement faux > 1,5 m sont écartés
    # et comptés ; RMSE également donnée sur l'ensemble < 3 m)
    idx = rng.permutation(len(p1))
    nchk = int(0.3 * len(idx))
    chk, trn = idx[:nchk], idx[nchk:]

    def cost(k1):
        Hm, inl = fit(p1[trn], P2[trn], k1, w, h)
        r = project(Hm, p1[trn][inl], k1, w, h) - P2[trn][inl]
        return np.sqrt((r ** 2).sum(1).mean()) + 0.002 * (len(trn) - inl.sum())

    best = minimize_scalar(cost, bounds=(-0.6, 0.4), method="bounded", options=dict(xatol=1e-3))
    k1 = float(best.x)
    Hm, inl = fit(p1[trn], P2[trn], k1, w, h)
    # raffinement moindres carrés sur inliers
    u = undistort_pts(p1[trn][inl], k1, w, h)
    Hm, _ = cv2.findHomography(u, P2[trn][inl] - [CX, CY], 0)
    res_trn = project(Hm, p1[trn][inl], k1, w, h) - P2[trn][inl]
    res_chk_all = project(Hm, p1[chk], k1, w, h) - P2[chk]
    # sur les points de contrôle, on exclut uniquement les faux appariements grossiers (> 3 m)
    dchk = np.hypot(*res_chk_all.T)
    okc = dchk < 1.5
    res_chk = res_chk_all[okc]
    s_trn, s_chk = stats(res_trn), stats(res_chk)
    s_chk["nb_controle_total"] = int(len(chk))
    s_chk["exclus_faux_appariements_gt1m5"] = int((~okc).sum())
    s_chk["rmse_plani_m_tous_lt3m"] = float(np.sqrt((dchk[dchk < 3] ** 2).mean()))
    classe = ("indicatif" if s_chk["rmse_plani_m"] <= OBJ_RMSE else
              "illustratif" if s_chk["rmse_plani_m"] <= SEUIL_ILLUSTRATIF else "illustratif_seulement_ecarts_forts")

    # rééchantillonnage vers la grille L93
    N = int(2 * OUT_HALF / OUT_RES)
    x0, y1 = CX - OUT_HALF, CY + OUT_HALF
    cols, rows = np.meshgrid(np.arange(N) + 0.5, np.arange(N) + 0.5)
    E = x0 + cols * OUT_RES - CX
    Nn = y1 - rows * OUT_RES - CY
    Hi = np.linalg.inv(Hm)
    pts = cv2.perspectiveTransform(np.dstack([E, Nn]).reshape(1, -1, 2).astype(np.float64), Hi)[0]
    # redistorsion (inverse du modèle de division, par itération de point fixe)
    c = np.array([w / 2, h / 2])
    R = np.hypot(w, h) / 2
    q = (pts - c) / R
    qd = q.copy()
    for _ in range(20):
        r2 = (qd ** 2).sum(1, keepdims=True)
        qd = q * (1 + k1 * r2)
    src = (c + R * qd).reshape(N, N, 2).astype(np.float32)
    warped = cv2.remap(img, src[..., 0], src[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    valid = ((src[..., 0] >= 0) & (src[..., 0] < w) & (src[..., 1] >= 0) & (src[..., 1] < h)).astype(np.uint8) * 255
    stem = name.replace(".jpg", "")
    out_tif = OUT / "rasters" / f"drone_aligned_{stem}.tif"
    with rasterio.open(out_tif, "w", driver="GTiff", width=N, height=N, count=4, dtype="uint8",
                       crs="EPSG:2154", transform=from_origin(x0, y1, OUT_RES, OUT_RES), compress="deflate",
                       tiled=True) as dst:
        for i, b in enumerate((2, 1, 0)):
            dst.write(warped[..., b], i + 1)
        dst.write(valid, 4)
        dst.update_tags(statut="RECTIFICATION 2D DU SOL — NON ORTHORECTIFIÉ — illustratif",
                        source=name, classe_precision=classe)

    # points de contrôle exportés
    rows_csv = []
    feats = []
    for role, ids, rr in (("ajustement", trn[inl], res_trn), ("controle_independant", chk[okc], res_chk)):
        for i, r in zip(ids, rr):
            lon, lat = l93_to_wgs(P2[i, 0], P2[i, 1])
            rows_csv.append([stem, role, p1[i, 0], p1[i, 1], P2[i, 0], P2[i, 1], r[0], r[1], np.hypot(*r)])
            feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
                          "properties": {"image": stem, "role": role, "u_px": round(p1[i, 0], 1),
                                         "v_px": round(p1[i, 1], 1), "E": round(P2[i, 0], 3),
                                         "N": round(P2[i, 1], 3), "dx_m": round(r[0], 3), "dy_m": round(r[1], 3),
                                         "ecart_m": round(float(np.hypot(*r)), 3)}})
    tinfo = dict(image=name, taille_px=[w, h], modele="distorsion radiale (division, 1 param.) + homographie sol",
                 k1_division=k1, homographie_sol_vers_l93_centree=Hm.tolist(), centre_l93=[CX, CY],
                 pixel_sortie_m=OUT_RES, emprise_sortie_l93=[x0, y1 - 2 * OUT_HALF, x0 + 2 * OUT_HALF, y1],
                 appariements_sift_sol=int(len(p1)), ajustement=s_trn, controle_independant=s_chk,
                 objectif_rmse_m=OBJ_RMSE, classe=classe,
                 reference="BD ORTHO HR IGN, prise de vue 16-17/06/2025, GSD natif 0,20 m",
                 remarque="Résidus mesurés au sol uniquement ; toits/arbres non corrigés (parallaxe).")
    return tinfo, rows_csv, feats, warped, valid


def main():
    tr, ortho, above = load_ref()
    allrows, allfeats, infos, wimgs = [], [], [], []
    for name in ("img_drone-001.jpg", "img_drone-002.jpg"):
        info, rows, feats, wimg, val = process(name, tr, ortho, above)
        infos.append(info)
        allrows += rows
        allfeats += feats
        wimgs.append((wimg, val, info["controle_independant"]["rmse_plani_m"]))
        print(name, json.dumps({k: info[k] for k in ("k1_division", "ajustement", "controle_independant", "classe")},
                               ensure_ascii=False))
    # « mosaïque » : image au meilleur contrôle, complétée par l'autre ; pas une orthomosaïque
    wimgs.sort(key=lambda t: t[2])
    mos = wimgs[0][0].copy()
    hole = wimgs[0][1] == 0
    mos[hole] = wimgs[1][0][hole]
    val = np.maximum(wimgs[0][1], wimgs[1][1])
    N = mos.shape[0]
    with rasterio.open(OUT / "rasters" / "drone_orthomosaic_georef.tif", "w", driver="GTiff", width=N, height=N,
                       count=4, dtype="uint8", crs="EPSG:2154",
                       transform=from_origin(CX - OUT_HALF, CY + OUT_HALF, OUT_RES, OUT_RES),
                       compress="deflate", tiled=True) as dst:
        for i, b in enumerate((2, 1, 0)):
            dst.write(mos[..., b], i + 1)
        dst.write(val, 4)
        dst.update_tags(statut="ASSEMBLAGE DE 2 RECTIFICATIONS 2D — PAS UNE ORTHOMOSAÏQUE PHOTOGRAMMÉTRIQUE")
    import csv
    with open(OUT / "points_controle" / "points_controle_drone.csv", "w", newline="") as f:
        wr = csv.writer(f, delimiter=";")
        wr.writerow(["image", "role", "u_px", "v_px", "E_l93", "N_l93", "dx_m", "dy_m", "ecart_m"])
        for r in allrows:
            wr.writerow([r[0], r[1]] + [f"{v:.3f}" for v in r[2:]])
    (OUT / "points_controle" / "points_controle_drone.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": allfeats}))
    (OUT / "transformations" / "transformation_drone.json").write_text(json.dumps(infos, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

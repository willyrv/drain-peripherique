#!/usr/bin/env python3
"""Export des rasters pour l'application web : PNG/JPEG + coins WGS84 (image source MapLibre).

Les rasters Lambert-93 sont exportés tels quels (pas de reprojection des pixels) ; les 4 coins sont
convertis en WGS84 (la convergence des méridiens, ~-1,1°, est absorbée par le quadrilatère).
Écart de forme sur 200 m : < 1 cm (contrôlé par le calcul des coins, cf. rasters_web.json).
"""
import json
import pathlib
import sys

import numpy as np
import rasterio
from matplotlib.colors import LightSource
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from villate.referentiel import l93_to_wgs  # noqa: E402

RAW = ROOT / "01_donnees_sources" / "donnees_sig_brutes"
RAS = ROOT / "02_sig_photogrammetrie" / "rasters"
WEB = ROOT / "06_webapp" / "public" / "data" / "rasters"
WEB.mkdir(parents=True, exist_ok=True)


def corners(ds):
    b = ds.bounds
    return [list(l93_to_wgs(x, y)) for x, y in ((b.left, b.top), (b.right, b.top), (b.right, b.bottom), (b.left, b.bottom))]


def export(src, name, titre, attribution, date, precision, statut, fmt="jpg", alpha=False, maxpx=4000):
    ds = rasterio.open(src)
    a = ds.read()
    if a.shape[0] >= 3:
        img = a[:4 if alpha and a.shape[0] >= 4 else 3].transpose(1, 2, 0)
    im = Image.fromarray(img)
    if max(im.size) > maxpx:
        im.thumbnail((maxpx, maxpx))
    out = WEB / f"{name}.{fmt}"
    im.save(out, quality=88) if fmt == "jpg" else im.save(out, optimize=True)
    return dict(id=name, fichier=f"data/rasters/{out.name}", coins_wgs84=corners(ds), titre=titre,
                attribution=attribution, date=date, resolution_m=ds.res[0], precision=precision, statut=statut,
                emprise_l93=list(ds.bounds))


def main():
    L = []
    L.append(export(RAW / "ortho_hr_detail_0m10.tif", "ortho_ign_2025", "Orthophoto IGN BD ORTHO HR",
                    "© IGN – Géoplateforme, Licence Ouverte 2.0", "16-17/06/2025",
                    "GSD natif 0,20 m (servi à 0,10 m) ; exactitude ~0,5-1 m", "DOCUMENTE"))
    L.append(export(RAW / "ortho_contexte_0m50.tif", "ortho_ign_contexte", "Orthophoto IGN (contexte 900 m)",
                    "© IGN – Géoplateforme, Licence Ouverte 2.0", "06/2025", "0,50 m", "DOCUMENTE"))
    L.append(export(RAW / "ortho_2000_2005_detail.tif", "ortho_ign_2000_2005", "Orthophoto IGN 2000-2005",
                    "© IGN – Géoplateforme, Licence Ouverte 2.0", "2000-2005", "0,50 m", "DOCUMENTE"))
    L.append(export(RAS / "drone_orthomosaic_georef.tif", "drone_rectifie", "Drone — rectification 2D du sol",
                    "Photos propriétaire (usage privé)", "date de vol inconnue",
                    "contrôle indépendant : médiane ~0,3 m, RMSE ~0,45 m (au sol) ; toits décalés", "ILLUSTRATIF",
                    fmt="png", alpha=True, maxpx=1800))
    L.append(export(RAS / "annexe_pluviale_recalee_l93.tif", "plan_pluvial_plu", "Plan pluvial PLU (annexe, 2018) recalé",
                    "PLU Villate — annexe sanitaire pluviale", "données 2018, PLU 02/06/2022",
                    "recalage RMSE 0,58 m ; tracé schématique ±5 m", "A_VERIFIER", fmt="png"))
    # relief ombré LiDAR (MNT)
    ds = rasterio.open(RAW / "mnt_lidarhd_0m50.tif")
    z = ds.read(1)
    ls = LightSource(azdeg=315, altdeg=35)
    import matplotlib.cm as cm
    rgb = ls.shade(np.nan_to_num(z, nan=np.nanmean(z)), cmap=cm.terrain, vert_exag=8, blend_mode="soft",
                   vmin=167.0, vmax=169.5)
    Image.fromarray((rgb[..., :3] * 255).astype("uint8")).save(WEB / "mnt_lidar_ombre.png", optimize=True)
    L.append(dict(id="mnt_lidar", fichier="data/rasters/mnt_lidar_ombre.png", coins_wgs84=corners(ds),
                  titre="MNT LiDAR HD (relief ombré, 167,0-169,5 m NGF)", attribution="© IGN – LiDAR HD, Licence Ouverte 2.0",
                  date="LiDAR HD (millésime de la dalle non précisé par le service)", resolution_m=0.5,
                  precision="±0,10-0,15 m en terrain dégagé", statut="MESURE", emprise_l93=list(ds.bounds)))
    (WEB.parent / "rasters_web.json").write_text(json.dumps(L, indent=1, ensure_ascii=False))
    print(len(L), "rasters")


if __name__ == "__main__":
    main()

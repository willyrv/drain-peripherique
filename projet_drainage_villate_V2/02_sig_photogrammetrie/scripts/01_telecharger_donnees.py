#!/usr/bin/env python3
"""Téléchargement des données géographiques ouvertes IGN (Géoplateforme) pour l'étude.

- Orthophotos (WMS-R, GeoTIFF Lambert-93), MNT/MNS LiDAR HD et RGE ALTI (BIL float32)
- Vecteurs BD TOPO V3 et Parcellaire Express (WFS, GeoJSON WGS84 -> GPKG Lambert-93)

Licence des données : Licence Ouverte Etalab 2.0 (IGN) — attribution « IGN – Géoplateforme ».
Les fichiers bruts sont écrits dans 01_donnees_sources/donnees_sig_brutes/ et ne sont plus modifiés.
Chaque couche est accompagnée d'un <nom>.metadata.json (URL, date, emprise, checksum).

Usage : .venv/bin/python 02_sig_photogrammetrie/scripts/01_telecharger_donnees.py
"""
import datetime as dt
import hashlib
import json
import pathlib
import sys

import numpy as np
import rasterio
import requests
from rasterio.transform import from_origin

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "01_donnees_sources" / "donnees_sig_brutes"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT / "02_sig_photogrammetrie" / "scripts"))
from referentiel import BAN_E, BAN_N  # noqa: E402

WMS = "https://data.geopf.fr/wms-r/wms"
WFS = "https://data.geopf.fr/wfs/ows"
LICENCE = "Licence Ouverte Etalab 2.0 — IGN / Géoplateforme"
UA = {"User-Agent": "etude-drainage-villate/1.0 (usage local, non commercial)"}


def sha256(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def meta(path, **kw):
    kw.update(fichier=path.name, telecharge_le=dt.datetime.now().isoformat(timespec="seconds"),
              sha256=sha256(path), licence=kw.get("licence", LICENCE))
    path.with_suffix(path.suffix + ".metadata.json").write_text(json.dumps(kw, indent=2, ensure_ascii=False))


def bbox(cx, cy, half):
    return (round(cx - half, 2), round(cy - half, 2), round(cx + half, 2), round(cy + half, 2))


def wms_get(layer, bb, res, fmt, styles=""):
    w = int(round((bb[2] - bb[0]) / res))
    h = int(round((bb[3] - bb[1]) / res))
    params = dict(SERVICE="WMS", VERSION="1.3.0", REQUEST="GetMap", LAYERS=layer, STYLES=styles,
                  CRS="EPSG:2154", BBOX=",".join(map(str, bb)), WIDTH=w, HEIGHT=h, FORMAT=fmt)
    r = requests.get(WMS, params=params, headers=UA, timeout=180)
    r.raise_for_status()
    if "xml" in r.headers.get("Content-Type", ""):
        raise RuntimeError(f"{layer}: {r.text[:300]}")
    return r, w, h


def get_ortho(name, layer, bb, res, desc):
    path = OUT / f"{name}.tif"
    r, w, h = wms_get(layer, bb, res, "image/geotiff")
    path.write_bytes(r.content)
    with rasterio.open(path) as ds:  # contrôle : CRS, taille et transformée
        crs, tr = ds.crs, ds.transform
        if ds.crs is None or abs(tr.a - res) > 1e-6:
            # le serveur peut renvoyer un TIFF sans géoréférencement : on le réécrit
            arr = ds.read()
            prof = ds.profile
            prof.update(crs="EPSG:2154", transform=from_origin(bb[0], bb[3], res, res))
    if crs is None or abs(tr.a - res) > 1e-6:
        with rasterio.open(path, "w", **prof) as dst:
            dst.write(arr)
    meta(path, couche=layer, service=WMS, emprise_l93=bb, resolution_pixel_m=res, crs="EPSG:2154",
         description=desc, url=r.url)
    print("ok", path.name, w, h)


def get_elev(name, layer, bb, res, desc):
    path = OUT / f"{name}.tif"
    r, w, h = wms_get(layer, bb, res, "image/x-bil;bits=32")
    arr = np.frombuffer(r.content, dtype="<f4").reshape(h, w).copy()
    arr[arr < -1000] = np.nan
    prof = dict(driver="GTiff", width=w, height=h, count=1, dtype="float32", crs="EPSG:2154",
                transform=from_origin(bb[0], bb[3], res, res), nodata=np.nan, compress="deflate")
    with rasterio.open(path, "w", **prof) as dst:
        dst.write(arr, 1)
    meta(path, couche=layer, service=WMS, emprise_l93=bb, resolution_pixel_m=res, crs="EPSG:2154",
         referentiel_vertical="NGF-IGN69 (altitude orthométrique, m)", description=desc, url=r.url,
         stats=dict(min=float(np.nanmin(arr)), max=float(np.nanmax(arr)), nan=int(np.isnan(arr).sum())))
    print("ok", path.name, float(np.nanmin(arr)), float(np.nanmax(arr)))


def get_wfs(name, typename, bb_wgs, desc, count=2000):
    params = dict(SERVICE="WFS", VERSION="2.0.0", REQUEST="GetFeature", TYPENAMES=typename,
                  BBOX=f"{bb_wgs[1]},{bb_wgs[0]},{bb_wgs[3]},{bb_wgs[2]},urn:ogc:def:crs:EPSG::4326",
                  OUTPUTFORMAT="application/json", COUNT=count)
    r = requests.get(WFS, params=params, headers=UA, timeout=180)
    r.raise_for_status()
    gj = r.json()
    path = OUT / f"{name}.geojson"
    path.write_text(json.dumps(gj, ensure_ascii=False))
    meta(path, couche=typename, service=WFS, emprise_wgs84=bb_wgs, crs="EPSG:4326 (lon,lat dans GeoJSON)",
         nb_objets=len(gj.get("features", [])), description=desc, url=r.url)
    print("ok", path.name, len(gj.get("features", [])))


def main():
    from pyproj import Transformer
    to_wgs = Transformer.from_crs(2154, 4326, always_xy=True)
    det = bbox(BAN_E, BAN_N, 100)     # zone de détail 200 x 200 m
    ctx = bbox(BAN_E, BAN_N, 450)     # contexte 900 x 900 m (plan de situation)
    vec = bbox(BAN_E, BAN_N, 160)
    lo0, la0 = to_wgs.transform(vec[0], vec[1])
    lo1, la1 = to_wgs.transform(vec[2], vec[3])
    bbw = (lo0, la0, lo1, la1)

    get_ortho("ortho_bdortho_detail_0m20", "ORTHOIMAGERY.ORTHOPHOTOS.BDORTHO", det, 0.20,
              "BD ORTHO (mosaïque la plus récente), zone détail")
    get_ortho("ortho_hr_detail_0m10", "HR.ORTHOIMAGERY.ORTHOPHOTOS", det, 0.10,
              "Orthophotos HR (meilleure résolution disponible), rééchantillonnage serveur à 0,10 m — vérifier la résolution native")
    get_ortho("ortho_contexte_0m50", "ORTHOIMAGERY.ORTHOPHOTOS.BDORTHO", ctx, 0.50, "BD ORTHO contexte")
    get_ortho("ortho_2000_2005_detail", "ORTHOIMAGERY.ORTHOPHOTOS2000-2005", det, 0.50,
              "Orthophotos historiques 2000-2005 (antériorité du bâti/terrain)")
    get_ortho("ortho_1950_1965_detail", "ORTHOIMAGERY.ORTHOPHOTOS.1950-1965", det, 0.50,
              "Orthophotos historiques 1950-1965 (occupation ancienne, anciens fossés)")
    get_ortho("plan_ign_contexte", "GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2", ctx, 1.0, "Plan IGN v2 (contexte)")
    get_elev("mnt_lidarhd_0m50", "IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93", det, 0.5,
             "MNT LiDAR HD (sol), pas 0,5 m")
    get_elev("mns_lidarhd_0m50", "IGNF_LIDAR-HD_MNS_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93", det, 0.5,
             "MNS LiDAR HD (sursol : toits, végétation), pas 0,5 m")
    get_elev("mnt_rgealti_1m", "ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES", det, 1.0, "RGE ALTI 1 m")
    get_elev("mnt_rgealti_contexte_2m", "ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES", ctx, 2.0, "RGE ALTI contexte")

    for name, tn, d in [
        ("bdtopo_batiment", "BDTOPO_V3:batiment", "Bâtiments BD TOPO"),
        ("bdtopo_troncon_de_route", "BDTOPO_V3:troncon_de_route", "Tronçons de route"),
        ("bdtopo_haie", "BDTOPO_V3:haie", "Haies"),
        ("bdtopo_zone_de_vegetation", "BDTOPO_V3:zone_de_vegetation", "Végétation"),
        ("bdtopo_troncon_hydrographique", "BDTOPO_V3:troncon_hydrographique", "Hydrographie (fossés, ruisseaux)"),
        ("bdtopo_construction_surfacique", "BDTOPO_V3:construction_surfacique", "Constructions surfaciques"),
        ("pci_parcelle", "CADASTRALPARCELS.PARCELLAIRE_EXPRESS:parcelle", "Parcelles PCI Express"),
        ("pci_batiment", "CADASTRALPARCELS.PARCELLAIRE_EXPRESS:batiment", "Bâti cadastral PCI"),
        ("pci_borne_limite_propriete", "CADASTRALPARCELS.PARCELLAIRE_EXPRESS:borne_limite_propriete", "Bornes cadastrales"),
        ("graphe_mosaiquage_bdortho", "ORTHOIMAGERY.ORTHOPHOTOS.GRAPHE-MOSAIQUAGE:graphe_bdortho", "Graphe de mosaïquage BD ORTHO (date de prise de vue)"),
    ]:
        try:
            get_wfs(name, tn, bbw, d)
        except Exception as e:  # noqa: BLE001
            print("ÉCHEC", name, e)


if __name__ == "__main__":
    main()

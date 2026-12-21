"""Référentiel commun SIG <-> CAO <-> web (source unique, importée par tous les scripts).

SIG      : RGF93 / Lambert-93 (EPSG:2154), mètres ; altitudes NGF-IGN69 (m).
Web      : WGS84 (EPSG:4326) lon/lat ; affichage carto en EPSG:3857 par la bibliothèque web.
CAO local: origine (E0, N0) proche du bâtiment, X = Est, Y = Nord (pas de rotation), Z = altitude NGF-IGN69.
           Unité FreeCAD : mm.  x_mm = (E - E0) * 1000 ; y_mm = (N - N0) * 1000 ; z_mm = (H - Z0) * 1000
Z0 = 0 : les cotes Z de la maquette sont directement des altitudes NGF (évite toute confusion de niveau).
Le facteur d'échelle Lambert-93 local (~0,99952 à Villate) n'est PAS appliqué : le CAD est en
distances « grille » Lambert-93 ; l'écart avec des distances terrain est d'env. 0,5 mm/m (documenté).
"""
from pyproj import Transformer

BAN_E, BAN_N = 568573.61, 6264445.07  # point adresse BAN (Lambert-93), source address.json
E0, N0, Z0 = 568560.0, 6264430.0, 0.0  # origine locale CAO (m, Lambert-93 / NGF)

_to_wgs = Transformer.from_crs(2154, 4326, always_xy=True)
_to_l93 = Transformer.from_crs(4326, 2154, always_xy=True)


def l93_to_local_mm(e, n, h=0.0):
    return (e - E0) * 1000.0, (n - N0) * 1000.0, (h - Z0) * 1000.0


def local_mm_to_l93(x, y, z=0.0):
    return x / 1000.0 + E0, y / 1000.0 + N0, z / 1000.0 + Z0


def l93_to_wgs(e, n):
    return _to_wgs.transform(e, n)


def wgs_to_l93(lon, lat):
    return _to_l93.transform(lon, lat)


def l93_to_local_m(e, n):
    return e - E0, n - N0


TRANSFORMATION = {
    "crs_sig": "EPSG:2154", "crs_web": "EPSG:4326", "vertical": "NGF-IGN69 (m)",
    "origine_locale_l93_m": [E0, N0], "Z0_m": Z0, "rotation_deg": 0.0,
    "unite_cao": "mm", "facteur_unite": 1000.0,
    "directe": "x_mm=(E-E0)*1000 ; y_mm=(N-N0)*1000 ; z_mm=(H-Z0)*1000",
    "inverse": "E=x_mm/1000+E0 ; N=y_mm/1000+N0 ; H=z_mm/1000+Z0",
    "remarque": "Distances CAO = distances grille Lambert-93 (facteur d'échelle local non appliqué, ~0,5 mm/m).",
}

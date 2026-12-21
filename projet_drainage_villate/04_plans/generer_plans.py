#!/usr/bin/env python3
"""Génération des plans P01–P09 (PDF vectoriel + SVG, A3 paysage) depuis la source de vérité commune.

Entrées : 03_freecad/parametres/modele_donnees.json, rasters IGN/recalés, GPKG (02_*/vecteurs).
Échelles exactes : la zone de dessin mesure LARGEUR_MM × HAUTEUR_MM sur la feuille ; l'emprise terrain
vaut LARGEUR_MM × échelle. Contrôle d'échelle après export : 07_verification/controle_plans/.
Toutes les cotes affichées proviennent du modèle ; les valeurs non mesurées sont signalées.
"""
import datetime as dt
import json
import math
import pathlib
import sys

import ezdxf
import matplotlib
import numpy as np
import rasterio

matplotlib.use("Agg")
import matplotlib.patches as mpa  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from villate.referentiel import E0, N0  # noqa: E402

OUT = ROOT / "04_plans"
SRCV = OUT / "sources_vectorielles"
RAW = ROOT / "01_donnees_sources" / "donnees_sig_brutes"
RAS = ROOT / "02_sig_photogrammetrie" / "rasters"
M = json.loads((ROOT / "03_freecad" / "parametres" / "modele_donnees.json").read_text())
PAR = M["parametres"]
REV = M["revision"]
DATE = dt.date.today().strftime("%d/%m/%Y")
A3 = (420, 297)
MM = 1 / 25.4
COL = dict(drain_perfore="#1aa64d", collecteur_prive="#1a66e6", branchement_public="#7333bf", refoulement="#d9268c",
           regard="#333333", maison="#d9d1c3", propriete="#f2bf1a", parcelle="#8a8a8a", ep="#3373d9", contrainte="#f27319",
           incertain="#e64d4d", tn="#6b4f2a", fe="#1a66e6")
INDEX = []  # (fichier, titre, échelle)


# ------------------------------------------------------------------ mise en page
class Feuille:
    def __init__(self, num, titre, echelle_txt, sous_titre=""):
        self.fig = plt.figure(figsize=(A3[0] * MM, A3[1] * MM))
        self.num, self.titre, self.ech, self.sous = num, titre, echelle_txt, sous_titre
        f = self.fig
        f.add_artist(mpa.Rectangle((10 / A3[0], 10 / A3[1]), 400 / A3[0], 277 / A3[1], transform=f.transFigure,
                                   fill=False, lw=1.0))
        self.zone = (14, 14, 300, 269)  # x, y, largeur, hauteur (mm) zone de dessin
        self.cartouche()

    def axes_mm(self, x, y, w, h):
        return self.fig.add_axes([x / A3[0], y / A3[1], w / A3[0], h / A3[1]])

    def axes_echelle(self, xc, yc, echelle, x=None, y=None, w=None, h=None):
        x, y, w, h = x or self.zone[0], y or self.zone[1], w or self.zone[2], h or self.zone[3]
        ax = self.axes_mm(x, y, w, h)
        W, H = w * echelle / 1000, h * echelle / 1000
        ax.set_xlim(xc - W / 2, xc + W / 2)
        ax.set_ylim(yc - H / 2, yc + H / 2)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax._ech = echelle
        ax._box = (x, y, w, h)
        return ax

    def cartouche(self):
        f = self.fig
        x0, y0, w = 318, 14, 88
        ax = self.axes_mm(x0, y0, w, 120)
        ax.set_xlim(0, w)
        ax.set_ylim(0, 120)
        ax.axis("off")
        ax.add_patch(mpa.Rectangle((0, 0), w, 120, fill=False, lw=1))
        rows = [
            (112, "PROJET", "Drainage périphérique — avant-projet", 7.5, True),
            (105, "", "91 av. des Platanes, 31860 Villate (AC0268/AC0270)", 6.5, False),
            (96, "PLAN", f"{self.num} — {self.titre}", 8, True),
            (89, "", self.sous, 6.3, False),
            (80, "ÉCHELLE", self.ech, 7.5, True),
            (72, "FORMAT / UNITÉS", "A3 paysage — m, altitudes NGF-IGN69", 6.5, False),
            (64, "DATE / INDICE", f"{DATE} — indice {REV}", 6.8, False),
            (56, "AUTEUR", "conception assistée par IA", 6.8, False),
            (48, "RÉFÉRENTIEL", "RGF93 Lambert-93 (EPSG:2154)", 6.5, False),
            (40, "VALIDATION", "Visa professionnel : ______________", 6.5, False),
        ]
        for y, k, v, s, b in rows:
            if k:
                ax.text(2, y, k, fontsize=5.2, color="#555", va="bottom")
                ax.plot([0, w], [y + 5.8, y + 5.8], lw=0.4, color="#999")
            ax.text(2, y - 4.0 if k else y, v, fontsize=s, weight="bold" if b else "normal", va="bottom", wrap=True)
        ax.add_patch(mpa.Rectangle((0, 0), w, 33, color="#fde2c8", lw=0))
        ax.text(w / 2, 26, "AVANT-PROJET", ha="center", fontsize=11, weight="bold", color="#b23b00")
        ax.text(w / 2, 19, "NON EXÉCUTOIRE — NE PAS UTILISER POUR TRAVAUX", ha="center", fontsize=6.3, weight="bold", color="#b23b00")
        ax.text(w / 2, 12, "Cotes du collecteur public, fondations et limites", ha="center", fontsize=5.6)
        ax.text(w / 2, 7.5, "non relevées ; autorisation SAGe non obtenue.", ha="center", fontsize=5.6)
        ax.text(w / 2, 2.5, "Aucune valeur de ce plan n'est certifiée.", ha="center", fontsize=5.6, style="italic")

    def legende(self, items, titre="LÉGENDE", y_top=283, h=140):
        ax = self.axes_mm(318, y_top - h, 88, h)
        ax.axis("off")
        ax.set_xlim(0, 88)
        ax.set_ylim(0, h)
        ax.add_patch(mpa.Rectangle((0, 0), 88, h, fill=False, lw=0.8))
        ax.text(2, h - 5, titre, fontsize=7, weight="bold")
        y = h - 11
        for it in items:
            kind = it[0]
            if kind == "ligne":
                _, lab, c, ls, lw = it
                ax.add_line(Line2D([3, 13], [y + 1, y + 1], color=c, ls=ls, lw=lw))
            elif kind == "zone":
                _, lab, fc, ec, hatch = it
                ax.add_patch(mpa.Rectangle((3, y - 1), 10, 4, fc=fc, ec=ec, hatch=hatch, lw=0.6))
            elif kind == "point":
                _, lab, c, mk = it
                ax.plot([8], [y + 1], marker=mk, color=c, ms=5, mec="k", mew=0.4)
            elif kind == "texte":
                _, lab = it
                ax.text(2, y, lab, fontsize=5.4, va="bottom", wrap=True)
                y -= 6.2
                continue
            ax.text(16, y, lab, fontsize=5.6, va="bottom")
            y -= 6.2
            if y < 3:
                break
        return ax

    def nord_echelle(self, ax, barre_m):
        x, y, w, h = ax._box
        e = ax._ech
        # flèche nord (nord Lambert-93)
        a = self.axes_mm(x + w - 18, y + h - 24, 14, 20)
        a.axis("off")
        a.set_xlim(0, 14)
        a.set_ylim(0, 20)
        a.add_patch(mpa.Polygon([[7, 19], [3, 5], [7, 8], [11, 5]], closed=True, fc="k"))
        a.text(7, 0.5, "N (L93)", ha="center", fontsize=5.5)
        # échelle graphique
        L_mm = barre_m * 1000 / e
        b = self.axes_mm(x + 4, y + 3, L_mm + 20, 10)
        b.axis("off")
        b.set_xlim(0, L_mm + 20)
        b.set_ylim(0, 10)
        b.add_patch(mpa.Rectangle((2, 1), L_mm + 16, 8.5, fc="white", alpha=0.85, lw=0))
        n = 4
        for i in range(n):
            b.add_patch(mpa.Rectangle((4 + i * L_mm / n, 4), L_mm / n, 1.6, fc="k" if i % 2 == 0 else "w", ec="k", lw=0.5))
            b.text(4 + i * L_mm / n, 6.3, f"{barre_m * i / n:g}", fontsize=5, ha="center")
        b.text(4 + L_mm, 6.3, f"{barre_m:g} m", fontsize=5, ha="center")
        b.text(4, 1.5, f"Échelle 1:{e:g} (A3)", fontsize=5)

    def grille_l93(self, ax, pas):
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        for X in np.arange(math.ceil((x0 + E0) / pas) * pas, x1 + E0, pas):
            ax.plot([X - E0] * 2, [y0, y0 + (y1 - y0) * 0.012], color="k", lw=0.5)
            ax.text(X - E0, y0 + (y1 - y0) * 0.015, f"E {X:.0f}", fontsize=4.5, ha="center", va="bottom")
        for Y in np.arange(math.ceil((y0 + N0) / pas) * pas, y1 + N0, pas):
            ax.plot([x0, x0 + (x1 - x0) * 0.008], [Y - N0] * 2, color="k", lw=0.5)
            ax.text(x0 + (x1 - x0) * 0.01, Y - N0, f"N {Y:.0f}", fontsize=4.5, va="center")

    def sauver(self, nom):
        pdf = OUT / f"{nom}.pdf"
        self.fig.savefig(pdf)
        self.fig.savefig(SRCV / f"{nom}.svg")
        plt.close(self.fig)
        INDEX.append(dict(fichier=pdf.name, num=self.num, titre=self.titre, echelle=self.ech, sous_titre=self.sous))
        print("plan", pdf.name)


# ------------------------------------------------------------------ couches de dessin
def fond_raster(ax, path, alpha=1.0, bands=(1, 2, 3), gris=False):
    ds = rasterio.open(path)
    b = ds.bounds
    a = ds.read(list(bands)).transpose(1, 2, 0)
    if gris:
        g = a.mean(axis=2)
        a = np.dstack([g, g, g]).astype("uint8")
    ax.imshow(a, extent=[b.left - E0, b.right - E0, b.bottom - N0, b.top - N0], alpha=alpha, zorder=0,
              interpolation="bilinear")


def poly(ax, coords, **kw):
    c = np.asarray(coords)
    ax.add_patch(mpa.Polygon(c[:, :2], closed=True, **kw))


def existant(ax, parcelles=True, maison=True, propriete=True, reseau=True, cotes_maison=False, labels=True):
    if parcelles:
        for k, c in M["parcelles"].items():
            poly(ax, c, fill=False, ec=COL["parcelle"], lw=0.6, zorder=2)
            if labels:
                cc = np.mean(np.asarray(c)[:-1], axis=0)
                if ax.get_xlim()[0] < cc[0] < ax.get_xlim()[1] and ax.get_ylim()[0] < cc[1] < ax.get_ylim()[1]:
                    ax.text(cc[0], cc[1], k, fontsize=5, color="#555", ha="center", zorder=3, clip_on=True)
    if propriete:
        poly(ax, M["propriete"], fill=False, ec=COL["propriete"], lw=1.6, ls=(0, (6, 2)), zorder=3)
    if reseau:
        for c in M["reseau_plan"]:
            poly(ax, c, fc=COL["ep"], alpha=0.18, ec=COL["ep"], lw=0.6, ls=":", zorder=2)
        axe = np.asarray(M["axe_rd56"])
        ax.plot(axe[:, 0], axe[:, 1], color="#777", lw=0.6, ls="-.", zorder=2)
    if maison:
        poly(ax, M["maison"]["polygone"], fc=COL["maison"], ec="k", lw=1.0, zorder=4)
        S = M["maison"]["sommets"]
        cc = np.mean([S[k] for k in "ABCDEF"], axis=0)
        ax.text(cc[0], cc[1], "BAT-01\nmaison existante\n(avec sous-sol, prof. inconnue)", fontsize=5.5, ha="center",
                va="center", zorder=5)
        if cotes_maison:
            p = np.asarray(M["maison"]["polygone"])
            for i in range(len(p) - 1):
                a, b = p[i], p[i + 1]
                L = np.hypot(*(b - a))
                if L < 2:
                    continue
                m = (a + b) / 2
                n = np.array([-(b - a)[1], (b - a)[0]]) / L
                ang = math.degrees(math.atan2(*(b - a)[::-1]))
                ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang
                ax.text(*(m - n * 0.9), f"{L:.2f}", fontsize=5, rotation=ang, ha="center", va="center", color="#333",
                        zorder=6, bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.3))


def reseau_variante(ax, V, etiquettes=True, cotes=True):
    d = M["variantes"][V]
    nd = {n["id"]: n for n in d["noeuds"]}
    for s in d["troncons"]:
        a, b = nd[s["de"]], nd[s["vers"]]
        ls = "--" if s["type"] == "refoulement" else "-"
        if "A_VERIFIER" in s["statut"]:
            ls = (0, (4, 2))
        ax.plot([a["x"], b["x"]], [a["y"], b["y"]], color=COL[s["type"]], lw=2.2 if s["type"] != "branchement_public" else 2.8,
                ls=ls, zorder=7, solid_capstyle="round")
        mx, my = (a["x"] + b["x"]) / 2, (a["y"] + b["y"]) / 2
        dx, dy = b["x"] - a["x"], b["y"] - a["y"]
        L = math.hypot(dx, dy)
        ax.annotate("", xy=(mx + dx / L * 0.6, my + dy / L * 0.6), xytext=(mx - dx / L * 0.6, my - dy / L * 0.6),
                    arrowprops=dict(arrowstyle="-|>", color="k", lw=0.8), zorder=8)
        if etiquettes:
            ang = math.degrees(math.atan2(dy, dx))
            ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang
            n = np.array([-dy, dx]) / L
            pente = "" if s["pente"] is None else f" — i={s['pente'] * 100:.2f} %"
            dtxt = f"Ø{s['d_ext'] * 1000:.0f}"
            ax.text(mx + n[0] * 1.1, my + n[1] * 1.1, f"{s['id']}  {dtxt}  L={s['longueur']:.1f} m{pente}",
                    fontsize=4.8, rotation=ang, ha="center", va="center", zorder=9, color=COL[s["type"]],
                    bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.2))
    for n in d["noeuds"]:
        if n["type"].startswith("raccordement"):
            ax.add_patch(mpa.Circle((n["x"], n["y"]), 5.0, fc=COL["incertain"], alpha=0.10, ec=COL["incertain"], ls="--", lw=0.6, zorder=6))
            ax.plot(n["x"], n["y"], marker="X", color=COL["incertain"], ms=6, zorder=9)
            ax.text(n["x"] + 0.8, n["y"] - 1.6, f"{n['id']} raccordement PRÉSUMÉ\n(±5 m, cote INCONNUE)", fontsize=4.8,
                    color=COL["incertain"], zorder=9)
            continue
        mk = "s" if n["type"] == "boite_branchement_public" else "o"
        sz = 7 if n["type"] in ("puisard_relevage",) else 5.5
        ax.plot(n["x"], n["y"], marker=mk, color="white", mec="k", ms=sz, mew=1.0, zorder=10)
        if cotes:
            fe = n.get("fe_sortie")
            txt = f"{n['id']}\nTN {n['tn']:.2f}" + (f"\nfe {fe:.2f}" if fe is not None else "")
            ax.text(n["x"] + 0.7, n["y"] + 0.5, txt, fontsize=4.6, zorder=11, bbox=dict(fc="white", ec="#999", lw=0.3, pad=0.4, alpha=0.85))


LEG_EXIST = [
    ("zone", "Maison existante BAT-01 (emprise PCI)", COL["maison"], "k", None),
    ("ligne", "Propriété présumée AC0268+AC0270 (à vérifier)", COL["propriete"], (0, (6, 2)), 1.6),
    ("ligne", "Limites cadastrales PCI (non bornées)", COL["parcelle"], "-", 0.6),
    ("zone", "Réseau EP public PRÉSUMÉ (plan PLU 2018, ±5 m)", COL["ep"] + "40", COL["ep"], None),
    ("ligne", "Axe RD56 (BD TOPO)", "#777", "-.", 0.6),
]
LEG_PROJ = [
    ("ligne", "Drain perforé (projet)", COL["drain_perfore"], "-", 2.2),
    ("ligne", "Collecteur privé PVC plein (projet)", COL["collecteur_prive"], "-", 2.2),
    ("ligne", "Branchement public (SAGe, sous autorisation)", COL["branchement_public"], "-", 2.8),
    ("ligne", "Refoulement PE (variante C)", COL["refoulement"], "--", 2.0),
    ("point", "Regard / puisard (ID, TN, fil d'eau sortie)", "white", "o"),
    ("point", "Boîte de branchement EP (domaine public)", "white", "s"),
    ("point", "Raccordement public présumé (±5 m)", COL["incertain"], "X"),
    ("zone", "Bande 2 m sensible fondations (CT-01)", COL["contrainte"] + "30", COL["contrainte"], "///"),
]


def zone_recul(ax):
    from shapely.geometry import Polygon
    h = Polygon(np.asarray(M["maison"]["polygone"])[:, :2])
    z = h.buffer(PAR["recul_drain_facade"]["valeur"], join_style="mitre").difference(h)
    for g in getattr(z, "geoms", [z]):
        ax.add_patch(mpa.Polygon(np.asarray(g.exterior.coords), closed=True, fc=COL["contrainte"], alpha=0.12,
                                 ec=COL["contrainte"], hatch="///", lw=0.4, zorder=3))


CENTRE = (21.0, 31.0)


# ------------------------------------------------------------------ P01
def p01():
    f = Feuille("P01", "Plan de situation", "1:2000", "Localisation, voirie, exutoire présumé")
    ax = f.axes_echelle(CENTRE[0] + 30, CENTRE[1] - 10, 2000)
    fond_raster(ax, RAW / "ortho_contexte_0m50.tif", alpha=0.9)
    fond_raster(ax, RAS / "annexe_pluviale_recalee_l93.tif", alpha=0.0)
    import shapely
    from shapely.geometry import shape
    gj = json.loads((ROOT / "02_sig_photogrammetrie" / "vecteurs" / "reseau_pluvial_plan_PLU_emprise_l93.geojson").read_text())
    bande = shapely.unary_union([shape(f["geometry"]) for f in gj["features"]]).buffer(6.5).buffer(-6.0)
    for g in getattr(bande, "geoms", [bande]):
        poly(ax, np.asarray(g.exterior.coords) - [E0, N0], fc=COL["ep"], alpha=0.6, ec=COL["ep"], lw=0.5, zorder=2)
    poly(ax, M["propriete"], fc=COL["propriete"], alpha=0.5, ec="k", lw=1.2, zorder=4)
    ax.annotate("91 avenue des Platanes\nAC0268 + AC0270 (présumé)", xy=CENTRE, xytext=(CENTRE[0] - 170, CENTRE[1] + 150),
                fontsize=7, weight="bold", arrowprops=dict(arrowstyle="->", lw=1), bbox=dict(fc="white", ec="k", lw=0.5))
    axe = np.asarray(M["axe_rd56"])
    ax.text(axe[-1, 0] + 15, axe[-1, 1] + 15, "RD56 — avenue des Platanes", fontsize=6, rotation=40,
            bbox=dict(fc="white", ec="none", alpha=0.7))
    f.grille_l93(ax, 100)
    f.nord_echelle(ax, 100)
    f.legende([("zone", "Propriété présumée", COL["propriete"] + "80", "k", None),
               ("zone", "Réseau EP busé/caniveaux PRÉSUMÉ", COL["ep"] + "80", COL["ep"], None),
               ("texte", "Fond : BD ORTHO IGN 06/2025 (0,50 m),"), ("texte", "© IGN Licence Ouverte 2.0."),
               ("texte", "Réseau : annexe pluviale PLU (données 2018)"), ("texte", "recalée (RMSE 0,58 m), tracé ±5 m."),
               ("texte", "Exutoire : réseau EP public de la RD56,"), ("texte", "existence au droit du n°91 À CONFIRMER."),
               ("texte", "Gestionnaire EP : Les Eaux du SAGe."),
               ("texte", "Voirie : RD56, gestion départementale.")])
    f.sauver("P01_Situation")


def p02():
    f = Feuille("P02", "Plan cadastral et de masse — existant", "1:200", "État existant, données documentées")
    ax = f.axes_echelle(*CENTRE, 200)
    fond_raster(ax, RAW / "ortho_hr_detail_0m10.tif", alpha=0.45, gris=True)
    existant(ax, cotes_maison=True)
    for pb in M["points_bas"]:
        ax.plot(pb["x"], pb["y"], "v", color=COL["incertain"], ms=6, zorder=8)
        ax.text(pb["x"] + 0.6, pb["y"] - 0.6, f"{pb['id']} {pb['z']:.2f} (LiDAR)", fontsize=5, color=COL["incertain"], zorder=8)
    g = M["controles_geom"]
    E = M["maison"]["sommets"]["E"]
    ax.annotate(f"angle E : {g['recul_angle_E_limite_avenue_m']:.1f} m\nà la limite avenue", xy=E, xytext=(E[0] + 6, E[1] - 7),
                fontsize=5.5, arrowprops=dict(arrowstyle="->", lw=0.6), zorder=9)
    ax.text(CENTRE[0] - 1, CENTRE[1] + 18, "Jardin NO : cuvette ≈ 168,0–168,1\n(plus basse que l'avenue ≈ 168,3–168,4)",
            fontsize=5.8, ha="center", zorder=9, bbox=dict(fc="#fff8e0", ec="#c90", lw=0.4))
    ax.text(CENTRE[0] + 4, CENTRE[1] - 21, "RD56 — avenue des Platanes (domaine public)", fontsize=6, rotation=24, zorder=9)
    ax.text(CENTRE[0] - 22, CENTRE[1] - 20,
            f"Surface SIG propriété présumée : {np.abs(_aire(M['propriete'])):.0f} m²\n"
            f"Emprise bâtie PCI : {abs(_aire(M['maison']['polygone'])):.0f} m² (dont 106 m² sur AC0268, 62 m² sur AC0270)\n"
            "Regards, descentes EP, réseaux EU/AEP : NON RELEVÉS", fontsize=5.5, zorder=9, bbox=dict(fc="white", ec="k", lw=0.4))
    f.grille_l93(ax, 10)
    f.nord_echelle(ax, 10)
    f.legende(LEG_EXIST + [("point", "Point bas MNT LiDAR (à confirmer)", COL["incertain"], "v"),
                           ("texte", "Cotes façades : emprise PCI (±0,5–1 m), en m."),
                           ("texte", "Fond : BD ORTHO HR 06/2025 (gris)."),
                           ("texte", "Altitudes : MNT LiDAR HD IGN, ±0,15 m.")])
    f.sauver("P02_Masse_Existant")


def _aire(c):
    c = np.asarray(c)[:, :2]
    return 0.5 * np.sum(c[:-1, 0] * c[1:, 1] - c[1:, 0] * c[:-1, 1])


PRINCIPE = {
    "A": "Variante A — réutilisation d'un branchement EP privé EXISTANT (existence non démontrée)",
    "B": "Variante B — création d'un branchement EP public par le SAGe (gravitaire)",
    "C": "Variante C — tranchée peu profonde + puisard + relevage vers boîte EP",
}


def p03(V):
    f = Feuille("P03", f"Plan de masse projeté — variante {V}", "1:200", PRINCIPE[V][:70])
    ax = f.axes_echelle(*CENTRE, 200)
    fond_raster(ax, RAW / "ortho_hr_detail_0m10.tif", alpha=0.30, gris=True)
    existant(ax, labels=False)
    zone_recul(ax)
    reseau_variante(ax, V)
    d = M["variantes"][V]
    fa = d["faisabilite"]
    txt = (f"{PRINCIPE[V]}\n"
           f"Exutoire : {'boîte EXISTANTE présumée (position à relever)' if V == 'A' else 'boîte EP neuve en limite (SAGe)'}\n"
           f"Fil d'eau d'arrivée du branchement : {fa['cote_arrivee_branchement']:.2f} NGF\n"
           f"CONDITION : fil d'eau collecteur public ≤ {fa['cote_arrivee_branchement']:.2f} NGF (±0,15) — NON MESURÉ\n"
           f"Simulation (collecteur supposé à TN−{PAR['profondeur_collecteur_public_scenario']['valeur']:.2f} m) : "
           f"{fa['simulation']['statut']} (marge {fa['simulation']['marge']:+.2f} m)\n"
           f"Recul drain/façade : {PAR['recul_drain_facade']['valeur']:.2f} m (hypothèse, à valider par étude G12/G5)")
    ax.text(ax.get_xlim()[0] + 1, ax.get_ylim()[1] - 1, txt, fontsize=5.4, va="top", zorder=12,
            bbox=dict(fc="white", ec="k", lw=0.5))
    if V == "C":
        r1 = next(n for n in d["noeuds"] if n["id"] == "C-R1")
        ax.text(r1["x"] - 9, r1["y"] + 3.5, "Puisard tampon + pompe\n(alarme niveau haut,\nsurverse de sécurité\nvers jardin, loin du bâti)",
                fontsize=5, zorder=12, bbox=dict(fc="#fde", ec=COL["refoulement"], lw=0.4))
    ax.text(CENTRE[0] + 4, CENTRE[1] - 21, "RD56 — domaine public (travaux SAGe uniquement)", fontsize=6, rotation=24, zorder=9)
    f.grille_l93(ax, 10)
    f.nord_echelle(ax, 10)
    f.legende(LEG_PROJ + [("ligne", "Propriété présumée", COL["propriete"], (0, (6, 2)), 1.6),
                          ("zone", "Réseau EP public présumé (±5 m)", COL["ep"] + "40", COL["ep"], None),
                          ("texte", "Gouttières : réseau EP séparé, jamais dans le"), ("texte", "drain perforé ; jonction seulement en aval du"),
                          ("texte", "clapet, dans un regard accessible, si autorisé."),
                          ("texte", "Cotes : TN LiDAR ±0,15 m ; fe = fil d'eau projeté.")], h=150)
    f.sauver(f"P03_Masse_Projet_{V}")


def p04():
    f = Feuille("P04", "Plan de nivellement / topographie", "1:200", "TN existant (LiDAR HD) et cotes à relever")
    ax = f.axes_echelle(*CENTRE, 200)
    ds = rasterio.open(RAW / "mnt_lidarhd_0m50.tif")
    z = ds.read(1)
    b = ds.bounds
    ext = [b.left - E0, b.right - E0, b.bottom - N0, b.top - N0]
    im = ax.imshow(z, extent=ext, cmap="terrain", vmin=167.2, vmax=169.2, alpha=0.75, zorder=0)
    X = np.linspace(ext[0] + 0.25, ext[1] - 0.25, z.shape[1])
    Y = np.linspace(ext[3] - 0.25, ext[2] + 0.25, z.shape[0])
    from scipy.ndimage import gaussian_filter
    zs = gaussian_filter(np.nan_to_num(z, nan=np.nanmean(z)), 1.5)
    cs = ax.contour(X, Y, zs, levels=np.arange(167.0, 169.6, 0.2), colors="k", linewidths=0.35, zorder=1)
    ax.clabel(cs, fontsize=4.5, fmt="%.1f")
    existant(ax, labels=False, reseau=False)
    for pb in M["points_bas"]:
        ax.plot(pb["x"], pb["y"], "v", color=COL["incertain"], ms=6, zorder=8)
        ax.text(pb["x"] + 0.6, pb["y"] - 0.6, f"{pb['id']} {pb['z']:.2f}", fontsize=5, color=COL["incertain"], zorder=8)
    # points de relevé suggérés (pieds de façades, nœuds projetés, limite, chaussée)
    S = M["maison"]["sommets"]
    sug = [(f"PF-{k}", S[k][0], S[k][1]) for k in "ABCDEF"]
    for n in M["variantes"]["B"]["noeuds"]:
        sug.append(("RV-" + n["id"].split("-")[1], n["x"], n["y"]))
    for i, (lab, x, y) in enumerate(sug):
        ax.plot(x, y, "+", color="#c00", ms=7, mew=1.2, zorder=12)
        ax.text(x - 0.5, y - 1.4, lab, fontsize=4.6, color="#c00", zorder=12)
    ax.text(ax.get_xlim()[0] + 1, ax.get_ylim()[1] - 1,
            "Courbes 0,20 m LISSÉES issues du MNT LiDAR HD (±0,15 m) : INDICATIVES.\n"
            "Elles ne remplacent pas un levé topographique (précision visée ±2 cm).\n"
            "+ : points à relever (pieds de façades PF-*, emplacements d'ouvrages RV-*,\n"
            "tampon et FIL D'EAU du regard public, seuils, plancher bas du sous-sol).",
            fontsize=5.5, va="top", zorder=12, bbox=dict(fc="white", ec="k", lw=0.5))
    cax = f.axes_mm(260, 20, 4, 60)
    plt.colorbar(im, cax=cax).ax.tick_params(labelsize=5)
    cax.set_title("m NGF", fontsize=5)
    f.grille_l93(ax, 10)
    f.nord_echelle(ax, 10)
    f.legende([("ligne", "Courbe de niveau 0,20 m (indicative)", "k", "-", 0.4),
               ("point", "Point bas MNT", COL["incertain"], "v"), ("point", "Point à relever (géomètre)", "#c00", "P"),
               ("ligne", "Propriété présumée", COL["propriete"], (0, (6, 2)), 1.6),
               ("texte", "Source : MNT LiDAR HD IGN, pas 0,5 m, NGF-IGN69."),
               ("texte", "Sous le bâti : valeurs interpolées non significatives."),
               ("texte", "Pente générale : jardin NO 0,2–0,4 m plus bas"), ("texte", "que l'avenue : cuvette sans exutoire naturel.")])
    f.sauver("P04_Nivellement")


def chemin(V):
    d = M["variantes"][V]
    nxt = {s["de"]: s for s in d["troncons"]}
    cur, out = f"{V}-RC1", []
    while cur in nxt:
        out.append(nxt[cur])
        cur = nxt[cur]["vers"]
    return out, {n["id"]: n for n in d["noeuds"]}


def p05(V):
    secs, nd = chemin(V)
    Ltot = sum(s["longueur"] for s in secs)
    eh, ev = 250, 20
    f = Feuille("P05", f"Profil en long — variante {V}" + (" (identique A)" if V == "B" else ""),
                f"H 1:{eh} / V 1:{ev}", f"Chemin {V}-RC1 → {V}-COLL, L = {Ltot:.1f} m")
    x0, y0, w, h = 30, 60, Ltot * 1000 / eh, 150
    ax = f.axes_mm(x0, y0, w, h)
    zmin, zmax = 166.4, 168.9
    ax.set_xlim(0, Ltot)
    ax.set_ylim(zmin, zmin + h * ev / 1000)
    ax.set_ylabel("m NGF-IGN69", fontsize=6)
    ax.tick_params(labelsize=5)
    ax.grid(True, lw=0.3, color="#ccc")
    ax.set_xticks(np.arange(0, Ltot + 0.1, 5))
    cum = 0
    tab = []
    for s in secs:
        p = np.asarray(s["profil_tn"])
        ax.plot(cum + p[:, 0], p[:, 1], color=COL["tn"], lw=1.0)
        ax.fill_between(cum + p[:, 0], p[:, 1] - PAR["incertitude_mnt"]["valeur"], p[:, 1] + PAR["incertitude_mnt"]["valeur"],
                        color=COL["tn"], alpha=0.12, lw=0)
        c = COL[s["type"]]
        ax.plot([cum, cum + s["longueur"]], [s["z_amont"], s["z_aval"]], color=c, lw=1.4)
        ax.plot([cum, cum + s["longueur"]], [s["z_amont"] + s["d_ext"], s["z_aval"] + s["d_ext"]], color=c, lw=0.6, ls="--")
        tab.append((cum, s))
        cum += s["longueur"]
    cum = 0
    for i, s in enumerate(secs + [None]):
        nid = secs[i]["de"] if s else secs[-1]["vers"]
        n = nd[nid]
        ax.axvline(cum, color="k", lw=0.5, ls=":")
        ax.text(cum, zmin + h * ev / 1000 - 0.05, nid, rotation=90, fontsize=5, va="top", ha="right")
        if s:
            cum += s["longueur"]
    coll = nd[f"{V}-COLL"]
    ax.axhspan(zmin, coll["fe_arrivee_branchement"], xmin=(Ltot - 1.5) / Ltot, xmax=1, color=COL["incertain"], alpha=0.15)
    ax.annotate(f"Collecteur public : cote INCONNUE\nRaccordement gravitaire possible si\nfil d'eau ≤ {coll['fe_arrivee_branchement']:.2f} NGF (±0,15)",
                xy=(Ltot, coll["fe_arrivee_branchement"]), xytext=(Ltot * 0.55, zmin + 0.25), fontsize=6, color=COL["incertain"],
                arrowprops=dict(arrowstyle="->", color=COL["incertain"]), bbox=dict(fc="white", ec=COL["incertain"], lw=0.5))
    ax.legend(handles=[Line2D([], [], color=COL["tn"], lw=1, label="TN LiDAR (bande ±0,15 m)"),
                       Line2D([], [], color=COL["collecteur_prive"], lw=1.4, label="fil d'eau projeté"),
                       Line2D([], [], color=COL["collecteur_prive"], lw=0.6, ls="--", label="génératrice supérieure")],
              fontsize=5.5, loc="upper right")
    # tableau
    ta = f.axes_mm(x0, 16, max(w, 200), 40)
    ta.axis("off")
    cols = ["Tronçon", "Type", "L (m)", "Ø ext", "fe amont", "fe aval", "pente %", "prof. am.", "prof. av.", "Q plein L/s", "Contrôles"]
    rows = [[s["id"], s["type"].replace("_", " ")[:16], f"{s['longueur']:.2f}", f"{s['d_ext'] * 1000:.0f}", f"{s['z_amont']:.3f}",
             f"{s['z_aval']:.3f}", "-" if s["pente"] is None else f"{s['pente'] * 100:.2f}", f"{s['profondeur_amont']:.2f}",
             f"{s['profondeur_aval']:.2f}", "-" if s.get("capacite_pleine_l_s") is None else f"{s['capacite_pleine_l_s']:.1f}",
             "; ".join(s["controles"])[:42]] for c0, s in tab]
    t = ta.table(cellText=rows, colLabels=cols, loc="upper left", cellLoc="center", colWidths=[.07, .1, .05, .04, .065, .065, .055, .055, .055, .065, .3])
    t.auto_set_font_size(False)
    t.set_fontsize(5)
    t.scale(1, 1.05)
    f.legende([("texte", "Profil SIMULÉ : aucune cote n'est définitive."), ("texte", "Fils d'eau propagés de l'amont :"),
               ("texte", "z = min(z amont − i·L ; TN − prof. min)."),
               ("texte", f"Pente min drain {PAR['pente_min_drain']['valeur'] * 100:.1f} % ; collecteur {PAR['pente_collecteur']['valeur'] * 100:.1f} %."),
               ("texte", f"Branchement public ≥ 1 % (cahier EP §3.3.1)."),
               ("texte", "Chutes : 2 cm par regard, 5 cm au clapet."),
               ("texte", "Tranchée > 1,30 m : blindage obligatoire."),
               ("texte", "Q plein : Manning-Strickler, K=100 (PVC),"), ("texte", "70 (drain), régime uniforme."),
               ("texte", "Variante C : refoulement sous pression (pente libre).")], h=110)
    f.sauver(f"P05_Profils_{'AB' if V == 'B' else V}")


def p06_coupe_drain():
    f = Feuille("P06", "Coupe type 1 — façade nord-ouest / drain DR1", "1:25", "Coupe de principe perpendiculaire à la façade")
    ax = f.axes_echelle(1.6, 167.5, 25, x=14, y=40, w=300, h=200)
    ax.set_xticks(np.arange(-2, 6, 1))
    ax.set_yticks(np.arange(165, 170, 0.5))
    ax.tick_params(labelsize=5)
    ax.grid(True, lw=0.2, color="#ddd")
    s = M["variantes"]["B"]["troncons"][1]  # B-DR1.2
    tn = s["tn_amont"]
    rec = PAR["recul_drain_facade"]["valeur"]
    fe = s["z_amont"]
    # TN côté jardin avec reprofilage 3 % vers l'extérieur sur 2 m
    ax.plot([0, 5], [tn, tn], color=COL["tn"], lw=1.2)
    ax.plot([0, 2], [tn + 0.06, tn], color="#2a7", lw=1.2, ls="--")
    ax.text(0.5, tn + 0.1, "reprofilage ≥ 3 % (MS1)", fontsize=6, color="#2a7")
    # mur / sous-sol (zone non renseignée)
    ax.add_patch(mpa.Rectangle((-1.5, tn - 3.0), 1.5, 3.0 + 0.8, fc=COL["incertain"], alpha=0.12, hatch="xx", ec=COL["incertain"], lw=0.6))
    ax.add_patch(mpa.Rectangle((-0.3, tn), 0.3, 0.8, fc="#bbb", ec="k", lw=0.8))
    ax.plot([0, 0], [tn, tn - 3.0], color="k", lw=0.6, ls=(0, (2, 3)))
    ax.text(0.05, tn - 2.9, "nu extérieur du mur enterré : position\net profondeur NON RELEVÉES", fontsize=5.5, color="#555")
    ax.text(-1.45, tn - 1.5, "SOUS-SOL\nprofondeur, plancher bas\net fondations\nNON RENSEIGNÉS\n(aucune cote supposée)",
            fontsize=6, color=COL["incertain"], weight="bold")
    ax.text(-0.15, tn + 0.85, "nu façade", fontsize=5.5, ha="center")
    # tranchée drain
    lt = PAR["largeur_tranchee"]["valeur"]
    lp = PAR["lit_pose"]["valeur"]
    ax.add_patch(mpa.Rectangle((rec - lt / 2, fe - lp), lt, tn - fe + lp, fc="#e8dcc8", ec="k", lw=0.6))
    ax.add_patch(mpa.Rectangle((rec - lt / 2, fe - lp), lt, 0.30 + lp, fc="#bbb", ec="#555", hatch="..", lw=0.4))
    ax.add_patch(mpa.Circle((rec, fe + s["d_ext"] / 2), s["d_ext"] / 2, fc="white", ec=COL["drain_perfore"], lw=1.4))
    ax.add_patch(mpa.Rectangle((rec - lt / 2 - 0.01, fe - lp - 0.01), lt + 0.02, 0.32 + lp, fill=False, ec="#7a5", ls="--", lw=0.8))
    # cotations
    def cote_h(x1, x2, y, t):
        ax.annotate("", xy=(x1, y), xytext=(x2, y), arrowprops=dict(arrowstyle="<->", lw=0.6))
        ax.text((x1 + x2) / 2, y + 0.04, t, ha="center", fontsize=6)

    def cote_v(x, y1, y2, t):
        ax.annotate("", xy=(x, y1), xytext=(x, y2), arrowprops=dict(arrowstyle="<->", lw=0.6))
        ax.text(x + 0.05, (y1 + y2) / 2, t, va="center", fontsize=6)
    cote_h(0, rec, tn + 0.45, f"recul {rec:.2f} m (HYPOTHÈSE, à valider G12/G5)")
    cote_v(rec + 0.45, fe, tn, f"{tn - fe:.2f} m\n(prof. fil d'eau)")
    cote_h(rec - lt / 2, rec + lt / 2, fe - lp - 0.12, f"l = {lt:.2f}")
    ax.text(rec + 0.35, fe + 0.05, f"fe {fe:.2f} NGF (B-RC2, projeté)", fontsize=6, color=COL["drain_perfore"])
    ax.text(rec + 0.35, tn + 0.05, f"TN {tn:.2f} (LiDAR ±0,15)", fontsize=6, color=COL["tn"])
    ax.text(3.2, fe - 0.75, "Drain bâtiment Ø90 SN4 (ex.)\nlit et enrobage selon fabricant ;\ngéotextile si granulat ;\nremblai en terre végétale\n(PAS de massif drainant\njusqu'en surface au contact\nde la façade)",
            fontsize=5.8)
    ax.text(-1.45, tn + 0.55, "Bande 0–2 m : terrassement interdit sans étude (PPR IV-1, sous-sol)", fontsize=6, color=COL["contrainte"])
    f.legende([("zone", "Zone non renseignée (sous-sol / fondation)", COL["incertain"] + "30", COL["incertain"], "xx"),
               ("zone", "Tranchée (remblai)", "#e8dcc8", "k", None), ("zone", "Enrobage drainant", "#bbbbbb", "#555", ".."),
               ("ligne", "TN existant (LiDAR)", COL["tn"], "-", 1.2), ("ligne", "TN reprofilé (MS1)", "#22aa77", "--", 1.2),
               ("texte", "Coupe de PRINCIPE : aucune cote de fondation"), ("texte", "n'est supposée. Si le diagnostic montre des"),
               ("texte", "venues d'eau contre les murs du sous-sol, la"), ("texte", "solution (drain en pied de mur, cuvelage,"),
               ("texte", "relevage) relève d'une étude G5/G12 + BET"), ("texte", "structure : variante D, écartée en l'état.")], h=120)
    f.sauver("P06_Coupes_1_Facade_NO")


def p06_coupe_limite():
    f = Feuille("P06", "Coupe type 2 — limite de propriété / branchement", "1:25", "Regard R2, boîte BB, branchement public (variante B)")
    secs, nd = chemin("B")
    r2, bb, co = nd["B-R2"], nd["B-BB"], nd["B-COLL"]
    d1 = math.hypot(bb["x"] - r2["x"], bb["y"] - r2["y"])
    d2 = math.hypot(co["x"] - bb["x"], co["y"] - bb["y"])
    ax = f.axes_echelle(d1 / 2 + d2 / 2 - 0.5, 167.4, 25, x=14, y=40, w=300, h=200)
    ax.tick_params(labelsize=5)
    ax.set_yticks(np.arange(165, 170, 0.5))
    ax.grid(True, lw=0.2, color="#ddd")
    xs = [-1.5, 0, d1, d1 + d2, d1 + d2 + 1.5]
    tns = [r2["tn"], r2["tn"], bb["tn"], co["tn"], co["tn"]]
    ax.plot(xs, tns, color=COL["tn"], lw=1.2)
    s3 = next(s for s in secs if s["id"] == "B-CP3")
    s4 = next(s for s in secs if s["id"] == "B-BR1")
    ax.plot([0, d1], [s3["z_amont"], s3["z_aval"]], color=COL["collecteur_prive"], lw=2)
    ax.plot([d1, d1 + d2], [s4["z_amont"], s4["z_aval"]], color=COL["branchement_public"], lw=3)
    for x, n, lab, w_ in ((0, r2, "R2 regard de jonction\n+ clapet anti-retour visitable\n(privé)", 0.315), (d1, bb, "BB boîte de branchement\nØ100/Ø160 (SAGe)", 0.40)):
        ax.add_patch(mpa.Rectangle((x - w_ / 2, n["fe_sortie"] - 0.1), w_, n["tn"] - n["fe_sortie"] + 0.1, fill=False, ec="k", lw=1))
        ax.text(x, n["tn"] + 0.25, lab, ha="center", fontsize=6)
        ax.text(x + w_ / 2 + 0.05, n["fe_entree"], f"fe entrée {n['fe_entree']:.2f}", fontsize=5.5)
    ax.axvline((0 + d1) / 2 + 0.3, color=COL["propriete"], lw=1.5, ls=(0, (6, 2)))
    ax.text((0 + d1) / 2 + 0.35, r2["tn"] + 0.6, "limite propriété\n(indicative, non bornée)", fontsize=5.5, color="#a70")
    ax.add_patch(mpa.Rectangle((d1 + d2 - 0.5, 166.0), 1.0, co["tn"] - 166.0, fc=COL["incertain"], alpha=0.12, ec=COL["incertain"], ls="--"))
    ax.text(d1 + d2, 166.2, "collecteur EP public\nPRÉSUMÉ : diamètre,\nprofondeur, position\nINCONNUS", ha="center", fontsize=6, color=COL["incertain"])
    ax.text(d1 + d2 / 2, s4["z_amont"] - 0.3, f"BR1 Ø160 SN16, i ≥ 1 %\nL ≈ {d2:.1f} m (travaux SAGe)", ha="center", fontsize=6, color=COL["branchement_public"])
    ax.text(d1 / 2, s3["z_amont"] - 0.25, "CP3 PVC Ø100", ha="center", fontsize=6, color=COL["collecteur_prive"])
    ax.text(-1.4, 166.4, "Profondeurs > 1,30 m :\nblindage de fouille.\nRéseaux tiers : DT-DICT.", fontsize=6)
    f.legende([("ligne", "TN (LiDAR ±0,15 m)", COL["tn"], "-", 1.2), ("ligne", "Collecteur privé", COL["collecteur_prive"], "-", 2),
               ("ligne", "Branchement public (SAGe)", COL["branchement_public"], "-", 3),
               ("ligne", "Limite de propriété indicative", COL["propriete"], (0, (6, 2)), 1.5),
               ("texte", "Règlement SAGe : boîte et branchement sous"), ("texte", "domaine public = ouvrages du SAGe, réalisés"),
               ("texte", "par lui aux frais du demandeur (art. 35, 39)."), ("texte", "Clapet obligatoire (sous-sol, art. 41.2.8) ;"),
               ("texte", "les EP de toiture ne transitent pas par lui."), ("texte", "Couverture public ≥ 0,80 m (cahier §3.1.3).")], h=110)
    f.sauver("P06_Coupes_2_Limite_Branchement")


def p07():
    f = Feuille("P07", "Détails techniques de principe", "1:10", "Regard de collecte/décantation R1 et regard anti-refoulement R2")
    for k, (cx, titre) in enumerate(((0.0, "D1 — Regard de collecte / décantation R1 (variantes A/B)"),
                                     (1.6, "D2 — Regard de jonction R2 avec clapet anti-retour"))):
        ax = f.axes_echelle(0, 0, 10, x=18 + k * 150, y=40, w=140, h=200)
        ax.set_title(titre, fontsize=7)
        D = 0.315
        H = 0.85
        ax.add_patch(mpa.Rectangle((-D / 2, -H), D, H, fill=False, ec="k", lw=1.2))
        ax.add_patch(mpa.Rectangle((-D / 2 - 0.05, 0), D + 0.1, 0.03, fc="#555"))
        ax.text(0, 0.06, "tampon (classe selon circulation)", ha="center", fontsize=5.5)
        ax.plot([-0.6, -D / 2], [-0.45, -0.45], color=COL["drain_perfore"] if k == 0 else COL["collecteur_prive"], lw=6, solid_capstyle="butt")
        ax.plot([D / 2, 0.6], [-0.47, -0.47], color=COL["collecteur_prive"], lw=6, solid_capstyle="butt")
        ax.text(-0.6, -0.38, "entrée" + (" drain Ø90\n(manchon/cheminée\nsans collage côté PVC\nselon fabricant)" if k == 0 else " CP2 Ø100"), fontsize=5.3)
        ax.text(0.33, -0.40, "sortie CP Ø100 (fe −2 cm)" if k == 0 else "sortie CP3 → BB (fe −5 cm)", fontsize=5.3)
        if k == 0:
            ax.add_patch(mpa.Rectangle((-D / 2, -H), D, 0.30, fc="#c9b28c", alpha=0.5, hatch="..", lw=0))
            ax.text(0, -H + 0.12, "fosse de décantation 0,30 m\n(curage annuel)", ha="center", fontsize=5.3)
        else:
            ax.add_patch(mpa.FancyBboxPatch((0.02, -0.53), 0.1, 0.13, boxstyle="round,pad=0.01", fc="#ddd", ec="k"))
            ax.text(0.0, -0.75, "clapet anti-retour visitable\n(NF EN 13564-1), accès\ndepuis le tampon", ha="center", fontsize=5.3)
            ax.plot([-0.6, -D / 2], [-0.25, -0.25], color="#999", lw=4, ls=":")
            ax.text(-0.6, -0.18, "arrivée EP toiture\n(EN AVAL du clapet\nsi autorisé)", fontsize=5.0, color="#555")
        ax.text(-0.6, -H - 0.1, "Fond étanche ; Ø315 PP (≥ Ø300, ATE)", fontsize=5.3)
        ax.annotate("", xy=(0.25, 0), xytext=(0.25, -H), arrowprops=dict(arrowstyle="<->", lw=0.5))
        ax.text(0.27, -H / 2, "profondeur selon\nprofil P05", fontsize=5.0)
    f.legende([("texte", "DESSINS DE PRINCIPE : dimensions, joints,"), ("texte", "classes de tampon et clapet à valider sur"),
               ("texte", "fiches fabricant et par le SAGe pour toute"), ("texte", "interface avec le domaine public."),
               ("texte", "Interface drain / PVC : manchon propre à la"), ("texte", "gamme du drain (ex. ATE p.14-15) ;"),
               ("texte", "PVC public SN16 sans collage (cahier §6.3)."),
               ("texte", "Ne jamais introduire les EP de toiture dans"), ("texte", "le drain perforé."),
               ("texte", "Boîte BB : PVC CR4 min., Ø100/Ø160,"), ("texte", "ouvrage SAGe (cahier §6.5).")], h=100)
    f.sauver("P07_Details_Regards")


def p08():
    f = Feuille("P08", "Réseaux et contraintes", "1:200", "Réseaux connus/présumés, contraintes, accès")
    ax = f.axes_echelle(*CENTRE, 200)
    fond_raster(ax, RAW / "ortho_hr_detail_0m10.tif", alpha=0.35, gris=True)
    existant(ax, labels=False)
    zone_recul(ax)
    E = M["maison"]["sommets"]["E"]
    ax.add_patch(mpa.Circle(E, 1.2, fc=COL["contrainte"], alpha=0.4, zorder=8))
    ax.text(E[0] + 1.4, E[1] - 1.5, "CT-03 recul 1,0 m\n(drain déporté impossible)", fontsize=5.5, zorder=9)
    ax.plot(19.0, 44.0, "o", ms=14, mfc="none", mec="#06c", mew=1.0, zorder=8)
    ax.text(20.8, 44.5, "piscine hors-sol (observée drone)", fontsize=5.3, zorder=9)
    ax.text(ax.get_xlim()[0] + 1, ax.get_ylim()[1] - 1,
            "RÉSEAUX :\n– EP public : présumé sous la RD56 (plan PLU 2018) — à confirmer (SAGe, récolement)\n"
            "– EU, AEP, électricité, télécom, gaz : NON CONNUS — déclaration DT-DICT obligatoire\n"
            "– EP privés (descentes de gouttières, regards) : NON RELEVÉS\n"
            "CONTRAINTES :\n– PPR sécheresse B2 (argiles) : étude G12 si l'encastrement des fondations est modifié (IV-1)\n"
            "– Sous-sol : clapet anti-refoulement obligatoire (SAGe 41.2.8)\n"
            "– RD56 départementale : travaux publics par le SAGe, délai ≥ 75 jours\n"
            "– Servitudes : aucune connue (titre de propriété à consulter)",
            fontsize=5.3, va="top", zorder=12, bbox=dict(fc="white", ec="k", lw=0.5))
    f.grille_l93(ax, 10)
    f.nord_echelle(ax, 10)
    f.legende(LEG_EXIST + [("zone", "Bande 2 m sensible fondations", COL["contrainte"] + "30", COL["contrainte"], "///"),
                           ("point", "Recul insuffisant (CT-03)", COL["contrainte"], "o"),
                           ("point", "Obstacle observé", "white", "o")])
    f.sauver("P08_Reseaux_Contraintes")


def p09():
    f = Feuille("P09", "Phasage, zones de travaux et métrés", "1:200", "Variante B (référence) — quantités par variante en tableau")
    ax = f.axes_echelle(CENTRE[0], CENTRE[1] + 6, 200, x=14, y=100, w=200, h=183)
    fond_raster(ax, RAW / "ortho_hr_detail_0m10.tif", alpha=0.3, gris=True)
    existant(ax, labels=False, reseau=True)
    secs, nd = chemin("B")
    from shapely.geometry import LineString
    priv = [s for s in secs if not s.get("public")]
    pub = [s for s in secs if s.get("public")]
    for group, col, lab in ((priv, "#1a66e6", "Zone travaux PRIVÉS (propriétaire)"), (pub, "#7333bf", "Zone travaux PUBLICS (SAGe)")):
        for s in group:
            g = LineString(s["geom_local"]).buffer(1.2)
            ax.add_patch(mpa.Polygon(np.asarray(g.exterior.coords), fc=col, alpha=0.2, ec=col, lw=0.5, zorder=5))
    reseau_variante(ax, "B", etiquettes=False, cotes=False)
    f.grille_l93(ax, 10)
    f.nord_echelle(ax, 10)
    import csv
    q = list(csv.DictReader(open(ROOT / "05_etudes" / "quantitatif.csv"), delimiter=";"))
    postes = sorted({(r["poste"], r["unite"], r["domaine"]) for r in q})
    rows = []
    for po, u, dom in postes:
        vals = []
        for V in "ABC":
            v = [float(r["quantite"]) for r in q if r["variante"] == V and r["poste"] == po and r["unite"] == u and r["domaine"] == dom]
            vals.append(f"{sum(v):.1f}" if v else "-")
        rows.append([po, dom[:12], u] + vals)
    ta = f.axes_mm(218, 150, 96, 130)
    ta.axis("off")
    ta.set_title("Métrés calculés depuis le modèle (indicatifs)", fontsize=6.5)
    t = ta.table(cellText=rows, colLabels=["Poste", "Domaine", "U", "A", "B", "C"], loc="upper center", cellLoc="center",
                 colWidths=[.3, .26, .1, .11, .11, .11])
    t.auto_set_font_size(False)
    t.set_fontsize(5)
    ph = f.axes_mm(14, 14, 300, 82)
    ph.axis("off")
    ph.text(0, 1, "PHASAGE PROPOSÉ (conditionnel, à valider) :\n"
            "Phase 0 — Investigations : levé géomètre (fils d'eau, TN, seuils, plancher sous-sol), recherche des regards et descentes EP,\n"
            "              DT-DICT, sondages/essai de perméabilité, avis G12/G5 sur fondations ; demande de faisabilité au SAGe (art. 31-33).\n"
            "Phase 1 — Mesures de surface (sans tranchée profonde) : descentes EP étanches et raccordées, reprofilage ≥ 3 % sur 2 m,\n"
            "              caniveau de collecte si nécessaire (PPR IV-2). Observation d'au moins un épisode pluvieux.\n"
            "Phase 2 — Si les flaques persistent ET autorisation écrite SAGe : travaux privés (B : DR1, R1-R3, CP1-CP3, R2+clapet)\n"
            "              après réalisation par le SAGe de la boîte BB et du branchement BR1 (RD56, délai ≥ 75 j). Remise en état du jardin.\n"
            "Phase 3 — Contrôle de conformité par le SAGe, essais d'étanchéité, plan de récolement, consignes d'entretien.\n"
            "Aucun phasage d'excavation près des fondations n'est défini ici : il relève de l'étude géotechnique / structure.",
            fontsize=5.6, va="top", transform=ph.transAxes)
    f.legende([("zone", "Travaux privés", "#1a66e640", "#1a66e6", None), ("zone", "Travaux publics (SAGe)", "#7333bf40", "#7333bf", None),
               ("texte", "Quantités : longueurs +5 %, fouilles à prof."), ("texte", "moyenne + lit ; granulat/géotextile si pose"),
               ("texte", "avec enrobage. A : boîte existante non comptée."), ("texte", "Coûts : non estimés (pas de base de prix"),
               ("texte", "sourcée ; devis SAGe requis).")], y_top=283, h=60)
    f.sauver("P09_Phasage_Metres")


def dxf_masse():
    """Source vectorielle DXF (coordonnées Lambert-93 en m) : existant + 3 variantes sur calques distincts."""
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.M
    msp = doc.modelspace()

    def L(c):
        return [(x + E0, y + N0) for x, y in np.asarray(c)[:, :2]]
    for name, color in (("PARCELLES", 8), ("PROPRIETE", 2), ("MAISON", 7), ("EP_PUBLIC_PRESUME", 5), ("AXE_RD56", 9)):
        doc.layers.add(name, color=color)
    for k, c in M["parcelles"].items():
        msp.add_lwpolyline(L(c), dxfattribs={"layer": "PARCELLES"})
    msp.add_lwpolyline(L(M["propriete"]), dxfattribs={"layer": "PROPRIETE"})
    msp.add_lwpolyline(L(M["maison"]["polygone"]), dxfattribs={"layer": "MAISON"})
    for c in M["reseau_plan"]:
        msp.add_lwpolyline(L(c), dxfattribs={"layer": "EP_PUBLIC_PRESUME"})
    msp.add_lwpolyline(L(M["axe_rd56"]), dxfattribs={"layer": "AXE_RD56"})
    for V in "ABC":
        lay = f"VARIANTE_{V}"
        doc.layers.add(lay, color={"A": 3, "B": 4, "C": 6}[V])
        d = M["variantes"][V]
        nd = {n["id"]: n for n in d["noeuds"]}
        for s in d["troncons"]:
            a, b = nd[s["de"]], nd[s["vers"]]
            msp.add_line((a["x"] + E0, a["y"] + N0, s["z_amont"]), (b["x"] + E0, b["y"] + N0, s["z_aval"]),
                         dxfattribs={"layer": lay})
            msp.add_text(s["id"], height=0.3, dxfattribs={"layer": lay}).set_placement(
                ((a["x"] + b["x"]) / 2 + E0, (a["y"] + b["y"]) / 2 + N0))
        for n in d["noeuds"]:
            msp.add_circle((n["x"] + E0, n["y"] + N0), 0.2, dxfattribs={"layer": lay})
            msp.add_text(n["id"], height=0.25, dxfattribs={"layer": lay}).set_placement((n["x"] + E0 + 0.3, n["y"] + N0))
    doc.saveas(SRCV / "masse_existant_et_variantes_L93.dxf")


def main():
    SRCV.mkdir(parents=True, exist_ok=True)
    p01()
    p02()
    for V in "ABC":
        p03(V)
    p04()
    p05("B")
    p05("C")
    p06_coupe_drain()
    p06_coupe_limite()
    p07()
    p08()
    p09()
    dxf_masse()
    (OUT / "index_plans.json").write_text(json.dumps(dict(revision=REV, date=DATE, plans=INDEX), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

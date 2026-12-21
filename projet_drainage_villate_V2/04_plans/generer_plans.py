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
           incertain="#e64d4d", tn="#6b4f2a", fe="#1a66e6", voisine="#b8b8b8", mitoyen="#8b1a1a",
           impasse="#555555", frontage="#c0392b", infiltration="#2e8b57", puisard="#0b6e4f")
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
            (105, "", "91 av. des Platanes, 31860 Villate (parcelle AC0268)", 6.5, False),
            (96, "PLAN", f"{self.num} — {self.titre}", 8, True),
            (89, "", self.sous, 6.3, False),
            (80, "ÉCHELLE", self.ech, 7.5, True),
            (72, "FORMAT / UNITÉS", "A3 paysage — m, altitudes NGF-IGN69", 6.5, False),
            (64, "DATE / RÉVISION", f"{DATE} — révision {REV}", 6.8, False),
            (56, "AUTEUR", "conception assistée par IA (non certifiée)", 6.8, False),
            (48, "RÉFÉRENTIEL", "RGF93 Lambert-93 (EPSG:2154)", 6.5, False),
            (40, "VALIDATION", "Visa professionnel : ______________", 6.5, False),
        ]
        for y, k, v, s, b in rows:
            if k:
                ax.text(2, y, k, fontsize=5.2, color="#555", va="bottom")
                ax.plot([0, w], [y + 3.0, y + 3.0], lw=0.4, color="#999")
            if y == 89:  # sous-titre : renvoi à la ligne
                import textwrap
                ax.text(2, 91.6, textwrap.fill(v, 62), fontsize=s - 0.3, va="top", linespacing=1.1)
                continue
            ax.text(2, y - 4.0 if k else y, v, fontsize=s, weight="bold" if b else "normal", va="bottom", wrap=True)
        ax.add_patch(mpa.Rectangle((0, 0), w, 33, color="#fde2c8", lw=0))
        ax.text(w / 2, 26, "AVANT-PROJET", ha="center", fontsize=11, weight="bold", color="#b23b00")
        ax.text(w / 2, 19, f"NON EXÉCUTOIRE — conception assistée par IA — {REV}", ha="center", fontsize=6.3, weight="bold", color="#b23b00")
        ax.text(w / 2, 12, "Cote du pluvial nord, perméabilité, fondations,", ha="center", fontsize=5.6)
        ax.text(w / 2, 7.5, "limites non relevées ; autorisation SAGe non obtenue.", ha="center", fontsize=5.6)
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


def _txt_ligne(ax, a, b, t, d=0.0, **kw):
    """Texte parallèle au segment a-b (en milieu de segment), décalé de d (m) côté gauche."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    v = b - a
    L = np.hypot(*v)
    ang = math.degrees(math.atan2(v[1], v[0]))
    ang = ang - 180 if ang > 90 else ang + 180 if ang < -90 else ang
    n = np.array([-v[1], v[0]]) / L
    m = (a + b) / 2 + n * d
    ax.text(m[0], m[1], t, rotation=ang, ha="center", va="center", rotation_mode="anchor", **kw)


def _etiquette_polyligne(ax, pts, t, y_cible, d, **kw):
    """Place une étiquette le long d'une polyligne, au point où y = y_cible (sinon au milieu du dernier segment visible)."""
    pts = np.asarray(pts)[:, :2]
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        if min(a[1], b[1]) <= y_cible <= max(a[1], b[1]) and a[1] != b[1]:
            u = (y_cible - a[1]) / (b[1] - a[1])
            c = a + u * (b - a)
            v = (b - a) / np.hypot(*(b - a))
            _txt_ligne(ax, c - v, c + v, t, d=d, **kw)
            return


def contexte_v2(ax, labels=True, voisine=True, impasse=True, reseau_nord=True, frontage=True):
    """Couches V2 : maison voisine jumelée, mur mitoyen, axe de l'impasse du Haumont, pluvial nord présumé, limite AC0131."""
    if voisine:
        poly(ax, M["maison_voisine"]["polygone"], fc=COL["voisine"], ec="#666", lw=0.8, hatch="\\\\\\", alpha=0.85, zorder=4)
        S = M["maison"]["sommets"]
        ax.plot([S["D"][0], S["E"][0]], [S["D"][1], S["E"][1]], color=COL["mitoyen"], lw=2.4, zorder=6, solid_capstyle="butt")
        if labels:
            cv = np.mean(np.asarray(M["maison_voisine"]["polygone"])[:-1, :2], axis=0)
            ax.text(cv[0] + 0.6, cv[1] - 0.2, "BATV-JUM\nmaison voisine AC0270\n— hors projet", fontsize=5, ha="center", va="center",
                    color="#333", zorder=5, bbox=dict(fc="white", ec="none", alpha=0.75, pad=0.3))
    ytop = ax.get_ylim()[1]
    if impasse:
        axe = np.asarray(M["axe_impasse"])
        ax.plot(axe[:, 0], axe[:, 1], color=COL["impasse"], lw=0.9, ls=(0, (8, 2, 1, 2)), zorder=3)
        if labels:
            _etiquette_polyligne(ax, axe, "Impasse du Haumont (VOI-18) — axe BD TOPO", ytop - 8.0, 1.6, fontsize=5.5, color="#333",
                                 zorder=9, bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.3))
    if reseau_nord:
        tr = np.asarray(M["trace_reseau_nord"])
        from shapely.geometry import LineString
        band = LineString(tr[:, :2]).buffer(5.0)
        ax.add_patch(mpa.Polygon(np.asarray(band.exterior.coords), closed=True, fc=COL["ep"], alpha=0.07, ec=COL["ep"], lw=0.4,
                                 ls=":", zorder=2))
        ax.plot(tr[:, 0], tr[:, 1], color=COL["ep"], lw=1.4, ls=(0, (5, 3)), zorder=3)
        if labels:
            _etiquette_polyligne(ax, tr, "Pluvial nord PRÉSUMÉ (plan PLU 2018, ±5 m) — cote INCONNUE", ytop - 6.5, -1.4,
                                 fontsize=5.2, color=COL["ep"], zorder=9, bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.3))
    if frontage:
        fr = np.asarray(M["frontage"])
        ax.plot(fr[:, 0], fr[:, 1], color=COL["frontage"], lw=1.8, zorder=5)
        if labels:
            cible = fr[1] + 0.2 * (fr[0] - fr[1])
            ax.annotate("limite AC0268 / AC0131\ndomaine public déclaré — à vérifier", xy=cible, xytext=(cible[0] - 4.0, cible[1] + 7.5),
                        fontsize=5.0, color=COL["frontage"], ha="center", zorder=12,
                        arrowprops=dict(arrowstyle="->", lw=0.6, color=COL["frontage"]),
                        bbox=dict(fc="white", ec=COL["frontage"], lw=0.4, pad=0.3))


def zone_infiltration(ax, label=True):
    poly(ax, M["zone_infiltration"], fc=COL["infiltration"], alpha=0.15, ec=COL["infiltration"], lw=0.8, ls="--", hatch="..",
         zorder=3)
    if label:
        c = np.asarray(M["zone_infiltration"])[:, :2]
        ax.text(c[:, 0].min() - 0.6, c[:, 1].min() + 7.2, "CT-04 zone admissible\nd'infiltration (≥ 5 m du\nbâti, ≥ 3 m des limites)",
                fontsize=4.8, ha="right", color=COL["infiltration"], zorder=9, bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.2))


def annot_mitoyen(ax, r1=None):
    """Annotation du mur mitoyen D–E et, si un nœud R1 est fourni, de sa distance à la limite AC0270."""
    g = M["controles_geom"]
    S = M["maison"]["sommets"]
    m = (np.asarray(S["D"]) + np.asarray(S["E"])) / 2
    ax.annotate(f"mur mitoyen D–E : {g['longueur_mur_mitoyen_m']:.2f} m\n(limite AC0268 / AC0270)", xy=m, xytext=(m[0] - 13, m[1] - 9),
                fontsize=5.3, color=COL["mitoyen"], arrowprops=dict(arrowstyle="->", lw=0.6, color=COL["mitoyen"]), zorder=12,
                bbox=dict(fc="white", ec=COL["mitoyen"], lw=0.4, pad=0.3))
    if r1 is not None:
        dmin = PAR["distance_min_limite_mitoyenne"]["valeur"]
        ax.annotate(f"R1 → limite AC0270 : {g['distance_R1_limite_mitoyenne_m']:.2f} m\n(≥ {dmin:.2f} m requis, hypothèse)",
                    xy=(r1["x"], r1["y"]), xytext=(r1["x"] + 4.5, r1["y"] - 6.5), fontsize=5.3, color=COL["mitoyen"],
                    arrowprops=dict(arrowstyle="->", lw=0.6, color=COL["mitoyen"]), zorder=12,
                    bbox=dict(fc="white", ec=COL["mitoyen"], lw=0.4, pad=0.3))


def existant(ax, parcelles=True, maison=True, propriete=True, reseau=True, cotes_maison=False, labels=True, v2=True):
    if parcelles:
        for k, c in M["parcelles"].items():
            poly(ax, c, fill=False, ec=COL["parcelle"], lw=0.6, zorder=2)
            if labels:
                cc = np.mean(np.asarray(c)[:-1], axis=0)
                if k == "AC0268":
                    cc = np.array([5.0, 36.0])
                elif k == "AC0270":
                    cc = np.array([20.0, 16.0])
                elif k == "AC0131":
                    cc = np.array([33.5, 49.0])
                if ax.get_xlim()[0] < cc[0] < ax.get_xlim()[1] and ax.get_ylim()[0] < cc[1] < ax.get_ylim()[1]:
                    ax.text(cc[0], cc[1], k, fontsize=5, color="#555", ha="center", zorder=3, clip_on=True)
    if propriete:
        poly(ax, M["propriete"], fill=False, ec=COL["propriete"], lw=1.6, ls=(0, (6, 2)), zorder=3)
    if reseau:
        for c in M["reseau_plan"]:
            poly(ax, c, fc=COL["ep"], alpha=0.18, ec=COL["ep"], lw=0.6, ls=":", zorder=2)
        axe = np.asarray(M["axe_rd56"])
        ax.plot(axe[:, 0], axe[:, 1], color="#777", lw=0.6, ls="-.", zorder=2)
        if labels:
            ax.text(40.0, 17.6, "avenue des Platanes (RD56) — contexte, pas d'exutoire", fontsize=5.2, rotation=24, color="#555",
                    ha="center", zorder=9, clip_on=True, bbox=dict(fc="white", ec="none", alpha=0.6, pad=0.2))
    if v2:
        contexte_v2(ax, labels=labels, impasse=reseau, reseau_nord=reseau)
    if maison:
        poly(ax, M["maison"]["polygone"], fc=COL["maison"], ec="k", lw=1.0, zorder=4)
        S = M["maison"]["sommets"]
        cc = np.mean([S[k] for k in "ABEF"], axis=0)
        ax.text(cc[0], cc[1], "BAT-01 — maison du propriétaire\n(partie NO sur AC0268)\nsous-sol, prof. inconnue", fontsize=5.3,
                ha="center", va="center", zorder=5)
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
        if etiquettes and L >= 3.0:  # tronçons courts : identifiants dans le tableau du profil P05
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
        if n["type"] == "puisard_infiltration":
            ax.add_patch(mpa.Circle((n["x"], n["y"]), n["diametre"] / 2, fc=COL["puisard"], alpha=0.5, ec="k", lw=0.8, zorder=10))
            if cotes:
                ax.text(n["x"] + 0.9, n["y"] + 0.4, f"{n['id']} puisard d'infiltration Ø{n['diametre'] * 1000:.0f}\n"
                        f"TN {n['tn']:.2f}\nfe entrée {n['fe_entree']:.2f}\nfond {n['fond_puisard']:.2f} (TN−"
                        f"{n['tn'] - n['fond_puisard']:.2f})", fontsize=4.6, zorder=11,
                        bbox=dict(fc="white", ec=COL["puisard"], lw=0.4, pad=0.4, alpha=0.9))
            continue
        mk = "s" if n["type"] == "boite_branchement_public" else "o"
        sz = 7 if n["type"] in ("puisard_relevage",) else 5.5
        ax.plot(n["x"], n["y"], marker=mk, color="white", mec="k", ms=sz, mew=1.0, zorder=10)
        if cotes:
            fe = n.get("fe_sortie")
            txt = f"{n['id']}\nTN {n['tn']:.2f}" + (f"\nfe {fe:.2f}" if fe is not None else "")
            ox, oy, ha = {"R3": (0.7, -2.4, "left"), "R2": (-0.7, 0.6, "right")}.get(n.get("cle"), (0.7, 0.5, "left"))
            ax.text(n["x"] + ox, n["y"] + oy, txt, fontsize=4.6, zorder=11, ha=ha,
                    bbox=dict(fc="white", ec="#999", lw=0.3, pad=0.4, alpha=0.85))


LEG_EXIST = [
    ("zone", "Maison BAT-01 (partie AC0268, emprise PCI)", COL["maison"], "k", None),
    ("zone", "Maison voisine jumelée AC0270 — hors projet", COL["voisine"], "#666", "\\\\\\"),
    ("ligne", "Mur mitoyen D–E (limite AC0268/AC0270)", COL["mitoyen"], "-", 2.4),
    ("ligne", "Propriété AC0268 (PCI, non bornée)", COL["propriete"], (0, (6, 2)), 1.6),
    ("ligne", "Limites cadastrales PCI (non bornées)", COL["parcelle"], "-", 0.6),
    ("ligne", "Limite AC0268/AC0131 (dom. public déclaré)", COL["frontage"], "-", 1.8),
    ("ligne", "Pluvial nord PRÉSUMÉ (±5 m, cote INCONNUE)", COL["ep"], (0, (5, 3)), 1.4),
    ("zone", "Réseau EP plan PLU 2018 (présumé)", COL["ep"] + "40", COL["ep"], None),
    ("ligne", "Axe impasse du Haumont (VOI-18)", COL["impasse"], (0, (8, 2, 1, 2)), 0.9),
    ("ligne", "Axe RD56 (contexte)", "#777", "-.", 0.6),
]
LEG_PROJ = [
    ("ligne", "Drain perforé (projet)", COL["drain_perfore"], "-", 2.2),
    ("ligne", "Collecteur privé PVC plein (projet)", COL["collecteur_prive"], "-", 2.2),
    ("ligne", "Branchement public (SAGe, sous autorisation)", COL["branchement_public"], "-", 2.8),
    ("ligne", "Refoulement PE (variante C)", COL["refoulement"], "--", 2.0),
    ("point", "Regard / puisard (ID, TN, fil d'eau sortie)", "white", "o"),
    ("point", "Puisard d'infiltration (variante A)", COL["puisard"], "o"),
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


CENTRE = (20.0, 33.0)


# ------------------------------------------------------------------ P01
def p01():
    f = Feuille("P01", "Plan de situation", "1:2000", "Localisation, voirie, exutoire présumé (impasse du Haumont)")
    ax = f.axes_echelle(CENTRE[0] + 20, CENTRE[1] + 15, 2000)
    fond_raster(ax, RAW / "ortho_contexte_0m50.tif", alpha=0.9)
    fond_raster(ax, RAS / "annexe_pluviale_recalee_l93.tif", alpha=0.0)
    import shapely
    from shapely.geometry import shape
    gj = json.loads((ROOT / "02_sig_photogrammetrie" / "vecteurs" / "reseau_pluvial_plan_PLU_emprise_l93.geojson").read_text())
    bande = shapely.unary_union([shape(f["geometry"]) for f in gj["features"]]).buffer(6.5).buffer(-6.0)
    for g in getattr(bande, "geoms", [bande]):
        poly(ax, np.asarray(g.exterior.coords) - [E0, N0], fc=COL["ep"], alpha=0.6, ec=COL["ep"], lw=0.5, zorder=2)
    poly(ax, M["propriete"], fc=COL["propriete"], alpha=0.6, ec="k", lw=1.2, zorder=4)
    ax.annotate("91 avenue des Platanes\nparcelle AC0268", xy=CENTRE, xytext=(CENTRE[0] - 190, CENTRE[1] + 120),
                fontsize=7, weight="bold", arrowprops=dict(arrowstyle="->", lw=1), bbox=dict(fc="white", ec="k", lw=0.5))
    ai = np.asarray(M["axe_impasse"])
    ax.plot(ai[:, 0], ai[:, 1], color="white", lw=2.2, zorder=3)
    ax.plot(ai[:, 0], ai[:, 1], color="#c0392b", lw=1.0, ls=(0, (6, 2)), zorder=3)
    ax.annotate("Impasse du Haumont (VOI-18)\nexutoire présumé : pluvial nord\n(plan PLU 2018, ±5 m, cote INCONNUE)",
                xy=tuple(ai[2]), xytext=(ai[2, 0] + 60, ai[2, 1] + 110), fontsize=6.5, color="#8b0000",
                arrowprops=dict(arrowstyle="->", lw=0.8, color="#8b0000"), bbox=dict(fc="white", ec="#8b0000", lw=0.5))
    axe = np.asarray(M["axe_rd56"])
    ax.text(axe[-1, 0] + 15, axe[-1, 1] + 15, "RD56 — avenue des Platanes (contexte)", fontsize=6, rotation=40,
            bbox=dict(fc="white", ec="none", alpha=0.7))
    f.grille_l93(ax, 100)
    f.nord_echelle(ax, 100)
    f.legende([("zone", "Propriété AC0268 (PCI)", COL["propriete"] + "99", "k", None),
               ("zone", "Réseau EP busé/caniveaux PRÉSUMÉ", COL["ep"] + "80", COL["ep"], None),
               ("ligne", "Axe impasse du Haumont (BD TOPO)", "#c0392b", (0, (6, 2)), 1.0),
               ("texte", "Fond : BD ORTHO IGN 06/2025 (0,50 m),"), ("texte", "© IGN Licence Ouverte 2.0."),
               ("texte", "Réseau : annexe pluviale PLU (données 2018)"), ("texte", "recalée (RMSE 0,58 m), tracé ±5 m."),
               ("texte", "Exutoire présumé : pluvial sous l'impasse du"), ("texte", "Haumont (nord) ; existence et cote À CONFIRMER."),
               ("texte", "Gestionnaire EP : Les Eaux du SAGe."),
               ("texte", "Impasse : voie communale ou communautaire"), ("texte", "(à confirmer en mairie). AC0131 : domaine"),
               ("texte", "public DÉCLARÉ par le propriétaire, à vérifier."),
               ("texte", "Variante A : infiltration sur AC0268, sans rejet.")])
    f.sauver("P01_Situation")


def p02():
    f = Feuille("P02", "Plan cadastral et de masse — existant", "1:200", "État existant, données documentées")
    ax = f.axes_echelle(*CENTRE, 200)
    fond_raster(ax, RAW / "ortho_hr_detail_0m10.tif", alpha=0.45, gris=True)
    existant(ax, cotes_maison=True)
    for pb in M["points_bas"]:
        ax.plot(pb["x"], pb["y"], "v", color=COL["incertain"], ms=6, zorder=8)
        ax.text(pb["x"] + 0.6, pb["y"] - 0.6, f"{pb['id']} {pb['z']:.2f} (LiDAR)", fontsize=5, color=COL["incertain"], zorder=8)
    annot_mitoyen(ax)
    ax.text(5.0, 52.0, "Jardin NO : cuvette ≈ 168,0–168,1\n(plus basse que l'impasse du Haumont ≈ 168,2–168,3)",
            fontsize=5.8, ha="center", zorder=9, bbox=dict(fc="#fff8e0", ec="#c90", lw=0.4))
    ax.text(ax.get_xlim()[0] + 1, ax.get_ylim()[0] + 9,
            f"Propriété = parcelle AC0268 seule : {np.abs(_aire(M['propriete'])):.0f} m² SIG (591 m² au cadastre)\n"
            f"Maison BAT-01 (partie NO, AC0268) : {abs(_aire(M['maison']['polygone'])):.0f} m² ; maison voisine jumelée "
            f"AC0270 : {abs(_aire(M['maison_voisine']['polygone'])):.0f} m² (hors projet)\n"
            "Regards, descentes EP, réseaux EU/AEP : NON RELEVÉS", fontsize=5.5, zorder=12, bbox=dict(fc="white", ec="k", lw=0.4))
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
    "A": "Variante A — puisard d'infiltration sur AC0268, sans rejet au réseau",
    "B": "Variante B — branchement gravitaire neuf au pluvial de l'impasse du Haumont (SAGe)",
    "C": "Variante C — puisard de relevage + refoulement vers le pluvial nord",
}


def _fr(x, nd=2):
    return f"{x:.{nd}f}".replace(".", ",")


def _cmp(a, b):
    return "<" if a < b else ">" if a > b else "="


def texte_variante(V):
    """Texte de synthèse d'une variante (cartouche de plan) : condition d'infiltration (A) ou cote d'arrivée (B, C)."""
    d = M["variantes"][V]
    fa = d["faisabilite"]
    sim = fa["simulation"]
    rec = f"Recul drain/façade : {PAR['recul_drain_facade']['valeur']:.2f} m (hypothèse, à valider par étude G12/G5)"
    if fa.get("type") == "infiltration":
        pi = next(n for n in d["noeuds"] if n["type"] == "puisard_infiltration")
        return (f"{PRINCIPE[V]}\n"
                f"Exutoire : infiltration dans le sol (puisard {pi['id']} Ø{pi['diametre'] * 1000:.0f}, fond {pi['fond_puisard']:.2f} NGF"
                f" = TN−{pi['tn'] - pi['fond_puisard']:.2f}) — aucune cote d'arrivée de branchement\n"
                f"CONDITION : k mesuré ≥ {sim['permeabilite_min']:.0e} m/s au fond, nappe ≥ 1 m sous le fond, vidange ≤ "
                f"{PAR['duree_vidange_max']['valeur']:.0f} h — NON MESURÉ\n"
                f"SIMULATION (k = {sim['permeabilite_scenario']:.0e} m/s, argile, non mesuré) : {sim['statut']} — vidange ≈ "
                f"{sim['duree_vidange_h']:.0f} h ; volume utile {sim['volume_utile_m3']:.2f} m³ {_cmp(sim['volume_utile_m3'], sim['volume_entrant_m3'])} entrant {sim['volume_entrant_m3']:.2f} m³\n"
                f"Faisabilité réelle : {fa['reelle']['statut']} — essai de perméabilité + sondage de nappe PRÉALABLES OBLIGATOIRES\n"
                f"Puisard : {pi['distance_bati_m']:.1f} m du bâti (≥ 5 m), {pi['distance_limite_m']:.1f} m des limites (≥ 3 m)\n" + rec)
    return (f"{PRINCIPE[V]}\n"
            "Exutoire : boîte EP neuve BB (AC0131, domaine public déclaré — à vérifier) puis branchement SAGe\n"
            "vers le pluvial PRÉSUMÉ de l'impasse du Haumont (tracé ±5 m)\n"
            f"Fil d'eau d'arrivée du branchement : {fa['cote_arrivee_branchement']:.2f} NGF\n"
            f"CONDITION : fil d'eau collecteur public ≤ {fa['cote_arrivee_branchement']:.2f} NGF (±0,15) — NON MESURÉ\n"
            f"SIMULATION (collecteur supposé à TN−{PAR['profondeur_collecteur_public_scenario']['valeur']:.2f} m = "
            f"{sim['cote_collecteur_scenario']:.2f}) : {sim['statut']} (marge {sim['marge']:+.2f} m)\n"
            + ("Même cote d'arrivée que B : aucun gain altimétrique ; utile seulement si la partie privée\n"
               "ne peut pas être gravitaire (à établir par le levé)\n" if V == "C" else "") + rec)


def p03(V):
    f = Feuille("P03", f"Plan de masse projeté — variante {V}", "1:200", PRINCIPE[V])
    ax = f.axes_echelle(*CENTRE, 200)
    fond_raster(ax, RAW / "ortho_hr_detail_0m10.tif", alpha=0.30, gris=True)
    existant(ax, labels=False, v2=False)
    contexte_v2(ax, voisine=True, impasse=True, reseau_nord=True, frontage=True)
    zone_recul(ax)
    d = M["variantes"][V]
    if V == "A":
        zone_infiltration(ax)
        pi = next(n for n in d["noeuds"] if n["type"] == "puisard_infiltration")
        ax.add_patch(mpa.Circle((pi["x"], pi["y"]), 5.0, fill=False, ec=COL["puisard"], ls=":", lw=0.7, zorder=6))
        ax.text(pi["x"], pi["y"] + 5.3, "rayon 5 m autour de A-PI (REF-PPR-II-2-2-2a)", fontsize=4.6, color=COL["puisard"], zorder=9,
                ha="center", bbox=dict(fc="white", ec="none", alpha=0.6, pad=0.2))
    reseau_variante(ax, V)
    r1 = next(n for n in d["noeuds"] if n["cle"] == "R1")
    annot_mitoyen(ax, r1)
    ax.text(ax.get_xlim()[0] + 1, ax.get_ylim()[1] - 1, texte_variante(V), fontsize=5.2, va="top", zorder=12,
            bbox=dict(fc="white", ec="k", lw=0.5))
    if V == "C":
        ax.text(r1["x"] + 2.0, r1["y"] - 1.0, "C-R1 puisard tampon + pompe\n(alarme niveau haut, surverse de\nsécurité vers jardin, loin du bâti)",
                fontsize=4.8, zorder=12, bbox=dict(fc="#fde", ec=COL["refoulement"], lw=0.4))
    f.grille_l93(ax, 10)
    f.nord_echelle(ax, 10)
    leg = LEG_PROJ + [("ligne", "Propriété AC0268 (PCI)", COL["propriete"], (0, (6, 2)), 1.6),
                      ("zone", "Maison voisine AC0270 — hors projet", COL["voisine"], "#666", "\\\\\\"),
                      ("ligne", "Mur mitoyen D–E", COL["mitoyen"], "-", 2.4),
                      ("ligne", "Limite AC0268/AC0131 (déclaré public)", COL["frontage"], "-", 1.8),
                      ("ligne", "Pluvial nord PRÉSUMÉ (±5 m)", COL["ep"], (0, (5, 3)), 1.4),
                      ("ligne", "Axe impasse du Haumont (VOI-18)", COL["impasse"], (0, (8, 2, 1, 2)), 0.9)]
    if V == "A":
        leg.append(("zone", "Zone admissible d'infiltration (CT-04)", COL["infiltration"] + "30", COL["infiltration"], ".."))
    leg += [("texte", "Gouttières : réseau EP séparé, jamais dans le"), ("texte", "drain perforé."),
            ("texte", "Cotes : TN LiDAR ±0,15 m ; fe = fil d'eau projeté.")]
    f.legende(leg, h=146)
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
    existant(ax, labels=False, reseau=False, v2=False)
    contexte_v2(ax, labels=True, reseau_nord=False)
    for pb in M["points_bas"]:
        ax.plot(pb["x"], pb["y"], "v", color=COL["incertain"], ms=6, zorder=8)
        ax.text(pb["x"] + 0.6, pb["y"] - 0.6, f"{pb['id']} {pb['z']:.2f}", fontsize=5, color=COL["incertain"], zorder=8)
    # points de relevé suggérés (pieds de façades, nœuds projetés, limite, chaussée)
    S = M["maison"]["sommets"]
    sug = [(f"PF-{k}", S[k][0], S[k][1]) for k in "ABCDEF"]
    for n in M["variantes"]["B"]["noeuds"] + [n for n in M["variantes"]["A"]["noeuds"] if n["cle"] == "PI"]:
        sug.append(("RV-" + n["id"].split("-")[1], n["x"], n["y"]))
    for i, (lab, x, y) in enumerate(sug):
        ax.plot(x, y, "+", color="#c00", ms=7, mew=1.2, zorder=12)
        dx_, dy_ = {"PF-C": (0.6, 0.1), "PF-D": (0.6, -0.6), "RV-BB": (0.6, 0.2), "RV-R2": (-2.2, 0.4)}.get(lab, (-0.5, -1.4))
        ax.text(x + dx_, y + dy_, lab, fontsize=4.6, color="#c00", zorder=12)
    ax.text(ax.get_xlim()[0] + 1, ax.get_ylim()[1] - 1,
            "Courbes 0,20 m LISSÉES issues du MNT LiDAR HD (±0,15 m) : INDICATIVES.\n"
            "Elles ne remplacent pas un levé topographique (précision visée ±2 cm).\n"
            "+ : points à relever (pieds de façades PF-*, emplacements d'ouvrages RV-*,\n"
            "tampon et FIL D'EAU du pluvial de l'impasse du Haumont, seuils, plancher bas du sous-sol ;\n"
            "RV-PI : essai de perméabilité + sondage de nappe pour la variante A).",
            fontsize=5.5, va="top", zorder=12, bbox=dict(fc="white", ec="k", lw=0.5))
    cax = f.axes_mm(260, 20, 4, 60)
    plt.colorbar(im, cax=cax).ax.tick_params(labelsize=5)
    cax.set_title("m NGF", fontsize=5)
    f.grille_l93(ax, 10)
    f.nord_echelle(ax, 10)
    f.legende([("ligne", "Courbe de niveau 0,20 m (indicative)", "k", "-", 0.4),
               ("point", "Point bas MNT", COL["incertain"], "v"), ("point", "Point à relever (géomètre)", "#c00", "P"),
               ("ligne", "Propriété AC0268 (PCI, non bornée)", COL["propriete"], (0, (6, 2)), 1.6),
               ("zone", "Maison voisine AC0270 — hors projet", COL["voisine"], "#666", "\\\\\\"),
               ("ligne", "Mur mitoyen D–E", COL["mitoyen"], "-", 2.4),
               ("ligne", "Limite AC0268/AC0131 (déclaré public)", COL["frontage"], "-", 1.8),
               ("ligne", "Axe impasse du Haumont (VOI-18)", COL["impasse"], (0, (8, 2, 1, 2)), 0.9),
               ("texte", "Source : MNT LiDAR HD IGN, pas 0,5 m, NGF-IGN69."),
               ("texte", "Sous le bâti : valeurs interpolées non significatives."),
               ("texte", "Jardin NO ≈ 168,0–168,1, plus bas que l'impasse"), ("texte", "du Haumont (≈ 168,2–168,3) : cuvette sans"),
               ("texte", "exutoire naturel.")])
    f.sauver("P04_Nivellement")


def chemin(V):
    d = M["variantes"][V]
    nxt = {s["de"]: s for s in d["troncons"]}
    cur, out = f"{V}-RC1", []
    while cur in nxt:
        out.append(nxt[cur])
        cur = nxt[cur]["vers"]
    return out, {n["id"]: n for n in d["noeuds"]}


TITRE_P05 = {"A": "Profil en long — variante A (infiltration)", "B": "Profil en long — variante B (gravitaire)",
             "C": "Profil en long — variante C (relevage)"}


def p05(V):
    secs, nd = chemin(V)
    Ltot = sum(s["longueur"] for s in secs)
    fin = secs[-1]["vers"]
    infil = M["variantes"][V]["faisabilite"].get("type") == "infiltration"
    eh, ev = 250, 20
    Lx = Ltot + (nd[fin]["diametre"] / 2 + 1.2 if infil else 0.0)
    f = Feuille("P05", TITRE_P05[V], f"H 1:{eh} / V 1:{ev}", f"Chemin {V}-RC1 → {fin}, L = {Ltot:.1f} m")
    x0, y0, w, h = 30, 60, Lx * 1000 / eh, 150
    ax = f.axes_mm(x0, y0, w, h)
    zmin = (math.floor((nd[fin]["fond_puisard"] - 0.35) * 5) / 5) if infil else 166.4
    ax.set_xlim(0, Lx)
    ax.set_ylim(zmin, zmin + h * ev / 1000)
    ax.set_ylabel("m NGF-IGN69", fontsize=6)
    ax.tick_params(labelsize=5)
    ax.grid(True, lw=0.3, color="#ccc")
    ax.set_xticks(np.arange(0, Lx + 0.1, 5))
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
        ax.axvline(cum, color="k", lw=0.5, ls=":")
        ax.text(cum, zmin + h * ev / 1000 - 0.05, nid, rotation=90, fontsize=5, va="top", ha="right")
        if s:
            cum += s["longueur"]
    if infil:
        pi = nd[fin]
        sim = M["variantes"][V]["faisabilite"]["simulation"]
        r = pi["diametre"] / 2
        ax.add_patch(mpa.Rectangle((Ltot - r, pi["fond_puisard"]), 2 * r, pi["tn"] - pi["fond_puisard"], fill=False, ec="k", lw=1.0))
        ax.add_patch(mpa.Rectangle((Ltot - r, pi["fond_puisard"]), 2 * r, pi["fe_entree"] - pi["fond_puisard"], fc=COL["puisard"],
                                   alpha=0.25, hatch="..", ec=COL["puisard"], lw=0.5))
        ax.add_patch(mpa.Rectangle((Ltot - r - 0.15, pi["fond_puisard"] - 0.2), 2 * r + 0.3, 0.2, fc="#ccc", hatch="oo", ec="#777",
                                   lw=0.4))
        ax.text(Ltot + r + 0.25, pi["fe_entree"], f"fe entrée {pi['fe_entree']:.2f}", fontsize=5, va="center")
        ax.text(Ltot + r + 0.25, pi["fond_puisard"], f"fond {pi['fond_puisard']:.2f}", fontsize=5, va="center")
        ax.text(Ltot + r + 0.25, pi["tn"], f"TN {pi['tn']:.2f}", fontsize=5, va="center")
        ax.annotate(f"{pi['id']} puisard d'infiltration Ø{pi['diametre'] * 1000:.0f} (buses béton perforées,\n"
                    f"gravier lavé, géotextile) — zone utile fond→fe entrée : {pi['volume_utile_m3']:.2f} m³,\n"
                    f"surface d'infiltration {pi['surface_infiltration_m2']:.2f} m². NAPPE : INCONNUE.\n"
                    f"CONDITION : k mesuré ≥ {sim['permeabilite_min']:.0e} m/s au fond (TN−{pi['tn'] - pi['fond_puisard']:.2f} m),\n"
                    f"nappe ≥ 1 m sous le fond, vidange ≤ {PAR['duree_vidange_max']['valeur']:.0f} h — NON MESURÉ.\n"
                    f"SIMULATION k = {sim['permeabilite_scenario']:.0e} m/s : {sim['statut']} (vidange ≈ {sim['duree_vidange_h']:.0f} h ;\n"
                    f"volume utile {sim['volume_utile_m3']:.2f} m³ {_cmp(sim['volume_utile_m3'], sim['volume_entrant_m3'])} entrant {sim['volume_entrant_m3']:.2f} m³).",
                    xy=(Ltot - r, (pi["fe_entree"] + pi["fond_puisard"]) / 2), xytext=(Ltot * 0.08, zmin + 0.12), fontsize=5.6,
                    color=COL["incertain"], arrowprops=dict(arrowstyle="->", color=COL["incertain"]),
                    bbox=dict(fc="white", ec=COL["incertain"], lw=0.5))
    else:
        from shapely.geometry import LineString
        cum = 0
        for s in secs:  # position de la limite AC0268/AC0131 le long du tracé
            a_, b_ = nd[s["de"]], nd[s["vers"]]
            ip = LineString([(a_["x"], a_["y"]), (b_["x"], b_["y"])]).intersection(LineString(M["frontage"]))
            if not ip.is_empty:
                xl = cum + math.hypot(ip.x - a_["x"], ip.y - a_["y"])
                ax.axvline(xl, color=COL["frontage"], lw=1.0, ls=(0, (6, 2)))
                ax.text(xl + 0.15, zmin + 1.55, "limite AC0268 / AC0131\n(domaine public déclaré)", fontsize=5, color=COL["frontage"],
                        rotation=90, va="bottom")
            cum += s["longueur"]
        coll = nd[fin]
        ax.axhspan(zmin, coll["fe_arrivee_branchement"], xmin=(Ltot - 1.5) / Ltot, xmax=1, color=COL["incertain"], alpha=0.15)
        ax.annotate(f"Pluvial de l'impasse du Haumont : cote INCONNUE\nRaccordement gravitaire possible si\n"
                    f"fil d'eau ≤ {coll['fe_arrivee_branchement']:.2f} NGF (±0,15)",
                    xy=(Ltot, coll["fe_arrivee_branchement"]), xytext=(Ltot * 0.45, zmin + 0.25), fontsize=6, color=COL["incertain"],
                    arrowprops=dict(arrowstyle="->", color=COL["incertain"]), bbox=dict(fc="white", ec=COL["incertain"], lw=0.5))
    ax.legend(handles=[Line2D([], [], color=COL["tn"], lw=1, label="TN LiDAR (bande ±0,15 m)"),
                       Line2D([], [], color=COL["collecteur_prive"], lw=1.4, label="fil d'eau projeté"),
                       Line2D([], [], color=COL["collecteur_prive"], lw=0.6, ls="--", label="génératrice supérieure")],
              fontsize=5.5, loc="lower left", bbox_to_anchor=(0, 1.01), ncol=3, frameon=False)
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
    leg = [("texte", "Profil SIMULÉ : aucune cote n'est définitive."), ("texte", "Fils d'eau propagés de l'amont :"),
           ("texte", "z = min(z amont − i·L ; TN − prof. min)."),
           ("texte", f"Pente min drain {PAR['pente_min_drain']['valeur'] * 100:.1f} % ; collecteur {PAR['pente_collecteur']['valeur'] * 100:.1f} %."),
           ("texte", "Chutes : 2 cm par regard, 5 cm au clapet."),
           ("texte", "Tranchée > 1,30 m : blindage obligatoire."),
           ("texte", "Q plein : Manning-Strickler, K=100 (PVC),"), ("texte", "70 (drain), régime uniforme.")]
    if infil:
        leg += [("texte", "A : aucun rejet au réseau, pas de clapet ni"), ("texte", "de branchement public. Puisard à ≥ 5 m du"),
                ("texte", f"bâti (REF-PPR-II-2-2-2a), k ≥ {PAR['permeabilite_min_infiltration']['valeur']:.0e} (REF-ANN-6)."),
                ("texte", f"Fouille du puisard (TN−{PAR['profondeur_puisard_infiltration']['valeur']:.2f}) : blindage.")]
    else:
        leg += [("texte", "Branchement public ≥ 1 % (cahier EP §3.3.1),"), ("texte", "couverture ≥ 0,80 m en domaine public.")]
        if V == "C":
            leg += [("texte", "Refoulement sous pression (pente libre)."), ("texte", "Même cote d'arrivée que B : pas de gain"),
                    ("texte", "altimétrique (couverture du branchement).")]
    f.legende(leg, h=110)
    f.sauver(f"P05_Profils_{V}")


def p06_coupe_drain():
    f = Feuille("P06", "Coupe type 1 — façade nord-ouest / drain DR1", "1:25", "Coupe de principe perpendiculaire à la façade")
    ax = f.axes_echelle(1.6, 167.5, 25, x=14, y=40, w=300, h=200)
    ax.set_xticks(np.arange(-2, 6, 1))
    ax.set_yticks(np.arange(165, 170, 0.5))
    ax.tick_params(labelsize=5)
    ax.grid(True, lw=0.2, color="#ddd")
    s = next(t for t in M["variantes"]["B"]["troncons"] if t["type"] == "drain_perfore")  # B-DR1, extrémité aval (R1)
    tn = s["tn_aval"]
    rec = PAR["recul_drain_facade"]["valeur"]
    fe = s["z_aval"]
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
    ax.text(rec + 0.55, fe + 0.05, f"fe {fe:.2f} NGF ({s['id']} aval, au droit de R1, projeté — A identique ; C : prof. min 0,35 m)",
            fontsize=6, color=COL["drain_perfore"])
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
    f = Feuille("P06", "Coupe type 2 — limite AC0131 / branchement", "1:50",
                "R2 → BB → pluvial présumé de l'impasse du Haumont (variante B)")
    from shapely.geometry import LineString
    secs, nd = chemin("B")
    r2, bb, co = nd["B-R2"], nd["B-BB"], nd["B-COLL"]
    d1 = math.hypot(bb["x"] - r2["x"], bb["y"] - r2["y"])
    d2 = math.hypot(co["x"] - bb["x"], co["y"] - bb["y"])
    # position de la limite AC0268/AC0131 le long de R2→BB (intersection géométrique)
    pt = LineString([(r2["x"], r2["y"]), (bb["x"], bb["y"])]).intersection(LineString(M["frontage"]))
    xlim_ = math.hypot(pt.x - r2["x"], pt.y - r2["y"]) if not pt.is_empty else d1 / 2
    ax = f.axes_echelle(d1 / 2 + d2 / 2 + 0.3, 167.25, 50, x=14, y=70, w=300, h=110)
    ax.tick_params(labelsize=5)
    ax.set_xticks(np.arange(-3, d1 + d2 + 4, 1))
    ax.set_yticks(np.arange(165, 170, 0.5))
    ax.grid(True, lw=0.2, color="#ddd")
    ax.set_xlabel("distance depuis R2 le long du tracé (m)", fontsize=5.5)
    xs = [-2.5, 0, d1, d1 + d2, d1 + d2 + 2.5]
    tns = [r2["tn"], r2["tn"], bb["tn"], co["tn"], co["tn"]]
    ax.plot(xs, tns, color=COL["tn"], lw=1.2)
    s3 = next(s for s in secs if s["id"] == "B-CP3")
    s4 = next(s for s in secs if s["id"] == "B-BR1")
    s2 = next(s for s in secs if s["id"] == "B-CP2")
    ax.plot([-2.0, 0], [s2["z_aval"] + 2.0 * s2["pente"], s2["z_aval"]], color=COL["collecteur_prive"], lw=2)
    ax.text(-1.0, s2["z_aval"] + 0.12, "CP2 (depuis R3)", ha="center", fontsize=5.5, color=COL["collecteur_prive"])
    ax.plot([0, d1], [s3["z_amont"], s3["z_aval"]], color=COL["collecteur_prive"], lw=2)
    ax.plot([d1, d1 + d2], [s4["z_amont"], s4["z_aval"]], color=COL["branchement_public"], lw=3)
    for x, n, lab, w_, ha_, dx_ in ((0, r2, "R2 regard de jonction\n+ clapet anti-retour visitable\n(privé, AC0268)", 0.315, "right", -0.1),
                                    (d1, bb, "BB boîte de branchement\nØ100/Ø160 (SAGe, AC0131)", 0.40, "left", 0.1)):
        ax.add_patch(mpa.Rectangle((x - w_ / 2, n["fe_sortie"] - 0.1), w_, n["tn"] - n["fe_sortie"] + 0.1, fill=False, ec="k", lw=1))
        ax.text(x + dx_, n["tn"] + 0.3, lab, ha=ha_, fontsize=6)
        ax.text(x + w_ / 2 + 0.05, n["fe_entree"] + 0.08, f"fe entrée {n['fe_entree']:.2f}", fontsize=5.5)
    ax.axvline(xlim_, color=COL["frontage"], lw=1.5, ls=(0, (6, 2)))
    ax.text(xlim_ + 0.08, 169.0, "limite AC0268 / AC0131\n(domaine public DÉCLARÉ —\nà vérifier ; non bornée)", fontsize=5.5,
            color=COL["frontage"])
    ax.text(xlim_ - 0.15, 165.75, "← privé (AC0268)", ha="right", fontsize=6)
    ax.text(xlim_ + 0.15, 165.75, "domaine public déclaré (AC0131, impasse du Haumont) →", ha="left", fontsize=6)
    ax.add_patch(mpa.Rectangle((d1 + d2 - 0.5, 166.0), 1.0, co["tn"] - 166.0, fc=COL["incertain"], alpha=0.12, ec=COL["incertain"], ls="--"))
    ax.text(d1 + d2, 166.05, "pluvial nord PRÉSUMÉ\n(impasse du Haumont) :\ndiamètre, profondeur,\nposition (±5 m)\nINCONNUS",
            ha="center", fontsize=5.8, color=COL["incertain"])
    ax.plot([d1 + d2], [co["fe_arrivee_branchement"]], marker="X", color=COL["incertain"], ms=6)
    ax.text(d1 + d2 + 0.6, co["fe_arrivee_branchement"], f"arrivée {co['fe_arrivee_branchement']:.2f} NGF\n"
            f"condition : fil d'eau collecteur\n≤ {co['fe_arrivee_branchement']:.2f} (±0,15) — NON MESURÉ", fontsize=5.5,
            color=COL["incertain"], va="center")
    ax.text(d1 + d2 / 2, s4["z_amont"] - 0.5, f"BR1 Ø160 SN16, i ≥ 1 %\nL ≈ {d2:.1f} m (travaux SAGe)\ncouverture ≥ 0,80 m",
            ha="center", fontsize=6, color=COL["branchement_public"])
    ax.text(d1 / 2, s3["z_amont"] - 0.3, f"CP3 PVC Ø100\nL = {d1:.2f} m", ha="center", fontsize=6, color=COL["collecteur_prive"])
    ax.text(-2.9, 166.55, "Profondeurs > 1,30 m : blindage de fouille.\nRéseaux tiers : DT-DICT.\n"
            "Coupe hors bâti : aucun mur enterré ni\nfondation représenté (non renseignés).", fontsize=6)
    f.legende([("ligne", "TN (LiDAR ±0,15 m)", COL["tn"], "-", 1.2), ("ligne", "Collecteur privé", COL["collecteur_prive"], "-", 2),
               ("ligne", "Branchement public (SAGe)", COL["branchement_public"], "-", 3),
               ("ligne", "Limite AC0268/AC0131 (déclaré public)", COL["frontage"], (0, (6, 2)), 1.5),
               ("texte", "Règlement SAGe : boîte et branchement sous"), ("texte", "domaine public = ouvrages du SAGe, réalisés"),
               ("texte", "par lui aux frais du demandeur (art. 35, 39)."), ("texte", "Clapet obligatoire (sous-sol, art. 41.2.8) ;"),
               ("texte", "les EP de toiture ne transitent pas par lui."), ("texte", "Couverture public ≥ 0,80 m (cahier §3.1.3)."),
               ("texte", "Voirie : règlement Muretain (REF-VOI-1.1),"), ("texte", "gestionnaire de l'impasse à confirmer.")], h=110)
    f.sauver("P06_Coupes_2_Limite_Branchement")


def p07():
    f = Feuille("P07", "Détails techniques de principe", "1:10", "Regard de collecte/décantation R1 et regard anti-refoulement R2")
    for k, (cx, titre) in enumerate(((0.0, "D1 — Regard de collecte / décantation R1 (variantes A/B)"),
                                     (1.6, "D2 — Regard de jonction R2 avec clapet anti-retour (variantes B/C)"))):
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
        ax.text(0.27, -H * 0.72, "profondeur selon\nprofil P05", fontsize=5.0)
    f.legende([("texte", "DESSINS DE PRINCIPE : dimensions, joints,"), ("texte", "classes de tampon et clapet à valider sur"),
               ("texte", "fiches fabricant et par le SAGe pour toute"), ("texte", "interface avec le domaine public."),
               ("texte", "Interface drain / PVC : manchon propre à la"), ("texte", "gamme du drain (ex. ATE p.14-15) ;"),
               ("texte", "PVC public SN16 sans collage (cahier §6.3)."),
               ("texte", "Ne jamais introduire les EP de toiture dans"), ("texte", "le drain perforé."),
               ("texte", "Boîte BB : PVC CR4 min., Ø100/Ø160,"), ("texte", "ouvrage SAGe (cahier §6.5).")], h=100)
    f.sauver("P07_Details_Regards")


def bande_mitoyenne(ax):
    """CT-03 : bande de distance_min_limite_mitoyenne le long de la limite AC0268/AC0270 (côté AC0268)."""
    from shapely.geometry import LineString, Polygon
    dm = PAR["distance_min_limite_mitoyenne"]["valeur"]
    z = LineString(np.asarray(M["limite_mitoyenne"])[:, :2]).buffer(dm).intersection(Polygon(np.asarray(M["propriete"])[:, :2]))
    for g in getattr(z, "geoms", [z]):
        if g.geom_type == "Polygon":
            ax.add_patch(mpa.Polygon(np.asarray(g.exterior.coords), closed=True, fc=COL["mitoyen"], alpha=0.18, ec=COL["mitoyen"],
                                     hatch="xx", lw=0.4, zorder=3))


def p08():
    f = Feuille("P08", "Réseaux et contraintes", "1:200", "Réseaux connus/présumés, contraintes, accès")
    ax = f.axes_echelle(*CENTRE, 200)
    fond_raster(ax, RAW / "ortho_hr_detail_0m10.tif", alpha=0.35, gris=True)
    existant(ax, labels=False, v2=False)
    contexte_v2(ax)
    zone_recul(ax)
    bande_mitoyenne(ax)
    zone_infiltration(ax)
    g = M["controles_geom"]
    ax.text(17.5, 21.0, f"CT-03 bande {PAR['distance_min_limite_mitoyenne']['valeur']:.1f} m\nle long de la limite AC0270\n(aucun ouvrage)",
            fontsize=5.0, color=COL["mitoyen"], zorder=9, ha="right", bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.2))
    ax.plot(19.0, 44.0, "o", ms=14, mfc="none", mec="#06c", mew=1.0, zorder=8)
    ax.annotate("piscine hors-sol (observée drone)\nà déplacer si puisard A", xy=(19.0, 44.0), xytext=(9.0, 50.5), fontsize=5.0,
                zorder=9, ha="center", arrowprops=dict(arrowstyle="->", lw=0.5), bbox=dict(fc="white", ec="none", alpha=0.7, pad=0.2))
    ax.text(ax.get_xlim()[0] + 1, ax.get_ylim()[0] + 9,
            "RÉSEAUX :\n– EP public : présumé sous l'impasse du Haumont (VOI-18), plan PLU 2018 ±5 m, cote INCONNUE — à confirmer (SAGe)\n"
            "– EU, AEP, électricité, télécom, gaz : NON CONNUS — déclaration DT-DICT obligatoire\n"
            "– EP privés (descentes de gouttières, regards) : NON RELEVÉS\n"
            "CONTRAINTES :\n– PPR sécheresse B2 (argiles) : étude G12 si l'encastrement des fondations est modifié (IV-1)\n"
            "– Sous-sol : clapet anti-refoulement obligatoire (SAGe 41.2.8) — variantes B et C\n"
            f"– Mitoyenneté : maison voisine AC0270 hors projet ; mur mitoyen D–E {g['longueur_mur_mitoyen_m']:.2f} m ; aucun ouvrage à < "
            f"{PAR['distance_min_limite_mitoyenne']['valeur']:.1f} m de la limite (CT-03)\n"
            "– AC0131 : domaine public DÉCLARÉ par le propriétaire — rétrocession à la commune À VÉRIFIER (CT-02)\n"
            "– Impasse communale/communautaire (à confirmer en mairie) : règlement de voirie Muretain (REF-VOI-1.1)\n"
            "– Infiltration (A) : seulement dans CT-04 (≥ 5 m du bâti, ≥ 3 m des limites), après essai de perméabilité\n"
            "– Servitudes : aucune connue (titre de propriété à consulter)",
            fontsize=5.0, va="bottom", zorder=12, bbox=dict(fc="white", ec="k", lw=0.5))
    f.grille_l93(ax, 10)
    f.nord_echelle(ax, 10)
    f.legende(LEG_EXIST + [("zone", "CT-01 bande 2 m sensible fondations", COL["contrainte"] + "30", COL["contrainte"], "///"),
                           ("zone", "CT-03 bande 1 m limite mitoyenne", COL["mitoyen"] + "30", COL["mitoyen"], "xx"),
                           ("zone", "CT-04 zone admissible d'infiltration", COL["infiltration"] + "30", COL["infiltration"], ".."),
                           ("point", "Obstacle observé", "white", "o")])
    f.sauver("P08_Reseaux_Contraintes")


def p09():
    f = Feuille("P09", "Phasage, zones de travaux et métrés", "1:200", "Variante B (référence) — quantités par variante en tableau")
    ax = f.axes_echelle(CENTRE[0] + 3, CENTRE[1] + 3, 200, x=14, y=100, w=200, h=183)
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
    pi = next(n for n in M["variantes"]["A"]["noeuds"] if n["cle"] == "PI")
    ax.add_patch(mpa.Circle((pi["x"], pi["y"]), pi["diametre"] / 2, fill=False, ec=COL["puisard"], ls="--", lw=0.8, zorder=8))
    ax.text(pi["x"] - 0.8, pi["y"] + 1.0, "A-PI (si variante A)", fontsize=4.8, color=COL["puisard"], ha="right", zorder=9)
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
        rows.append([po, dom, u] + vals)
    ta = f.axes_mm(218, 150, 96, 130)
    ta.axis("off")
    ta.set_title("Métrés calculés depuis le modèle (indicatifs)", fontsize=6.5)
    t = ta.table(cellText=rows, colLabels=["Poste", "Domaine", "U", "A", "B", "C"], loc="upper center", cellLoc="center",
                 colWidths=[.25, .27, .12, .12, .12, .12])
    t.auto_set_font_size(False)
    t.set_fontsize(5)
    ph = f.axes_mm(14, 14, 300, 82)
    ph.axis("off")
    seuil = M["variantes"]["B"]["faisabilite"]["cote_arrivee_branchement"]
    kmin = PAR["permeabilite_min_infiltration"]["valeur"]
    ph.text(0, 1, "PHASAGE PROPOSÉ (conditionnel, à valider) :\n"
            "Étape 1 — Mesures de surface (sans tranchée profonde) : descentes EP étanches et raccordées, reprofilage ≥ 3 % sur 2 m,\n"
            "              caniveau de collecte si nécessaire (PPR IV-2). Observation d'au moins un épisode pluvieux.\n"
            "Étape 2 — Investigations : levé géomètre (FIL D'EAU du pluvial de l'impasse du Haumont, TN, seuils, plancher du sous-sol),\n"
            "              essai de perméabilité (Porchet/Matsuo) + sondage de nappe au droit de A-PI, DT-DICT, avis G12/G5 ; statut de AC0131 en mairie.\n"
            f"Étape 3 — Choix : B si le fil d'eau mesuré est ≤ {seuil:.2f} NGF − marge, après accord ÉCRIT du SAGe ;\n"
            f"              A seulement si k mesuré ≥ {kmin:.0e} m/s et nappe basse (≥ 1 m sous le fond) ; C seulement si la partie privée\n"
            "              ne peut pas être gravitaire.\n"
            f"Étape 4 — Travaux (B) : privés = regards RC1, R1, R3, R2 (+ clapet) et tronçons {', '.join(x['id'].split('-')[1] for x in priv)} ; "
            f"SAGe (domaine public) : boîte BB (AC0131), {', '.join(x['id'].split('-')[1] for x in pub)}.\n"
            "              (A : DR1, R1, CP1, puisard A-PI ; C : DR1, puisard de relevage C-R1, refoulement RF1–RF2, R2, puis BB/BR1 par le SAGe.)\n"
            "Étape 5 — Contrôle par le SAGe (B/C), essais d'étanchéité, plan de récolement, consignes d'entretien. Remise en état du jardin.\n"
            "Aucun phasage d'excavation près des fondations ni du mur mitoyen n'est défini ici : il relève de l'étude géotechnique / structure.",
            fontsize=5.6, va="top", transform=ph.transAxes)
    f.legende([("zone", "Travaux privés", "#1a66e640", "#1a66e6", None), ("zone", "Travaux publics (SAGe)", "#7333bf40", "#7333bf", None),
               ("texte", "Quantités : longueurs +5 %, fouilles à prof."), ("texte", "moyenne + lit ; granulat/géotextile si pose"),
               ("texte", "avec enrobage. A : fouille, granulat et essai"), ("texte", "du puisard inclus. Coûts : non estimés (pas"),
               ("texte", "de base de prix sourcée ; devis SAGe requis).")], y_top=283, h=60)
    f.sauver("P09_Phasage_Metres")


def dxf_masse():
    """Source vectorielle DXF (coordonnées Lambert-93 en m) : existant + contexte V2 + 3 variantes sur calques distincts."""
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.M
    msp = doc.modelspace()

    def L(c):
        return [(x + E0, y + N0) for x, y in np.asarray(c)[:, :2]]
    for name, color in (("PARCELLES", 8), ("PROPRIETE", 2), ("MAISON", 7), ("MAISON_VOISINE", 9), ("MUR_MITOYEN", 1),
                        ("LIMITE_MITOYENNE", 1), ("LIMITE_AC0131", 1), ("ZONE_INFILTRATION", 3), ("EP_PUBLIC_PRESUME", 5),
                        ("RESEAU_EP_NORD_PRESUME", 5), ("AXE_IMPASSE", 8), ("AXE_RD56", 9)):
        doc.layers.add(name, color=color)
    for k, c in M["parcelles"].items():
        msp.add_lwpolyline(L(c), dxfattribs={"layer": "PARCELLES"})
    msp.add_lwpolyline(L(M["propriete"]), dxfattribs={"layer": "PROPRIETE"})
    msp.add_lwpolyline(L(M["maison"]["polygone"]), dxfattribs={"layer": "MAISON"})
    msp.add_lwpolyline(L(M["maison_voisine"]["polygone"]), dxfattribs={"layer": "MAISON_VOISINE"})
    S = M["maison"]["sommets"]
    msp.add_lwpolyline(L([S["D"], S["E"]]), dxfattribs={"layer": "MUR_MITOYEN"})
    msp.add_lwpolyline(L(M["limite_mitoyenne"]), dxfattribs={"layer": "LIMITE_MITOYENNE"})
    msp.add_lwpolyline(L(M["frontage"]), dxfattribs={"layer": "LIMITE_AC0131"})
    msp.add_lwpolyline(L(M["zone_infiltration"]), dxfattribs={"layer": "ZONE_INFILTRATION"})
    for c in M["reseau_plan"]:
        msp.add_lwpolyline(L(c), dxfattribs={"layer": "EP_PUBLIC_PRESUME"})
    msp.add_lwpolyline(L(M["trace_reseau_nord"]), dxfattribs={"layer": "RESEAU_EP_NORD_PRESUME"})
    msp.add_lwpolyline(L(M["axe_impasse"]), dxfattribs={"layer": "AXE_IMPASSE"})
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
            r = n.get("diametre", 0.4) / 2 if n["type"] == "puisard_infiltration" else 0.2
            msp.add_circle((n["x"] + E0, n["y"] + N0), r, dxfattribs={"layer": lay})
            msp.add_text(n["id"], height=0.25, dxfattribs={"layer": lay}).set_placement((n["x"] + E0 + 0.3, n["y"] + N0))
    doc.saveas(SRCV / "masse_existant_et_variantes_L93.dxf")


def main():
    SRCV.mkdir(parents=True, exist_ok=True)
    p01()
    p02()
    for V in "ABC":
        p03(V)
    p04()
    for V in "ABC":
        p05(V)
    p06_coupe_drain()
    p06_coupe_limite()
    p07()
    p08()
    p09()
    dxf_masse()
    (OUT / "index_plans.json").write_text(json.dumps(dict(revision=REV, date=DATE, plans=INDEX), indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()

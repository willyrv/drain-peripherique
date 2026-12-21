#!/usr/bin/env python3
"""Figures et rapport HTML du recalage drone + plan pluvial (02_sig_photogrammetrie/rapports/)."""
import base64
import csv
import io
import json
import pathlib

import matplotlib
import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
G = ROOT / "02_sig_photogrammetrie"
RAW = ROOT / "01_donnees_sources" / "donnees_sig_brutes"
REP = G / "rapports"


def b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()


def save(fig, name):
    fig.savefig(REP / name, dpi=110, bbox_inches="tight")
    return b64(fig)


def ortho_on(d):
    o = rasterio.open(RAW / "ortho_hr_detail_0m10.tif")
    ob = np.zeros((3, d.height, d.width), np.uint8)
    reproject(o.read([1, 2, 3]), ob, src_transform=o.transform, src_crs=o.crs, dst_transform=d.transform,
              dst_crs=d.crs, resampling=Resampling.bilinear)
    return ob


def main():
    tinfo = json.loads((G / "transformations" / "transformation_drone.json").read_text())
    pts = list(csv.DictReader(open(G / "points_controle" / "points_controle_drone.csv"), delimiter=";"))
    figs = {}
    d = rasterio.open(G / "rasters" / "drone_orthomosaic_georef.tif")
    a = d.read()
    ob = ortho_on(d)
    b = d.bounds
    ext = [b.left, b.right, b.bottom, b.top]
    # avant / après
    fig, ax = plt.subplots(1, 3, figsize=(18, 6.3))
    from PIL import Image
    ax[0].imshow(Image.open(ROOT / "01_donnees_sources/photos_drone_originales/img_drone-002.jpg"))
    ax[0].set_title("Avant : image brute 002 (sans géoréférencement)")
    ax[0].axis("off")
    ax[1].imshow(ob.transpose(1, 2, 0), extent=ext)
    ax[1].set_title("Référence : BD ORTHO HR IGN (juin 2025)")
    ax[2].imshow(a[:3].transpose(1, 2, 0), extent=ext)
    ax[2].set_title("Après : rectification 2D du sol (Lambert-93)")
    for x in ax[1:]:
        x.set_xlabel("E Lambert-93 (m)")
        x.ticklabel_format(useOffset=False, style="plain")
        x.tick_params(labelsize=7)
    figs["avant_apres"] = save(fig, "comparaison_avant_apres.png")
    # damier
    N = a.shape[1]
    cb = ((np.arange(N)[:, None] // 200 + np.arange(N)[None, :] // 200) % 2).astype(bool)
    mix = np.where(cb[None] & (a[3:4] > 0), a[:3], ob)
    fig, ax = plt.subplots(figsize=(9, 9))
    ax.imshow(mix.transpose(1, 2, 0), extent=ext)
    ax.set_title("Damier 10 m : drone rectifié / orthophoto IGN\n(continuité au sol ; toits décalés = parallaxe, attendu)")
    ax.ticklabel_format(useOffset=False, style="plain")
    figs["damier"] = save(fig, "damier_drone_ortho.png")
    # carte des résidus
    fig, axs = plt.subplots(1, 2, figsize=(16, 8))
    for ax, img in zip(axs, ("img_drone-001", "img_drone-002")):
        ax.imshow(ob.transpose(1, 2, 0), extent=ext, alpha=0.75)
        for role, col in (("ajustement", "tab:blue"), ("controle_independant", "tab:red")):
            P = np.array([[float(p["E_l93"]), float(p["N_l93"]), float(p["dx_m"]), float(p["dy_m"])]
                          for p in pts if p["image"] == img and p["role"] == role])
            if len(P):
                ax.quiver(P[:, 0], P[:, 1], P[:, 2], P[:, 3], color=col, angles="xy", scale_units="xy",
                          scale=0.1, width=0.003, label=f"{role} (n={len(P)}) — vecteurs ×10")
                ax.plot(P[:, 0], P[:, 1], ".", color=col, ms=3)
        ax.set_xlim(ext[0], ext[1])
        ax.set_ylim(ext[2], ext[3])
        ax.legend(loc="lower left", fontsize=8)
        ax.set_title(f"Résidus {img} (sol uniquement)")
        ax.ticklabel_format(useOffset=False, style="plain")
    figs["residus"] = save(fig, "carte_residus.png")
    # histogramme
    fig, ax = plt.subplots(figsize=(7, 3.5))
    for role, col in (("ajustement", "tab:blue"), ("controle_independant", "tab:red")):
        e = [float(p["ecart_m"]) for p in pts if p["role"] == role]
        ax.hist(e, bins=np.arange(0, 1.55, 0.05), alpha=0.6, color=col, label=role)
    ax.axvline(0.5, color="k", ls="--", lw=1, label="objectif 0,50 m")
    ax.set_xlabel("écart planimétrique (m)")
    ax.legend()
    figs["hist"] = save(fig, "histogramme_residus.png")

    pinfo = json.loads((G / "transformations" / "transformation_plan_pluvial.json").read_text())
    rows = "".join(
        f"<tr><td>{t['image']}</td><td>{t['ajustement']['n']}</td><td>{t['ajustement']['rmse_plani_m']:.2f}</td>"
        f"<td>{t['controle_independant']['n']} / {t['controle_independant']['nb_controle_total']}</td>"
        f"<td>{t['controle_independant']['rmse_x_m']:.2f} / {t['controle_independant']['rmse_y_m']:.2f}</td>"
        f"<td><b>{t['controle_independant']['rmse_plani_m']:.2f}</b></td>"
        f"<td>{t['controle_independant']['mediane_m']:.2f}</td><td>{t['controle_independant']['max_m']:.2f}</td>"
        f"<td>{t['controle_independant']['rmse_plani_m_tous_lt3m']:.2f}</td><td>{t['k1_division']:.3f}</td>"
        f"<td>{t['classe']}</td></tr>" for t in tinfo)
    c = pinfo["controle"]
    html = f"""<!doctype html><html lang="fr"><meta charset="utf-8"><title>Rapport de recalage</title>
<style>body{{font-family:system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 16px;color:#222;line-height:1.45}}
table{{border-collapse:collapse;font-size:13px}}td,th{{border:1px solid #bbb;padding:4px 6px}}th{{background:#eef}}
img{{max-width:100%;border:1px solid #ccc}}.warn{{background:#fff4e0;border-left:4px solid #e69500;padding:8px 12px}}</style>
<h1>Rapport de recalage — imagerie drone et plan pluvial</h1>
<p>Projet : avant-projet de drainage, 91 avenue des Platanes, 31860 Villate. Généré par
<code>02_sig_photogrammetrie/scripts/04_rapport_recalage.py</code>. Statut : <b>AVANT-PROJET — conception assistée par IA</b>.</p>
<div class="warn"><b>Limites :</b> 2 photos sans EXIF/GPS ni calibration, aucune mire au sol (GCP) ni RTK.
Une reconstruction photogrammétrique (SfM, MNS, orthomosaïque vraie) est impossible avec ces données.
Le produit est une <b>rectification 2D du plan du sol</b> : toits, haies et arbres restent déplacés (parallaxe de
plusieurs mètres). L'exactitude est mesurée <i>par rapport à l'orthophoto IGN</i>, elle-même entachée de son
incertitude propre (BD ORTHO : GSD 0,20 m, exactitude planimétrique de l'ordre de 0,5 à 1 m selon l'IGN).
La couche drone est donc <b>indicative/illustrative</b> : elle ne doit pas servir à coter ni à implanter.</div>
<h2>1. Objectif de précision (fixé avant recalage)</h2>
<ul><li>Usage visé : superposition illustrative et repérage d'éléments au sol (regards visibles, clôtures, accès).</li>
<li>Objectif : RMSE planimétrique ≤ 0,50 m sur points de contrôle indépendants ; au-delà de 1,0 m : « illustratif seulement ».</li>
<li>Implantation des ouvrages et altimétrie de drainage : <b>hors de portée</b> de ces données (relevé géomètre requis, ±2 cm).</li></ul>
<h2>2. Méthode</h2><ol>
<li>Initialisation : similitude à partir de 2 points homologues saisis manuellement (passage piéton, piscine hors-sol).</li>
<li>Pré-alignement de l'image sur la grille de l'ortho (0,10 m), puis corrélation normalisée de patchs de gradient
(6 m × 6 m) sur une grille ; rejet des patchs sur sursol (MNS−MNT LiDAR HD &gt; 0,3 m, dilaté 1 m), des patchs sans texture
et des pics de corrélation ambigus. SIFT/ORB testés : appariements insuffisants (écarts d'éclairage et de saison).</li>
<li>Séparation aléatoire <b>avant tout filtrage</b> : 70 % ajustement / 30 % contrôle indépendant.</li>
<li>Modèle : distorsion radiale à 1 paramètre (modèle de division) + homographie sol → Lambert-93, RANSAC (seuil 0,6 m)
sur les points d'ajustement uniquement, puis moindres carrés. 2 itérations (pré-alignement par le modèle complet).</li>
<li>Contrôle : écarts des points de contrôle ; seuls les appariements manifestement faux (&gt; 1,5 m) sont exclus et comptés ;
RMSE aussi donnée sur tous les points &lt; 3 m.</li></ol>
<h2>3. Résultats drone</h2>
<table><tr><th>Image</th><th>n ajust.</th><th>RMSE ajust. (m)</th><th>n contrôle retenus / total</th><th>RMSE X / Y (m)</th>
<th>RMSE plani contrôle (m)</th><th>Médiane (m)</th><th>Max (m)</th><th>RMSE tous &lt;3 m</th><th>k1</th><th>Classe</th></tr>{rows}</table>
<p>Lecture : précision <i>relative à l'ortho IGN</i> d'environ 0,3 m (médiane) à 0,5 m (RMSE) au sol ; la queue de
distribution (jusqu'à 1,5 m) provient d'appariements ambigus et de la parallaxe résiduelle (haies, murets).
La couche est classée <b>indicative</b> pour la superposition, <b>non utilisable pour coter</b>.</p>
<img src="data:image/png;base64,{figs['avant_apres']}"><img src="data:image/png;base64,{figs['damier']}">
<img src="data:image/png;base64,{figs['residus']}"><img src="data:image/png;base64,{figs['hist']}">
<h2>4. Plan pluvial de l'annexe sanitaire (PLU)</h2>
<p>Raster A3 300 dpi extrait du PDF (inchangé). Recalage affine par appariement du bâti dessiné (aplats orange) avec le bâti
PCI Express : corrélation de masques puis ICP sur centroïdes + RANSAC. Contrôle sur {c['nb_points']} centroïdes appariés :
RMSE X {c['rmse_x_m']:.2f} m, Y {c['rmse_y_m']:.2f} m, plani {c['rmse_plani_m']:.2f} m, médiane {c['mediane_m']:.2f} m,
max {c['max_m']:.2f} m (les appariements &lt; 3 m étant retenus, ce contrôle n'est pas totalement indépendant).</p>
<p><b>Le tracé du réseau reste schématique</b> (trait de 1,9 pt ≈ 4 m au sol, dessin non récolé, données 2018) :
incertitude retenue ±5 m minimum, profondeur, diamètre, état et existence d'un branchement au droit du n° 91 <b>inconnus</b>.</p>
<h2>5. Fichiers</h2><ul>
<li>rasters/drone_aligned_img_drone-001.tif, drone_aligned_img_drone-002.tif (EPSG:2154, 0,05 m, bande alpha)</li>
<li>rasters/drone_orthomosaic_georef.tif — <b>assemblage de 2 rectifications 2D, pas une orthomosaïque</b></li>
<li>points_controle/points_controle_drone.csv / .geojson ; transformations/transformation_drone.json</li>
<li>rasters/annexe_pluviale_recalee_l93.tif ; vecteurs/reseau_pluvial_plan_PLU_emprise_l93.geojson ;
transformations/transformation_plan_pluvial.json ; points_controle/plan_pluvial_residus_batiments.csv</li>
<li>MNT/MNS : non calculables depuis le drone ; on utilise le LiDAR HD IGN (0,5 m).</li></ul>
<h2>6. Pour améliorer</h2><ul><li>Nouveau vol : ≥ 60 images, recouvrement 80/70 %, nadir + obliques, EXIF/GPS conservés ;
5 à 8 cibles au sol relevées au GNSS RTK (dont 2 de contrôle) → traitement OpenDroneMap/WebODM.</li>
<li>À défaut : 6 mesures au décamètre entre angles au sol (façades, clôtures) pour valider l'échelle locale.</li></ul>
</html>"""
    (REP / "rapport_recalage.html").write_text(html)
    print("rapport écrit")


if __name__ == "__main__":
    main()

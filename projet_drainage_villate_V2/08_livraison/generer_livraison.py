#!/usr/bin/env python3
"""Livraison : documents pour l'application web, manifeste SHA-256, index HTML, archive ZIP.

- copie plans/études/maquette/SIG dans 06_webapp/public/docs/ et écrit 06_webapp/public/data/documents.json
- 00_pilotage/manifest.json : liste de tous les livrables (taille, SHA-256, révision)
- 08_livraison/index_livrables.html ; 08_livraison/archive_livraison.zip (sans environnements ni node_modules)
"""
import datetime as dt
import hashlib
import html
import json
import pathlib
import shutil
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
LIV = ROOT / "08_livraison"
DOCS = ROOT / "06_webapp" / "public" / "docs"
DATA = ROOT / "06_webapp" / "public" / "data"
M = json.loads((ROOT / "03_freecad/parametres/modele_donnees.json").read_text())
REV = M["revision"]
DATE = dt.date.today().isoformat()
EXCLU = (".venv", "node_modules", ".venv_test", "__pycache__", ".pytest_cache", "archive_livraison.zip")


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def cp(src, dst):
    """Copie du contenu seul (sans les droits lecture seule des originaux), remplaçable aux exécutions suivantes."""
    dst = pathlib.Path(dst)
    if dst.is_dir():
        dst = dst / pathlib.Path(src).name
    if dst.exists():
        dst.unlink()
    shutil.copyfile(src, dst)


def docs_webapp():
    DOCS.mkdir(parents=True, exist_ok=True)
    idx = json.loads((ROOT / "04_plans/index_plans.json").read_text())
    out = dict(revision=REV, genere_le=DATE, plans=[], etudes=[], sources=[], sig=[], maquette=[])
    for p in idx["plans"]:
        src = ROOT / "04_plans" / p["fichier"]
        cp(src, DOCS / p["fichier"])
        png = ROOT / "07_verification/controle_plans" / p["fichier"].replace(".pdf", ".png")
        if png.exists():
            cp(png, DOCS / png.name)
        out["plans"].append(dict(titre=f"{p['num']} — {p['titre']}", fichier=f"docs/{p['fichier']}",
                                 apercu=f"docs/{png.name}" if png.exists() else None, type="pdf",
                                 description=f"{p['sous_titre']} — échelle {p['echelle']}", date=idx["date"], disponible=True))
    for f, t, d in (("05_etudes/dossier_avant_projet.pdf", "Dossier d'avant-projet", "diagnostic, variantes, note hydraulique, extraits"),
                    ("05_etudes/diagnostic_et_variantes.pdf", "Diagnostic et variantes", "synthèse, risques, réglementation, comparaison"),
                    ("05_etudes/note_hydraulique.pdf", "Note hydraulique", "fils d'eau, faisabilité, débits, sensibilité"),
                    ("05_etudes/references_reglementaires.md", "Références réglementaires vérifiées", "97 références, pages et citations"),
                    ("05_etudes/references_reglementaires.csv", "Références réglementaires (CSV)", "tableau"),
                    ("05_etudes/nomenclature.csv", "Nomenclature (CSV)", "par ID et variante"),
                    ("05_etudes/quantitatif.xlsx", "Quantitatif (Excel)", "synthèse, nomenclature, calculs"),
                    ("05_etudes/dossier_demande_SAGe/lettre_demande_SAGe_BROUILLON.pdf", "Demande au SAGe (BROUILLON non envoyé)", "à relire et signer"),
                    ("02_sig_photogrammetrie/rapports/rapport_recalage.html", "Rapport de recalage drone / plan pluvial", "méthode, RMSE, résidus"),
                    ("08_livraison/dossier_synthese.pdf", "Dossier de synthèse", "résumé exécutif"),
                    ("00_pilotage/questions_et_validations.md", "Questions et validations", "relevés, SAGe, études"),
                    ("00_pilotage/registre_risques.md", "Registre des risques", ""), ("00_pilotage/decision_log.md", "Journal des décisions", "")):
        p = ROOT / f
        if p.exists():
            cp(p, DOCS / p.name)
        out["etudes"].append(dict(titre=t, fichier=f"docs/{p.name}", type=p.suffix[1:], description=d, date=DATE, disponible=p.exists()))
    for f, t, d in (("03_freecad/Drainage_Villate.FCStd", "Maquette FreeCAD (FCStd)", "FreeCAD 1.1 — groupes 00 à 09, tableur Parametres"),
                    ("03_freecad/exports/Drainage_Villate.step", "Maquette STEP", "solides"),
                    ("03_freecad/exports/Drainage_Villate.glb", "Maquette glTF (GLB)", "visualisation web"),
                    ("03_freecad/parametres/parametres_projet.csv", "Paramètres du projet", "source des hypothèses"),
                    ("04_plans/sources_vectorielles/masse_existant_et_variantes_L93.dxf", "DXF plan de masse (Lambert-93)", "calques par variante")):
        p = ROOT / f
        if p.exists():
            cp(p, DOCS / p.name)
        out["maquette"].append(dict(titre=t, fichier=f"docs/{p.name}", type=p.suffix[1:], description=d, date=DATE, disponible=p.exists()))
    for f, t in (("02_sig_photogrammetrie/vecteurs/projet_villate.gpkg", "GeoPackage du projet (Lambert-93)"),
                 ("02_sig_photogrammetrie/rasters/drone_orthomosaic_georef.tif", "Drone rectifié 2D (GeoTIFF, illustratif)"),
                 ("02_sig_photogrammetrie/points_controle/points_controle_drone.csv", "Points de contrôle drone (CSV)"),
                 ("02_sig_photogrammetrie/transformations/transformation_drone.json", "Transformation drone (JSON)")):
        p = ROOT / f
        if p.exists():
            cp(p, DOCS / p.name)
        out["sig"].append(dict(titre=t, fichier=f"docs/{p.name}", type=p.suffix[1:], description="", date=DATE, disponible=p.exists()))
    src_meta = {"Reglement_Assainissement_SAGe.pdf": "Règlement de service d'assainissement — SAGe",
                "SAGe_Cahier_prescriptions_techniques_EP.pdf": "Cahier des prescriptions techniques EP — SAGe",
                "SAGe_Notice_raccordement.pdf": "Notice de raccordement 2025 — SAGe",
                "SAGe_Demande_raccordement_EP.pdf": "Formulaire de demande de raccordement EP — SAGe",
                "PLU_Villate_Reglement.pdf": "PLU Villate — règlement (02/06/2022)",
                "PLU_Villate_Annexe_pluviale_et_plan.pdf": "PLU Villate — annexe pluviale et plan (2018)",
                "PPR_Reglement_2008_cantons.pdf": "PPR retrait-gonflement — règlement (22/12/2008)",
                "PPR_Secheresse_Villate.pdf": "PPR sécheresse — carte Villate",
                "ATE_Manuel_pose_Batifibre.pdf": "ATE BATIFIBRE — manuel de pose (exemple fabricant)"}
    inv = {}
    import csv
    for r in csv.DictReader(open(ROOT / "00_pilotage/inventaire_sources.csv", encoding="utf-8"), delimiter=";"):
        inv[pathlib.Path(r["fichier"]).name] = r
    for name, t in src_meta.items():
        p = ROOT / "01_donnees_sources/documents" / name
        cp(p, DOCS / name)
        out["sources"].append(dict(titre=t, fichier=f"docs/{name}", type="pdf", description=inv.get(name, {}).get("provenance", ""),
                                   date=inv.get(name, {}).get("date", ""), disponible=True))
    out["sources"].append(dict(titre="Données IGN (ortho, LiDAR HD, cadastre, BD TOPO)", fichier=None, type="info",
                               description="© IGN – Géoplateforme, Licence Ouverte Etalab 2.0 ; détails : 00_pilotage/inventaire_sources.csv",
                               date="téléchargées le 20/12/2026", disponible=False))
    (DATA / "documents.json").write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


def fichiers_livrables():
    for p in sorted(ROOT.rglob("*")):
        if p.is_file() and not any(x in p.parts for x in EXCLU) and p.name != "archive_livraison.zip":
            yield p


def manifeste():
    items = [dict(fichier=str(p.relative_to(ROOT)), octets=p.stat().st_size, sha256=sha(p)) for p in fichiers_livrables()]
    man = dict(projet="Drainage périphérique — 91 av. des Platanes, Villate", revision=REV, date=DATE,
               statut="AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA — version 2", nb_fichiers=len(items), fichiers=items)
    (ROOT / "00_pilotage/manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False))
    return man


def index_html(man):
    groupes = {}
    for it in man["fichiers"]:
        groupes.setdefault(it["fichier"].split("/")[0], []).append(it)
    secs = []
    for g, its in groupes.items():
        rows = "".join(f"<tr><td><a href='../{html.escape(i['fichier'])}'>{html.escape(i['fichier'])}</a></td>"
                       f"<td style='text-align:right'>{i['octets'] / 1024:.0f} Ko</td><td><code>{i['sha256'][:16]}…</code></td></tr>"
                       for i in its)
        secs.append(f"<h2>{html.escape(g)} ({len(its)})</h2><table><tr><th>Fichier</th><th>Taille</th><th>SHA-256</th></tr>{rows}</table>")
    page = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Index des livrables</title><style>body{{font-family:system-ui,sans-serif;max-width:1100px;margin:2em auto;padding:0 16px;color:#222}}
table{{border-collapse:collapse;width:100%;font-size:13px}}td,th{{border-bottom:1px solid #ddd;padding:3px 6px;text-align:left}}
.b{{background:#fde2c8;border:2px solid #b23b00;padding:8px 12px;font-weight:bold;color:#7a2900}}a{{color:#1a4fb3}}</style></head><body>
<h1>Drainage — 91 avenue des Platanes, Villate — livrables {REV}</h1>
<p class="b">AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA ({DATE}). Autorisation SAGe non obtenue ; cotes du réseau public,
fondations, limites, perméabilité et nappe non relevées.</p>
<p><b>Version 2</b> : terrain = parcelle AC0268 seule (maisons jumelées), exutoire = pluvial présumé de l'impasse du Haumont (nord) ;
variantes A puisard d'infiltration, B branchement gravitaire, C puisard de relevage. La version 1 (AVP-0.1) est conservée dans
<code>../projet_drainage_villate/</code>.</p>
<p><b>Démarrer l'explorateur web :</b> <code>cd projet_drainage_villate/06_webapp && ./scripts_demarrage/demarrer.sh</code> puis ouvrir
<code>http://localhost:8765</code>. <b>Régénérer tout le projet :</b> <code>./regenerer_tout.sh</code>.</p>
<p>Points d'entrée : <a href="../README.md">README</a> · <a href="dossier_synthese.pdf">dossier de synthèse</a> ·
<a href="../05_etudes/dossier_avant_projet.pdf">dossier d'avant-projet</a> · <a href="../04_plans/">plans</a> ·
<a href="../03_freecad/Drainage_Villate.FCStd">maquette FreeCAD</a> · <a href="../07_verification/rapport_qualite.md">rapport qualité</a></p>
{''.join(secs)}</body></html>"""
    (LIV / "index_livrables.html").write_text(page, encoding="utf-8")


def archive():
    z = LIV / "archive_livraison.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in fichiers_livrables():
            zf.write(p, "projet_drainage_villate/" + str(p.relative_to(ROOT)))
    with zipfile.ZipFile(z) as zf:
        bad = zf.testzip()
    return z, bad


if __name__ == "__main__":
    d = docs_webapp()
    man = manifeste()
    index_html(man)
    z, bad = archive()
    print(f"documents web : {sum(len(v) for v in d.values() if isinstance(v, list))} ; manifeste : {man['nb_fichiers']} fichiers ; "
          f"archive {z.stat().st_size / 1e6:.1f} Mo, test ZIP : {'OK' if bad is None else 'ERREUR ' + bad}")

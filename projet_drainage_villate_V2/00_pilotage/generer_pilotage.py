#!/usr/bin/env python3
"""Inventaire des sources (avec provenance/licence/CRS/checksum) et table des hypothèses, générés depuis les métadonnées."""
import csv
import hashlib
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
P = ROOT / "00_pilotage"
SRC = ROOT / "01_donnees_sources"

URLS = {
    "Reglement_Assainissement_SAGe.pdf": "https://o-sage.fr/wp-content/uploads/2025/03/Reglement-Assainissement.pdf",
    "SAGe_Cahier_prescriptions_techniques_EP.pdf": "https://o-sage.fr/wp-content/uploads/2026/06/2023-Cahier-prescriptions-tech-Reseaux-Eaux-Pluviales-.pdf",
    "SAGe_Demande_raccordement_EP.pdf": "https://o-sage.fr/wp-content/uploads/2025/03/Demande-Raccordement-Eaux-Pluviales.pdf",
    "SAGe_Notice_raccordement.pdf": "https://o-sage.fr/wp-content/uploads/2025/03/Notice-de-raccordement-2025.pdf",
    "PLU_Villate_Reglement.pdf": "https://data.geopf.fr/annexes/gpu/documents/DU_31580/6c5119de45cdc03f0f68a4683914ab4e/31580_reglement_20220602.pdf",
    "PLU_Villate_Plan_zonage.pdf": "https://data.geopf.fr/annexes/gpu/documents/DU_31580/6c5119de45cdc03f0f68a4683914ab4e/31580_reglement_graphique_20220602.pdf",
    "PLU_Villate_Annexe_pluviale_et_plan.pdf": "https://data.geopf.fr/annexes/gpu/documents/DU_31580/6c5119de45cdc03f0f68a4683914ab4e/31580_info_lin_19_01_ep_20220602.pdf",
    "PPR_Secheresse_Villate.pdf": "https://data.geopf.fr/annexes/gpu/documents/DU_31580/6c5119de45cdc03f0f68a4683914ab4e/31580_info_surf_99_00_PPRsecheresse_20220602.pdf",
    "PPR_Reglement_2008_cantons.pdf": "https://www.portetgaronne.fr/wp-content/uploads/2022/02/Reglement-du-Plan-de-Prevention-des-Risques-Secheresse-PPRS.pdf",
    "ATE_Manuel_pose_Batifibre.pdf": "https://www.ate-drainage.com/documents/ATE_Manuel_de_pose_BATIFIBRE_drains_et_raccords.pdf",
    "Muretain_Reglement_voirie.pdf": "https://vivre.agglo-muretain.fr/images/5.Mobilites/voirie/20191217_MURETAIN_AGGLO_REGLEMENT_VOIRIE_VERSION_FINALE.pdf",
    "Muretain_Formulaire_permission_voirie.pdf": "https://vivre.agglo-muretain.fr/images/5.Mobilites/voirie/GDP_FORMULAIRE_DEMANDE_PERMISSION_VOIRIE.pdf",
    "address.json": "https://data.geopf.fr/geocodage/search?q=91%20avenue%20des%20Platanes%2031860%20Villate&limit=1",
    "parcelle.json": "API Carto IGN (cadastre), interrogation ponctuelle",
    "zonage.json": "API Carto IGN (GPU), interrogation ponctuelle",
}
ROLE = {
    "Reglement": "réglementation SAGe (admission, débit, anti-refoulement)", "Cahier": "prescriptions techniques EP (branchement)",
    "Demande": "formulaire de demande", "Notice": "procédure, délais", "PLU_Villate_Reglement": "règles d'urbanisme (EP, clôtures)",
    "zonage": "zonage PLU", "Annexe": "réseau pluvial présumé", "PPR": "risque argiles", "ATE": "exemple de produit",
    "Muretain": "voirie communale/communautaire (impasse du Haumont si confirmé)", "address": "géocodage BAN", "parcelle": "parcelle AC0268 (terrain du projet)",
    "Proposition": "étude initiale", "img_drone": "photos drone (privées)",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def role(name):
    for k, v in ROLE.items():
        if k in name:
            return v
    return "donnée géographique IGN"


def inventaire():
    rows = []
    for p in sorted(SRC.rglob("*")):
        if not p.is_file() or p.name.endswith(".metadata.json"):
            continue
        meta = {}
        mp = p.with_suffix(p.suffix + ".metadata.json")
        if mp.exists():
            meta = json.loads(mp.read_text())
        rel = p.relative_to(ROOT)
        if "donnees_sig_brutes" in str(rel):
            prov, lic = meta.get("url", "IGN Géoplateforme (WFS/WMS)")[:300], meta.get("licence", "Licence Ouverte Etalab 2.0 — IGN")
            date = meta.get("telecharge_le", "2026-12-20")
            crs = meta.get("crs", "EPSG:4326")
            qual = (f"résolution {meta['resolution_pixel_m']} m" if "resolution_pixel_m" in meta else
                    f"{meta.get('nb_objets', '?')} objets") + (f" ; {meta.get('referentiel_vertical', '')}" if meta.get("referentiel_vertical") else "")
            limites = meta.get("description", "")
            fmt = p.suffix[1:]
        elif "photos" in str(rel):
            prov, lic, date, crs, qual, limites, fmt = ("fourni par le propriétaire", "privé — ne pas diffuser", "date de vol inconnue",
                                                        "aucun (pas d'EXIF/GPS)", "2048×1152, grand angle, quasi nadiral",
                                                        "2 images seulement : pas de photogrammétrie possible", "jpg")
        else:
            prov = URLS.get(p.name, "fourni (dossier initial)")
            lic = ("documents administratifs publics" if p.suffix == ".pdf" and "ATE" not in p.name else
                   "document fabricant (usage de référence)" if "ATE" in p.name else "Licence Ouverte (API IGN)" if p.suffix == ".json" else "—")
            date, crs, qual, limites, fmt = ("téléchargé le 19/12/2026 (étude initiale)", "EPSG:4326" if p.suffix == ".json" else "—",
                                             "vérifié (voir references_reglementaires.md)" if p.suffix == ".pdf" else "—",
                                             "version en vigueur à confirmer auprès de l'émetteur" if p.suffix == ".pdf" else "", p.suffix[1:])
        rows.append(dict(fichier=str(rel), provenance=prov, date=date, licence=lic, format=fmt,
                         unite="m / NGF-IGN69" if "mnt" in p.name or "mns" in p.name else "m" if "donnees_sig" in str(rel) else "—",
                         crs=crs, qualite=qual, couverture="zone d'étude ±100 à ±450 m autour du n°91" if "donnees_sig" in str(rel) else "—",
                         limites=limites, role=role(p.name), sha256=sha(p)))
    with open(P / "inventaire_sources.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


def hypotheses():
    rows = []
    for r in csv.DictReader(open(ROOT / "03_freecad/parametres/parametres_projet.csv", encoding="utf-8"), delimiter=";"):
        if r["statut"] in ("HYPOTHESE", "SCENARIO", "INCONNU"):
            rows.append(dict(id="H-" + r["cle"], sujet=r["description"], valeur=f"{r['valeur']} {r['unite']}".strip(),
                             statut=r["statut"], source=r["source"], impact="régénération via ./regenerer_tout.sh",
                             levee_par="mesure / étude / réponse SAGe"))
    extra = [
        ("H-propriete", "Terrain du projet = parcelle AC0268 seule (591 m² cadastre, 583 m² SIG)", "—", "DOCUMENTE",
         "déclaration propriétaire 20/12/2026 + PCI Express", "emprise des travaux", "titre de propriété"),
        ("H-maisons_jumelees", "Maisons jumelées : maison du propriétaire = partie NO du bâti sur AC0268, partie sur AC0270 = maison voisine BATV-JUM (hors projet), côté D–E = mur mitoyen", "≈6,0 m de mur", "HYPOTHESE",
         "déclaration propriétaire + PCI (bâti coupé par la limite)", "reculs, risques en limite", "levé géomètre / bornage"),
        ("H-emprise_maison", "Emprise maison = partie du bâti PCI sur AC0268 (±0,5–1 m), toiture non modélisée", "106 m²", "DOCUMENTE", "PCI/BD TOPO", "reculs, ruissellement de toiture", "levé géomètre"),
        ("H-origine_eau", "Eaux d'origine pluviale (flaques après pluie), pas de nappe permanente", "—", "HYPOTHESE", "déclaration propriétaire", "admission SAGe, choix technique", "observation + sondage"),
        ("H-tn_lidar", "TN = MNT LiDAR HD", "±0,15 m", "DOCUMENTE", "IGN", "toutes les cotes", "levé ±2 cm"),
        ("H-statut_AC0131", "Parcelle AC0131 (aire goudronnée de l'impasse) déclarée publique par le propriétaire — rétrocession non vérifiée", "—", "A_VERIFIER",
         "déclaration propriétaire", "emplacement de BB, droit de passage du branchement (B, C)", "mairie / service du cadastre"),
        ("H-classement_impasse", "Impasse du Haumont (VOI-18) = voie communale ou communautaire (pas de classement départemental dans la BD TOPO)", "—", "HYPOTHESE",
         "BD TOPO (donnée IGN, hors corpus réglementaire)", "délais (45 j au lieu de 75 j), règlement de voirie Muretain", "mairie"),
        ("H-collecteur", "Pluvial présumé sous l'impasse du Haumont (trace_reseau_nord), raccordement au droit d'AC0268", "±5 m", "HYPOTHESE", "plan PLU 2018 recalé", "branchement BR1 (B, C)", "récolement SAGe / levé"),
        ("H-permeabilite_mesuree", "Perméabilité du sol au fond du puisard (TN−2,30 m) — NON MESURÉE", "—", "INCONNU", "à mesurer (Porchet/Matsuo)", "variante A (infiltration)", "essai de perméabilité"),
        ("H-nappe", "Niveau de la nappe (hautes eaux) — NON MESURÉ", "—", "INCONNU", "à mesurer", "variante A (≥ 1 m sous le fond), origine de l'eau", "sondage / piézomètre en saison humide"),
        ("H-sous_sol", "Sous-sol de profondeur inconnue (enveloppe 0–3 m non réaliste)", "—", "INCONNU", "propriétaire", "variante D, reculs", "relevé du plancher bas"),
    ]
    for e in extra:
        rows.append(dict(zip(["id", "sujet", "valeur", "statut", "source", "impact", "levee_par"], e)))
    with open(P / "assumptions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    return len(rows)


if __name__ == "__main__":
    print("inventaire", inventaire(), "fichiers ; hypothèses", hypotheses())

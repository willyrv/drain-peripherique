#!/usr/bin/env python3
"""Contrôle d'échelle des plans exportés : mesure dans le PDF du polygone de la maison (couleur de remplissage connue)
et comparaison à la longueur terrain de la façade sud-est F-E (24,30 m, emprise PCI). Vérifie aussi le format A3."""
import json
import math
import pathlib
import sys

import pymupdf

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = json.loads((ROOT / "03_freecad/parametres/modele_donnees.json").read_text())
S = M["maison"]["sommets"]
L_FE = math.dist(S["F"], S["E"])
PT_MM = 25.4 / 72
res = {}
ok = True
for nom, ech in (("P02_Masse_Existant", 200), ("P03_Masse_Projet_A", 200), ("P03_Masse_Projet_B", 200), ("P03_Masse_Projet_C", 200),
                 ("P04_Nivellement", 200), ("P08_Reseaux_Contraintes", 200), ("P09_Phasage_Metres", 200)):
    doc = pymupdf.open(ROOT / "04_plans" / f"{nom}.pdf")
    pg = doc[0]
    w, h = pg.rect.width * PT_MM, pg.rect.height * PT_MM
    best = None
    for d in pg.get_drawings():
        f = d.get("fill")
        if f and all(abs(a - b) < 0.02 for a, b in zip(f, (0.851, 0.820, 0.765))):
            pts = [it[1] for it in d["items"] if it[0] == "l"]
            segs = [math.dist(it[1], it[2]) * PT_MM for it in d["items"] if it[0] == "l"]
            if segs:
                best = max(segs)
    attendu = L_FE * 1000 / ech
    ecart = None if best is None else (best - attendu) / attendu * 100
    res[nom] = dict(format_mm=[round(w, 1), round(h, 1)], facade_FE_mesuree_mm=None if best is None else round(best, 2),
                    attendue_mm=round(attendu, 2), ecart_pct=None if ecart is None else round(ecart, 3))
    ok &= best is not None and abs(ecart) < 0.5 and abs(w - 420) < 1 and abs(h - 297) < 1
res["verdict"] = "OK (écart < 0,5 %)" if ok else "ÉCHEC"
(ROOT / "07_verification/controle_plans/controle_echelle.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, ensure_ascii=False, indent=0))
sys.exit(0 if ok else 1)

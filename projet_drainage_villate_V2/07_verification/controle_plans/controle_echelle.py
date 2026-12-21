#!/usr/bin/env python3
"""Contrôle d'échelle des plans exportés (révision V2) : mesure dans le PDF du polygone de la maison BAT-01 (couleur de
remplissage connue) et comparaison à la longueur terrain de la façade nord-ouest A–B (controles_geom.facade_NO_m, emprise PCI).
Les côtés mesurés sont appariés un à un aux côtés du polygone du modèle (même ordre de sommets) ; l'écart porte sur A–B
et l'écart maximal sur l'ensemble des côtés est aussi reporté. Vérifie aussi le format A3."""
import json
import math
import pathlib
import sys

import pymupdf

ROOT = pathlib.Path(__file__).resolve().parents[2]
M = json.loads((ROOT / "03_freecad/parametres/modele_donnees.json").read_text())
S = M["maison"]["sommets"]
L_AB = math.dist(S["A"], S["B"])
assert abs(L_AB - M["controles_geom"]["facade_NO_m"]) < 1e-6, "façade A–B incohérente avec controles_geom.facade_NO_m"
POLY = [tuple(p[:2]) for p in M["maison"]["polygone"]]
if POLY[0] == POLY[-1]:
    POLY = POLY[:-1]
N = len(POLY)
COTES = [math.dist(POLY[i], POLY[(i + 1) % N]) for i in range(N)]
# indice du côté A–B dans le polygone du modèle
IAB = next(i for i in range(N) if {POLY[i], POLY[(i + 1) % N]} == {tuple(S["A"]), tuple(S["B"])})
PT_MM = 25.4 / 72
FILL = (0.851, 0.820, 0.765)  # COL["maison"] = #d9d1c3
res = dict(reference=f"façade NO A–B = {L_AB:.3f} m (controles_geom.facade_NO_m)")
ok = True
for nom, ech in (("P02_Masse_Existant", 200), ("P03_Masse_Projet_A", 200), ("P03_Masse_Projet_B", 200), ("P03_Masse_Projet_C", 200),
                 ("P04_Nivellement", 200), ("P08_Reseaux_Contraintes", 200), ("P09_Phasage_Metres", 200)):
    doc = pymupdf.open(ROOT / "04_plans" / f"{nom}.pdf")
    pg = doc[0]
    w, h = pg.rect.width * PT_MM, pg.rect.height * PT_MM
    pts = None
    for d in pg.get_drawings():
        f = d.get("fill")
        if f and all(abs(a - b) < 0.02 for a, b in zip(f, FILL)):
            p = [d["items"][0][1]] + [it[2] for it in d["items"] if it[0] == "l"]
            if len(p) >= N:
                pts = p
    mes_ab, ecart, ecart_max = None, None, None
    if pts is not None:
        if math.dist(pts[0], pts[-1]) < 1e-3:
            pts = pts[:-1]
        mes = [math.dist(pts[i], pts[(i + 1) % len(pts)]) * PT_MM for i in range(len(pts))]
        if len(mes) == N:
            att = [c * 1000 / ech for c in COTES]
            # appariement cyclique (sens identique ou inversé)
            best = None
            for sens in (1, -1):
                for k in range(N):
                    idx = [((sens * i + k) % N) for i in range(N)] if sens == 1 else [((k - i - 1) % N) for i in range(N)]
                    err = max(abs(mes[idx[i]] - att[i]) / att[i] for i in range(N))
                    if best is None or err < best[0]:
                        best = (err, idx)
            ecart_max = best[0] * 100
            mes_ab = mes[best[1][IAB]]
            ecart = (mes_ab - att[IAB]) / att[IAB] * 100
    attendu = L_AB * 1000 / ech
    res[nom] = dict(format_mm=[round(w, 1), round(h, 1)], facade_AB_mesuree_mm=None if mes_ab is None else round(mes_ab, 2),
                    attendue_mm=round(attendu, 2), ecart_pct=None if ecart is None else round(ecart, 3),
                    ecart_max_tous_cotes_pct=None if ecart_max is None else round(ecart_max, 3))
    ok &= mes_ab is not None and abs(ecart) < 0.5 and abs(ecart_max) < 0.5 and abs(w - 420) < 1 and abs(h - 297) < 1
res["verdict"] = "OK (écart < 0,5 %)" if ok else "ÉCHEC"
(ROOT / "07_verification/controle_plans/controle_echelle.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
print(json.dumps(res, ensure_ascii=False, indent=0))
sys.exit(0 if ok else 1)

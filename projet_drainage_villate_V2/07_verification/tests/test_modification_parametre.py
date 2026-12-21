#!/usr/bin/env python3
"""Test de modification paramétrique dans une COPIE (le modèle de référence AVP-0.2 n'est pas touché).

Copie le code + données nécessaires dans un dossier temporaire, change recul_drain_facade 2,00 -> 2,50 m
et pente_collecteur 1 % -> 1,5 %, régénère conception + FreeCAD + métrés, et compare au modèle de référence.
"""
import csv
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
FC = os.environ.get("FREECADCMD", os.path.expanduser("~/.local/bin/freecadcmd"))


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="villate_param_"))
    for d in ("villate", "03_freecad/generation", "03_freecad/parametres", "02_sig_photogrammetrie/vecteurs"):
        shutil.copytree(ROOT / d, tmp / d)
    (tmp / "01_donnees_sources").mkdir()
    os.symlink(ROOT / "01_donnees_sources" / "donnees_sig_brutes", tmp / "01_donnees_sources" / "donnees_sig_brutes")
    for d in ("06_webapp/public/data", "05_etudes"):
        (tmp / d).mkdir(parents=True)
    pf = tmp / "03_freecad" / "parametres" / "parametres_projet.csv"
    rows = list(csv.DictReader(open(pf, encoding="utf-8"), delimiter=";"))
    for r in rows:
        if r["cle"] == "recul_drain_facade":
            r["valeur"] = "2.50"
        if r["cle"] == "pente_collecteur":
            r["valeur"] = "0.015"
        if r["cle"] == "revision":
            r["valeur"] = "TEST-PARAM"
    with open(pf, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    py = str(ROOT / ".venv" / "bin" / "python")
    subprocess.run([py, str(tmp / "03_freecad/generation/regenerer_donnees.py")], check=True, capture_output=True)
    out = subprocess.run([FC, str(tmp / "03_freecad/generation/generer_maquette.py")], capture_output=True, text=True,
                         env=dict(os.environ, VILLATE_OUT=str(tmp / "03_freecad")))
    rap = json.loads((tmp / "03_freecad/exports/rapport_generation.json").read_text())
    ref = json.loads((ROOT / "03_freecad/parametres/modele_donnees.json").read_text())
    new = json.loads((tmp / "03_freecad/parametres/modele_donnees.json").read_text())

    def resume(m):
        d = m["variantes"]["B"]
        return {s["id"]: (s["longueur"], s["z_aval"], s["pente"]) for s in d["troncons"]}, d["faisabilite"]["cote_arrivee_branchement"]
    def ldr(m):  # longueur totale de drain (le nombre de tronçons DR1.x dépend de l'espacement des regards)
        return round(sum(s["longueur"] for s in m["variantes"]["B"]["troncons"] if s["type"] == "drain_perfore"), 3)
    r0, z0 = resume(ref)
    r1, z1 = resume(new)
    q0 = sum(float(r["quantite"]) for r in csv.DictReader(open(ROOT / "05_etudes/quantitatif.csv"), delimiter=";") if r["poste"] == "fouille" and r["variante"] == "B")
    q1 = sum(float(r["quantite"]) for r in csv.DictReader(open(tmp / "05_etudes/quantitatif.csv"), delimiter=";") if r["poste"] == "fouille" and r["variante"] == "B")
    res = dict(copie=str(tmp), modification="recul_drain_facade 2,00->2,50 m ; pente_collecteur 1,0->1,5 %",
               revision_copie=new["revision"], freecad=rap, fcstd_existe=(tmp / "03_freecad/Drainage_Villate.FCStd").exists(),
               step_existe=(tmp / "03_freecad/exports/Drainage_Villate.step").exists(),
               troncons_B={k: dict(reference=r0.get(k), modifie=r1.get(k)) for k in sorted(set(r0) | set(r1))},
               longueur_drain_B_m=dict(reference=ldr(ref), modifie=ldr(new)),
               cote_arrivee_branchement_B=dict(reference=z0, modifie=z1),
               volume_fouille_B_m3=dict(reference=round(q0, 2), modifie=round(q1, 2)),
               modele_reference_inchange=(ref["revision"] == "AVP-0.2"))
    ok = (res["fcstd_existe"] and not rap["geometries_invalides"] and not rap["objets_en_erreur"]
          and abs(r1["B-CP2"][2] - 0.015) < 0.002 and ldr(new) != ldr(ref) and z1 <= z0 + 1e-6)
    res["verdict"] = "OK" if ok else "ÉCHEC"
    (ROOT / "07_verification/tests/rapport_test_parametrique.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps({k: res[k] for k in ("verdict", "cote_arrivee_branchement_B", "volume_fouille_B_m3")}, ensure_ascii=False))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()

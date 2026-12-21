#!/usr/bin/env python3
"""Conversion documentée FreeCAD -> glTF binaire (GLB) pour la vue 3D web.

FreeCAD exporte headless un glTF sans couleurs ni métadonnées exploitables ; on part donc des maillages
tessellés par objet (exports/maillages_objets.json, écrits par generer_maquette.py) et on construit un GLB
avec trimesh : un nœud par objet, nommé par son ID, couleur/transparence conservées, métadonnées (groupe,
statut, type) en « extras ». Axes : glTF est Y-haut ; on écrit X=Est, Y=altitude relative, Z=-Nord
(conversion standard), avec altitude relative = Z_NGF - Z_REF (Z_REF = 168,0 m) pour garder des nombres
petits. L'application inverse cette conversion pour afficher les cotes NGF.
"""
import json
import pathlib

import numpy as np
import trimesh

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "03_freecad" / "exports" / "maillages_objets.json"
OUT = ROOT / "03_freecad" / "exports" / "Drainage_Villate.glb"
WEB = ROOT / "06_webapp" / "public" / "data" / "Drainage_Villate.glb"
Z_REF = 168.0


def conv(v):
    v = np.asarray(v, float)
    return np.c_[v[:, 0], v[:, 2] - Z_REF, -v[:, 1]]


def main():
    d = json.loads(SRC.read_text())
    sc = trimesh.Scene()
    index = []
    for o in d["objets"]:
        rgba = [int(255 * c) for c in o["couleur"]] + [int(255 * (1 - o["transparence"] / 100))]
        meta = dict(id=o["id"], groupe=o["groupe"], statut=o["statut"], type=o.get("type", ""), nom=o["nom"])
        if "f" in o:
            m = trimesh.Trimesh(conv(o["v"]), np.asarray(o["f"]), process=False)
            m.visual = trimesh.visual.ColorVisuals(m, face_colors=np.tile(rgba, (len(m.faces), 1)))
            m.metadata.update(meta)
            name = f"{o['groupe']}|{o['id']}|{o['nom']}"
            sc.add_geometry(m, node_name=name, geom_name=name)
        else:
            pts = conv(o["lignes"])
            if len(pts) < 2:
                continue
            path = trimesh.load_path(pts.reshape(-1, 2, 3))
            path.colors = np.tile(rgba, (len(path.entities), 1))
            name = f"{o['groupe']}|{o['id']}|{o['nom']}"
            sc.add_geometry(path, node_name=name, geom_name=name)
        index.append(dict(meta, noeud=name))
    sc.metadata["revision"] = d["revision"]
    glb = sc.export(file_type="glb")
    OUT.write_bytes(glb)
    WEB.parent.mkdir(parents=True, exist_ok=True)
    WEB.write_bytes(glb)
    (WEB.parent / "glb_index.json").write_text(json.dumps(dict(revision=d["revision"], z_ref=Z_REF,
                                                               axes="glTF: x=Est, y=Z-168, z=-Nord (m, repère local)",
                                                               objets=index), ensure_ascii=False))
    print("GLB", OUT.stat().st_size, "octets,", len(index), "objets")


if __name__ == "__main__":
    main()

"""Tests unitaires : calculs hydrauliques, transformations de coordonnées, invariants du modèle.

Lancement : .venv/bin/python -m pytest 07_verification/tests -q
"""
import json
import math
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from villate import hydraulique as hy  # noqa: E402
from villate import referentiel as rf  # noqa: E402

CAS = json.loads((pathlib.Path(__file__).with_name("cas_calcul.json")).read_text())


def test_pente_definition():
    assert hy.pente(167.50, 167.30, 20.0) == pytest.approx(0.01)
    assert hy.pente(167.30, 167.50, 20.0) < 0  # contre-pente détectable
    with pytest.raises(ValueError):
        hy.pente(1, 0, 0)


def test_un_pourcent_sur_20m():
    assert hy.fil_eau_aval(100.0, 20.0, 0.01) == pytest.approx(99.80)


def test_propagation_respecte_pente_et_profondeur():
    tn = [168.4, 168.1, 168.05]
    zin, zout = hy.propager_fils_eau(tn, [13.0, 13.0], 167.9, 0.005, 0.5, [0.02, 0.02, 0.02])
    for i in range(1, 3):
        assert tn[i] - zin[i] >= 0.5 - 1e-9
        assert (zout[i - 1] - zin[i]) / 13.0 >= 0.005 - 1e-9


def test_manning_plein_valeur_reference():
    # D=0,0936 m, I=1 %, K=100 -> Q = 100 * A * (D/4)^(2/3) * 0,1
    d = 0.0936
    q = hy.manning_strickler_plein(d, 0.01, 100)
    a = math.pi * d * d / 4
    assert q == pytest.approx(100 * a * (d / 4) ** (2 / 3) * 0.1, rel=1e-12)
    assert 0.005 < q < 0.006  # ~5,6 L/s


@pytest.mark.parametrize("cas", CAS["manning"])
def test_manning_cas_partages(cas):
    assert hy.manning_strickler_plein(cas["d"], cas["i"], cas["K"]) * 1000 == pytest.approx(cas["q_l_s"], rel=1e-3)


def test_remplissage_partiel_coherent():
    d, i, K = 0.0936, 0.01, 100
    qf = hy.manning_strickler_plein(d, i, K)
    yd, v = hy.remplissage_partiel(d, i, K, qf)
    assert 0.75 < yd < 0.9  # Q plein atteint avant la pleine section (max de Q vers y/D = 0,94)
    yd2, _ = hy.remplissage_partiel(d, i, K, qf * 0.1)
    assert 0.15 < yd2 < 0.35
    assert hy.remplissage_partiel(d, i, K, qf * 2)[0] == float("inf")


def test_rationnel_et_drain_distincts():
    q_ruis = hy.debit_rationnel(0.35, 120, 400)  # m3/s
    assert q_ruis == pytest.approx(0.35 * 120 / 3.6e6 * 400)
    q_drain = hy.debit_drain_ordre_grandeur(1e-7, 1.0, 0.5, 26)
    assert q_drain < q_ruis / 100  # en sol argileux, le drain ne « voit » qu'une faible fraction


def test_debit_fuite_indicatif():
    assert hy.debit_fuite(10, 591) == pytest.approx(0.591)
    assert hy.debit_fuite(5, 591) == pytest.approx(0.2955)


@pytest.mark.parametrize("cas", CAS["faisabilite"])
def test_faisabilite(cas):
    st, m = hy.faisabilite_gravitaire(cas["z_arrivee"], cas["z_collecteur"], cas["incertitude"])
    assert st == cas["statut"]


def test_unites():
    assert hy.mm(1.234) == pytest.approx(1234)
    assert hy.m(250) == pytest.approx(0.25)


def test_transformation_aller_retour():
    pts = [(568573.61, 6264445.07, 168.3), (568600.0, 6264400.0, 167.0), (568560.0, 6264430.0, 0)]
    for e, n, z in pts:
        x, y, zz = rf.l93_to_local_mm(e, n, z)
        e2, n2, z2 = rf.local_mm_to_l93(x, y, zz)
        assert abs(e2 - e) < 1e-6 and abs(n2 - n) < 1e-6 and abs(z2 - z) < 1e-9
        lon, lat = rf.l93_to_wgs(e, n)
        e3, n3 = rf.wgs_to_l93(lon, lat)
        assert math.hypot(e3 - e, n3 - n) < 1e-3  # erreur numérique PROJ < 1 mm


def test_point_ban_wgs84():
    lon, lat = rf.l93_to_wgs(rf.BAN_E, rf.BAN_N)
    assert lon == pytest.approx(1.376464, abs=2e-6) and lat == pytest.approx(43.466941, abs=2e-6)


@pytest.fixture(scope="module")
def modele():
    p = ROOT / "03_freecad" / "parametres" / "modele_donnees.json"
    if not p.exists():
        pytest.skip("modèle non généré")
    return json.loads(p.read_text())


def test_modele_ids_uniques_et_connexes(modele):
    for V, d in modele["variantes"].items():
        ids = [n["id"] for n in d["noeuds"]]
        assert len(ids) == len(set(ids))
        for s in d["troncons"]:
            assert s["de"] in ids and s["vers"] in ids
            assert s["id"].startswith(V + "-")
        # chaîne connexe de l'amont au collecteur
        nxt = {s["de"]: s["vers"] for s in d["troncons"]}
        cur, seen = f"{V}-RC1", 0
        while cur in nxt:
            cur = nxt[cur]
            seen += 1
        fin = f"{V}-PI" if d.get("exutoire") == "infiltration" else f"{V}-COLL"
        assert cur == fin and seen == len(d["troncons"])


# ----------------------------------------------------------------------------- V2 (AVP-0.2)
def _geo(modele):
    from shapely.geometry import LineString, Point, Polygon
    return Polygon(modele["propriete"]), LineString(modele["limite_mitoyenne"]), Point, LineString, Polygon


def test_v2_ouvrages_prives_dans_AC0268(modele):
    prop, _, Point, LineString, _ = _geo(modele)
    for V, d in modele["variantes"].items():
        for n in d["noeuds"]:
            if n["cle"] not in ("BB", "COLL"):
                assert prop.buffer(0.05).contains(Point(n["x"], n["y"])), n["id"]
            else:
                assert not prop.contains(Point(n["x"], n["y"])), f"{n['id']} doit être hors parcelle (domaine public)"


def test_v2_distance_limite_mitoyenne(modele):
    _, lim, Point, _, _ = _geo(modele)
    dmin = modele["parametres"]["distance_min_limite_mitoyenne"]["valeur"]
    for V, d in modele["variantes"].items():
        for n in d["noeuds"]:
            if n["cle"] not in ("BB", "COLL"):
                assert Point(n["x"], n["y"]).distance(lim) >= dmin - 0.05, n["id"]


def test_v2_puisard_infiltration_distances_et_vidange(modele):
    par = modele["parametres"]
    d = modele["variantes"]["A"]
    pi = next(n for n in d["noeuds"] if n["type"] == "puisard_infiltration")
    _, _, Point, _, Polygon = _geo(modele)
    for poly in (modele["maison"]["polygone"], modele["maison_voisine"]["polygone"]):
        assert Point(pi["x"], pi["y"]).distance(Polygon(poly)) >= par["distance_min_rejet_bati"]["valeur"]
    assert pi["distance_bati_m"] >= par["distance_min_rejet_bati"]["valeur"]
    assert pi["distance_limite_m"] >= par["distance_min_puisard_limite"]["valeur"]
    sim = d["faisabilite"]["simulation"]
    k = par["permeabilite_sol_scenario"]["valeur"]
    assert sim["duree_vidange_h"] == pytest.approx(pi["volume_utile_m3"] / (k * pi["surface_infiltration_m2"]) / 3600, rel=0.02)
    assert d["faisabilite"]["cote_arrivee_branchement"] is None
    if k < par["permeabilite_min_infiltration"]["valeur"]:
        assert sim["statut"] == "DEFAVORABLE"


def test_v2_exutoire_nord_impasse_du_haumont(modele):
    _, _, Point, LineString, _ = _geo(modele)
    imp, av, tr = LineString(modele["axe_impasse"]), LineString(modele["axe_rd56"]), LineString(modele["trace_reseau_nord"])
    for V in ("B", "C"):
        c = next(n for n in modele["variantes"][V]["noeuds"] if n["cle"] == "COLL")
        p = Point(c["x"], c["y"])
        assert p.distance(imp) < p.distance(av)
        assert p.distance(tr) < 0.01
        for s in modele["variantes"][V]["troncons"]:
            if s["type"] == "branchement_public":
                assert s["couverture_min"] >= modele["parametres"]["couverture_min_public"]["valeur"] - 0.005


def test_modele_pentes_et_profondeurs(modele):
    par = modele["parametres"]
    for V, d in modele["variantes"].items():
        for s in d["troncons"]:
            assert "COLLISION AVEC LE BÂTI" not in s["controles"], s["id"]
            if s["type"] == "refoulement":
                continue
            assert s["pente"] > 0, f"contre-pente {s['id']}"
            assert s["pente"] == pytest.approx((s["z_amont"] - s["z_aval"]) / s["longueur"], abs=1e-4)
            if s["type"] == "drain_perfore":
                assert s["profondeur_amont"] >= par["profondeur_min_drain"]["valeur"] - 0.16
            if s["type"] == "branchement_public":
                assert s["pente"] >= 0.01 - 0.0003


def test_jonctions_continues(modele):
    """Le fil d'eau d'entrée d'un regard = fil d'eau aval du tronçon entrant ; sortie <= entrée."""
    for V, d in modele["variantes"].items():
        nd = {n["id"]: n for n in d["noeuds"]}
        for s in d["troncons"]:
            b = nd[s["vers"]]
            if s["type"] != "refoulement" and "fe_entree" in b:
                assert b["fe_entree"] == pytest.approx(s["z_aval"], abs=2e-3), s["id"]
            if "fe_sortie" in b and "fe_entree" in b:
                assert b["fe_sortie"] <= b["fe_entree"] + 1e-6


def test_aucune_cote_publique_inventee(modele):
    assert modele["parametres"]["cote_fe_collecteur_public"]["valeur"] is None
    for V, d in modele["variantes"].items():
        assert d["faisabilite"]["reelle"]["statut"] == "INCONNU"
        assert "SIMULATION" in d["faisabilite"]["simulation"]["avertissement"]


def test_csv_parametres_bien_forme():
    lignes = (ROOT / "03_freecad" / "parametres" / "parametres_projet.csv").read_text(encoding="utf-8").splitlines()
    for i, l in enumerate(lignes, 1):
        assert l.count(";") == 5, f"ligne {i} : {l.count(';') + 1} champs (6 attendus) — pas de ';' dans les textes"

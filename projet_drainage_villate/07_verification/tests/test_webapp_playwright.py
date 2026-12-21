"""Test de l'Explorateur du projet (06_webapp) dans un vrai navigateur (Chrome système, Playwright).

Lancement (depuis la racine du projet) :
    06_webapp/.venv_test/bin/python 07_verification/tests/test_webapp_playwright.py

Le script démarre lui-même le serveur (scripts_demarrage/demarrer.sh) sur un port libre, exécute les
vérifications en 1440×900 puis 390×844, enregistre les captures dans 07_verification/captures_interface/
et arrête le serveur. Code de sortie 0 si toutes les vérifications passent.
"""
import json
import os
import pathlib
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parents[2]
WEBAPP = ROOT / "06_webapp"
CAPTURES = ROOT / "07_verification" / "captures_interface"
CAPTURES.mkdir(parents=True, exist_ok=True)
TELECH = pathlib.Path(os.environ.get("TMPDIR", "/tmp")) / "villate_webapp_test_telechargements"
TELECH.mkdir(parents=True, exist_ok=True)

resultats = []


def verifier(cond, msg):
    resultats.append((bool(cond), msg))
    print(("  OK    " if cond else "  ÉCHEC ") + msg, flush=True)
    return bool(cond)


def port_libre():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def demarrer_serveur():
    port = port_libre()
    env = dict(os.environ, PORT=str(port))
    proc = subprocess.Popen(["bash", str(WEBAPP / "scripts_demarrage" / "demarrer.sh")], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    url = f"http://127.0.0.1:{port}/"
    for _ in range(100):
        try:
            with urllib.request.urlopen(url + "index.html", timeout=1) as r:
                if r.status == 200:
                    return proc, url
        except Exception:
            time.sleep(0.1)
    proc.kill()
    raise RuntimeError("le serveur n'a pas démarré : " + proc.stdout.read().decode(errors="replace"))


def arreter_serveur(proc):
    try:
        os.killpg(proc.pid, signal.SIGTERM)
        proc.wait(timeout=5)
    except Exception:
        proc.kill()


class Surveillance:
    """Collecte erreurs console, exceptions et requêtes vers des hôtes externes (bloquées)."""

    def __init__(self, page, nom):
        self.nom = nom
        self.erreurs = []
        self.externes = []
        page.on("console", lambda m: self.erreurs.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: self.erreurs.append(f"pageerror: {e}"))

        def route(r):
            u = urlparse(r.request.url)
            # data:, blob: et ressources internes du navigateur (chrome-extension://, ex. visionneuse PDF) ne sont pas du réseau
            if u.scheme in ("data", "blob", "chrome-extension", "chrome") or u.hostname in ("127.0.0.1", "localhost"):
                r.continue_()
            else:
                self.externes.append(r.request.url)
                r.abort()

        page.route("**/*", route)

    def bloquantes(self):
        # aucune erreur n'est tolérée, hormis les avertissements WebGL du rendu logiciel (SwiftShader) en mode headless
        return [e for e in self.erreurs if "GPU stall" not in e and "GroupMarkerNotSet" not in e]


def attendre_carte(page):
    page.wait_for_selector("#carte[data-pret='1']", timeout=60000)
    page.wait_for_function("() => { const m = window.__explorateur.modules.carte?.map; return m && m.loaded() && m.areTilesLoaded(); }",
                           timeout=60000)
    page.wait_for_timeout(400)


def canvas_non_vide(page, selecteur):
    return page.evaluate("""(sel) => {
        const c = document.querySelector(sel); if (!c) return 0;
        const t = document.createElement('canvas'); t.width = 120; t.height = 80;
        const g = t.getContext('2d'); g.drawImage(c, 0, 0, 120, 80);
        const d = g.getImageData(0, 0, 120, 80).data; const s = new Set();
        for (let i = 0; i < d.length; i += 4) s.add((d[i] >> 3) + ',' + (d[i+1] >> 3) + ',' + (d[i+2] >> 3));
        return s.size; }""", selecteur)


def scenario_bureau(page, url, surv):
    print("\n== Bureau 1440×900 ==")
    page.goto(url + "#/synthese")
    page.wait_for_selector("body[data-pret='1']", timeout=30000)
    verifier("AVANT-PROJET — NON EXÉCUTOIRE — conception assistée par IA" in page.inner_text("#bandeau-avp"), "bandeau permanent AVP présent")
    txt = page.inner_text("#synthese-contenu")
    verifier("Métriques" in txt and "Données manquantes" in txt and "Autorisations" in txt, "synthèse : métriques, autorisations, données manquantes")
    verifier("AVP-0.1" in txt and "B2" in txt and "RD56" in txt, "synthèse : étape AVP-0.1, argiles B2, RD56")
    verifier("conforme" not in txt.lower().replace("non conforme", ""), "synthèse : aucun « conforme »")
    page.screenshot(path=str(CAPTURES / "01_synthese_bureau.png"))

    # ---------------- carte
    page.goto(url + "#/carte")
    attendre_carte(page)
    J = "window.__explorateur.modules.carte.map"
    verifier(page.evaluate(f"{J}.getLayoutProperty('parcelles-ligne','visibility')") == "visible", "carte : parcelles visibles par défaut")
    page.uncheck("#couche-parcelles")
    verifier(page.evaluate(f"{J}.getLayoutProperty('parcelles-ligne','visibility')") == "none", "carte : décocher masque la couche parcelles")
    page.check("#couche-parcelles")
    verifier(page.evaluate(f"{J}.getLayoutProperty('parcelles-ligne','visibility')") == "visible", "carte : recocher réaffiche la couche")
    page.check("#couche-mnt_lidar")
    verifier(page.evaluate(f"{J}.getLayoutProperty('r-mnt_lidar','visibility')") == "visible", "carte : raster MNT activable")
    page.uncheck("#couche-mnt_lidar")
    page.fill("#opacite-ortho_ign_2025", "40")
    page.dispatch_event("#opacite-ortho_ign_2025", "input")
    verifier(abs(page.evaluate(f"{J}.getPaintProperty('r-ortho_ign_2025','raster-opacity')") - 0.4) < 1e-6, "carte : curseur d'opacité appliqué (0,4)")
    page.fill("#opacite-ortho_ign_2025", "100")
    page.dispatch_event("#opacite-ortho_ign_2025", "input")
    verifier("⚠" in page.inner_text("#liste-couches") and "Illustratif" in page.inner_text("#liste-couches"), "carte : couches faible précision signalées, drone « illustratif »")
    verifier("RMSE" in page.inner_text("#recalage-panneau") or "RMSE" in page.inner_html("#recalage-panneau"), "carte : panneau RMSE du recalage")
    page.check("#couche-recalage")
    page.wait_for_timeout(300)
    n_rec = page.evaluate(f"{J}.queryRenderedFeatures({{layers:['recalage-cercle']}}).length")
    verifier(n_rec > 0, f"carte : points de recalage affichés ({n_rec})")
    page.uncheck("#couche-recalage")
    verifier(page.locator(".etiquette-presume").count() > 0, "carte : étiquettes « présumé » sur le réseau EP public")
    dash = page.evaluate(f"{J}.getPaintProperty('reseau-ligne','line-dasharray')")
    verifier(bool(dash), "carte : réseau public en pointillés")

    # swipe
    page.check("#swipe-actif")
    page.wait_for_selector("#carte-swipe[data-pret='1']", timeout=30000)
    page.fill("#swipe-pos", "30")
    page.dispatch_event("#swipe-pos", "input")
    w = page.evaluate("document.getElementById('carte').clientWidth")
    clip = page.evaluate("document.getElementById('carte-swipe').style.clipPath")
    verifier(f"{round(0.3 * w)}px" in clip, f"carte : swipe découpe la couche drone ({clip})")
    verifier(page.evaluate(f"{J}.getLayoutProperty('r-drone_rectifie','visibility')") == "none", "carte : drone retiré de la carte gauche pendant le swipe")
    page.wait_for_timeout(800)
    page.screenshot(path=str(CAPTURES / "02b_carte_swipe_bureau.png"))
    page.uncheck("#swipe-actif")

    # variante
    page.click(".selecteur-variante button[data-variante='A']")
    page.wait_for_timeout(500)
    ids = page.evaluate(f"{J}.queryRenderedFeatures({{layers:['var-noeuds']}}).map(f => f.properties.id)")
    verifier(ids and all(i.startswith("A-") for i in ids), f"carte : variante A affichée ({len(ids)} nœuds)")
    page.click(".selecteur-variante button[data-variante='B']")
    page.wait_for_timeout(500)
    ids = page.evaluate(f"{J}.queryRenderedFeatures({{layers:['var-noeuds']}}).map(f => f.properties.id)")
    verifier(ids and all(i.startswith("B-") for i in ids), "carte : retour variante B")
    fl = page.evaluate(f"{J}.queryRenderedFeatures({{layers:['var-fleches']}}).length")
    verifier(fl > 0, f"carte : flèches de sens d'écoulement ({fl})")

    # clic sur un objet (nœud B-R1)
    pt = page.evaluate(f"""() => {{
        const m = {J};
        const f = m.queryRenderedFeatures({{layers:['var-noeuds']}}).find(x => x.properties.id === 'B-R2');
        const p = m.project(f.geometry.coordinates); return [p.x, p.y]; }}""")
    box = page.locator("#carte").bounding_box()
    page.mouse.click(box["x"] + pt[0], box["y"] + pt[1])
    page.wait_for_selector("#panneau:not([hidden])", timeout=5000)
    titre = page.inner_text("#panneau-titre")
    contenu = page.inner_text("#panneau-contenu")
    verifier(titre.startswith("B-"), f"carte : clic sur un objet ouvre le panneau ({titre})")
    verifier("Statut" in contenu and "Source" in contenu and "Incertitude" in contenu, "panneau : statut, source, incertitude")
    sel = page.evaluate(f"{J}.getSource('selection')._data.features?.[0]?.properties?.id")
    verifier(sel == titre, "carte : objet sélectionné surligné")
    # sélection programmatique d'un tronçon
    page.evaluate("window.__explorateur.selectionner('B-CP2', 'liste')")
    page.wait_for_timeout(200)
    verifier(page.inner_text("#panneau-titre") == "B-CP2" and "Contrôles" in page.inner_text("#panneau-contenu"), "panneau : tronçon B-CP2 avec contrôles")

    # coordonnées L93 + mesure
    page.mouse.move(box["x"] + 300, box["y"] + 300)
    verifier("E 568" in page.inner_text("#coords-l93"), "carte : coordonnées L93 du curseur")
    page.click("#mesure-distance")
    page.mouse.click(box["x"] + 200, box["y"] + 300)
    page.mouse.click(box["x"] + 500, box["y"] + 300)
    page.mouse.dblclick(box["x"] + 500, box["y"] + 450)
    page.wait_for_timeout(300)
    val = float(page.get_attribute("#mesure-resultat", "data-valeur") or 0)
    verifier(val > 1 and "m" in page.inner_text("#mesure-resultat"), f"carte : mesure de distance L93 ({val:.2f} m)")
    page.click("#mesure-surface")
    for dx, dy in ((200, 200), (450, 200), (450, 420)):
        page.mouse.click(box["x"] + dx, box["y"] + dy)
    page.mouse.dblclick(box["x"] + 200, box["y"] + 420)
    page.wait_for_timeout(300)
    val = float(page.get_attribute("#mesure-resultat", "data-valeur") or 0)
    verifier(val > 1 and "m²" in page.inner_text("#mesure-resultat"), f"carte : mesure de surface L93 ({val:.1f} m²)")
    page.click("#mesure-effacer")
    page.wait_for_timeout(500)
    page.screenshot(path=str(CAPTURES / "02_carte_bureau.png"))

    # ---------------- 3D
    page.goto(url + "#/3d")
    page.wait_for_selector("#scene3d[data-pret='1']", timeout=90000)
    page.wait_for_timeout(1000)
    nb = canvas_non_vide(page, "#scene3d canvas")
    verifier(nb > 20, f"3D : canevas non vide ({nb} teintes)")
    V3 = "window.__explorateur.modules.vue3d"
    g = page.evaluate(f"{V3}.groupesVisibles()")
    verifier("07_Variante_B" in g and "06_Variante_A" not in g and "08_Variante_C" not in g, "3D : seule la variante courante (B) est affichée")
    page.click("#v3-existant")
    g = page.evaluate(f"{V3}.groupesVisibles()")
    verifier(not any(x.startswith(("06_", "07_", "08_")) for x in g) and "02_Maison_Existant" in g, "3D : bascule « existant » masque les variantes")
    page.click("#v3-projet")
    page.click(".selecteur-variante button[data-variante='C']")
    page.wait_for_timeout(300)
    g = page.evaluate(f"{V3}.groupesVisibles()")
    verifier("08_Variante_C" in g and "07_Variante_B" not in g, "3D : changement de variante (C)")
    page.click(".selecteur-variante button[data-variante='B']")
    page.click("#v3-dessus")
    page.click("#v3-iso")
    page.click("#v3-recentrer")
    page.fill("#v3-op-bat", "30")
    page.dispatch_event("#v3-op-bat", "input")
    page.fill("#v3-op-ter", "20")
    page.dispatch_event("#v3-op-ter", "input")
    page.click("#v3-coupe-cp2")
    c = page.evaluate(f"{V3}.etatCoupe()")
    verifier(c["active"], "3D : coupe prédéfinie le long de B-CP2 active")
    page.fill("#v3-coupe-pos", "2")
    page.dispatch_event("#v3-coupe-pos", "input")
    c2 = page.evaluate(f"{V3}.etatCoupe()")
    verifier(abs(c2["constante"] - c["constante"]) > 1.5, "3D : position du plan de coupe réglable")
    page.click("#v3-coupe-facade")
    c3 = page.evaluate(f"{V3}.etatCoupe()")
    verifier(c3["active"] and c3["normale"] != c["normale"], "3D : coupe perpendiculaire à la façade NO")
    page.evaluate("window.__explorateur.selectionner('B-CP2', 'carte')")
    page.wait_for_timeout(300)
    verifier("B-CP2" in page.evaluate(f"{V3}.idsSurlignes()"), "3D : sélection synchronisée depuis la carte (B-CP2 surligné)")
    page.uncheck("#v3-coupe")
    page.click("#v3-dessus")
    page.wait_for_timeout(500)
    # clic dans la scène (raycaster) : vue de dessus, centre = maison/variante
    b3 = page.locator("#scene3d").bounding_box()
    trouve = None
    for fx, fy in ((0.5, 0.5), (0.45, 0.5), (0.55, 0.45), (0.4, 0.4), (0.6, 0.6), (0.5, 0.35), (0.35, 0.6)):
        page.mouse.click(b3["x"] + b3["width"] * fx, b3["y"] + b3["height"] * fy)
        page.wait_for_timeout(150)
        if not page.locator("#panneau").is_hidden():
            trouve = page.inner_text("#panneau-titre")
            break
    verifier(trouve is not None, f"3D : clic (raycaster) ouvre le panneau propriétés ({trouve})")
    if trouve:
        # la même sélection est reportée sur la carte (état partagé)
        page.goto(url + "#/carte")
        attendre_carte(page)
        sel = page.evaluate(f"{J}.getSource('selection')._data.features?.[0]?.properties?.id || null")
        page.goto(url + "#/3d")
        page.wait_for_timeout(500)
        verifier(sel is not None or not trouve.startswith(("A-", "B-", "C-")), f"sélection 3D → carte ({sel})")
    page.click("#v3-iso")
    page.wait_for_timeout(600)
    page.screenshot(path=str(CAPTURES / "03_vue3d_bureau.png"))

    # ---------------- profils + simulation
    page.goto(url + "#/profils")
    page.wait_for_selector("#sim-resultats[data-statut]", timeout=20000)
    verifier(page.locator("#profil-svg svg .regard").count() >= 6, "profils : chemin complet avec regards")
    verifier("Échelle" in page.inner_text("#profil-svg"), "profils : échelle H/V indiquée")
    verifier("SIMULATION — ne modifie pas le modèle approuvé" in page.inner_text(".bandeau-simulation"), "profils : bandeau SIMULATION")
    st0 = page.get_attribute("#sim-resultats", "data-statut")
    verifier(st0 == "INCONNU", f"simulation : statut initial INCONNU (cote collecteur vide) ({st0})")
    page.fill("#sim-cote", "166.5")
    page.wait_for_timeout(200)
    st1 = page.get_attribute("#sim-resultats", "data-statut")
    verifier(st1 == "FAVORABLE_SOUS_RESERVE", f"simulation : cote 166,50 → {st1}")
    page.fill("#sim-cote", "167.6")
    page.wait_for_timeout(200)
    verifier(page.get_attribute("#sim-resultats", "data-statut") == "DEFAVORABLE", "simulation : cote 167,60 → DEFAVORABLE")
    cap0 = page.get_attribute("#sim-resultats", "data-capacite")
    z0 = page.get_attribute("#sim-resultats", "data-z-arrivee")
    page.fill("#sim-pente", "2")
    page.wait_for_timeout(200)
    cap1 = page.get_attribute("#sim-resultats", "data-capacite")
    z1 = page.get_attribute("#sim-resultats", "data-z-arrivee")
    verifier(cap0 != cap1 and z0 != z1, f"simulation : pente 2 % → capacités et arrivée recalculées ({z0} → {z1})")
    page.fill("#sim-debit-r", "15")
    page.dispatch_event("#sim-debit-r", "input")
    verifier("en charge" in page.inner_text("#sim-resultats") or "mise en charge" in page.inner_text("#sim-resultats"), "simulation : mise en charge détectée à 15 L/s")
    verifier(page.locator("#profil-svg .fe-sim").count() > 0, "profils : fil d'eau simulé superposé")
    verifier("conforme" not in page.inner_text("#vue-profils").lower(), "simulation : aucun « conforme »")
    with page.expect_download() as dl:
        page.click("#sim-export")
    f = TELECH / dl.value.suggested_filename
    dl.value.save_as(f)
    j = json.loads(f.read_text(encoding="utf-8"))
    verifier(j["parametres"]["pente_collecteur"] == 0.02 and "SIMULATION" in j["avertissement"], f"simulation : export JSON ({f.name})")
    page.screenshot(path=str(CAPTURES / "04_profils_simulation_bureau.png"), full_page=False)
    page.click("#sim-reset")
    page.wait_for_timeout(200)
    verifier(page.get_attribute("#sim-resultats", "data-statut") == "INCONNU" and page.input_value("#sim-pente") == "1", "simulation : réinitialisation")
    page.select_option("#profil-choix", "B-CP2")
    page.wait_for_timeout(200)
    verifier(page.locator("#profil-svg svg .regard").count() == 2 and "B-CP2" in page.inner_text("#profil-tableau"), "profils : profil d'un tronçon (B-CP2)")
    page.evaluate("document.getElementById('principal').scrollTop = 0")
    page.screenshot(path=str(CAPTURES / "04b_profil_troncon_bureau.png"))

    # ---------------- comparateur
    page.goto(url + "#/variantes")
    page.wait_for_selector(".comparateur", timeout=10000)
    t = page.inner_text("#variantes-contenu")
    verifier(all(f"Variante {v}" in t for v in "ABC") and "Choix motivé conditionnel" in t, "comparateur : 3 variantes + choix motivé")
    verifier("autorisée" in t and "AUTORISE " not in t, "comparateur : aucune variante autorisée")
    page.screenshot(path=str(CAPTURES / "05_comparateur_bureau.png"), full_page=True)

    # ---------------- documents
    page.goto(url + "#/documents")
    page.wait_for_selector("#doc-plans", timeout=10000)
    verifier("Aucun plan référencé" in page.inner_text("#doc-plans") or page.locator(".fiche-doc").count() > 0, "documents : galerie ou état vide explicite")
    page.screenshot(path=str(CAPTURES / "06_documents_plans_bureau.png"))
    page.click("[data-onglet='nomenclature']")
    page.select_option("#nom-variante", "B")
    page.wait_for_timeout(200)
    lignes = page.locator("#nom-table tbody tr").count()
    verifier(lignes > 0 and all(x.startswith("B") for x in page.locator("#nom-table tbody tr td:first-child").all_inner_texts()), f"nomenclature : filtre variante B ({lignes} lignes)")
    page.select_option("#nom-poste", "ouvrage")
    page.wait_for_timeout(100)
    l2 = page.locator("#nom-table tbody tr").count()
    verifier(0 < l2 < lignes, f"nomenclature : filtre poste ({l2} lignes)")
    with page.expect_download() as dl:
        page.click("#nom-csv")
    f = TELECH / dl.value.suggested_filename
    dl.value.save_as(f)
    csv = f.read_text(encoding="utf-8-sig").strip().splitlines()
    verifier(len(csv) == l2 + 1 and csv[0].startswith("variante;id") and all(";ouvrage;" in x for x in csv[1:]), f"nomenclature : export CSV ({f.name}, {len(csv) - 1} lignes)")
    page.screenshot(path=str(CAPTURES / "06b_nomenclature_bureau.png"))
    page.click("[data-onglet='sources']")
    page.click("[data-onglet='checklist']")
    cases = page.locator("#doc-checklist input[data-cle]")
    verifier(cases.count() == 16, f"checklist : 8 relevés + 8 questions SAGe ({cases.count()})")
    page.check("#doc-checklist input[data-cle='q-admission']")
    page.reload()
    page.wait_for_selector("body[data-pret='1']")
    page.click("[data-onglet='checklist']")
    verifier(page.is_checked("#doc-checklist input[data-cle='q-admission']"), "checklist : case mémorisée après rechargement (localStorage)")
    page.screenshot(path=str(CAPTURES / "06c_checklist_bureau.png"))
    page.uncheck("#doc-checklist input[data-cle='q-admission']")

    page.goto(url + "#/aide")
    page.wait_for_timeout(200)
    verifier("Aide rapide" in page.inner_text("#vue-aide"), "aide : page affichée")
    page.screenshot(path=str(CAPTURES / "07_aide_bureau.png"))

    # impression : la navigation disparaît
    page.goto(url + "#/synthese")
    page.emulate_media(media="print")
    verifier(page.locator("#nav").is_hidden() and page.locator("#vue-synthese").is_visible(), "impression : fiche synthèse sans navigation")
    page.emulate_media(media="screen")


def scenario_mobile(page, url, surv):
    print("\n== Mobile 390×844 ==")
    page.goto(url + "#/synthese")
    page.wait_for_selector("body[data-pret='1']", timeout=30000)
    verifier(page.locator("#nav").bounding_box()["x"] < 0, "mobile : barre latérale repliée")
    debord = page.evaluate("document.getElementById('principal').scrollWidth - document.getElementById('principal').clientWidth")
    verifier(debord <= 1, f"mobile : pas de défilement horizontal (synthèse, {debord}px)")
    page.screenshot(path=str(CAPTURES / "10_mobile_synthese.png"))
    page.click("#btn-menu")
    page.wait_for_timeout(350)
    verifier(page.locator("#nav").bounding_box()["x"] >= 0, "mobile : menu ouvert par le bouton ☰")
    page.screenshot(path=str(CAPTURES / "11_mobile_menu.png"))
    page.click("#nav a[data-vue='carte']")
    attendre_carte(page)
    verifier(page.locator("#nav").bounding_box()["x"] < 0, "mobile : menu refermé après navigation")
    page.evaluate("window.__explorateur.selectionner('B-R1', 'liste')")
    page.wait_for_timeout(400)
    verifier(page.locator("#panneau").is_visible(), "mobile : panneau propriétés en feuille basse")
    page.screenshot(path=str(CAPTURES / "12_mobile_carte.png"))
    page.click("#panneau-fermer")
    page.goto(url + "#/3d")
    page.wait_for_selector("#scene3d[data-pret='1']", timeout=90000)
    page.wait_for_timeout(800)
    verifier(canvas_non_vide(page, "#scene3d canvas") > 20, "mobile : 3D affichée")
    page.screenshot(path=str(CAPTURES / "13_mobile_3d.png"))
    page.goto(url + "#/profils")
    page.wait_for_selector("#sim-resultats[data-statut]", timeout=20000)
    page.fill("#sim-cote", "166.5")
    page.wait_for_timeout(200)
    verifier(page.get_attribute("#sim-resultats", "data-statut") == "FAVORABLE_SOUS_RESERVE", "mobile : simulation fonctionnelle")
    debord = page.evaluate("document.getElementById('principal').scrollWidth - document.getElementById('principal').clientWidth")
    verifier(debord <= 1, f"mobile : pas de défilement horizontal (profils, {debord}px)")
    page.screenshot(path=str(CAPTURES / "14_mobile_profils.png"))
    page.goto(url + "#/variantes")
    page.wait_for_selector(".comparateur")
    page.screenshot(path=str(CAPTURES / "15_mobile_comparateur.png"))
    page.goto(url + "#/documents?checklist")
    page.wait_for_timeout(300)
    verifier(page.locator("#doc-checklist").is_visible(), "mobile : checklist accessible par lien direct")
    page.screenshot(path=str(CAPTURES / "16_mobile_checklist.png"))


def main():
    proc, url = demarrer_serveur()
    print(f"Serveur : {url}")
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch(channel="chrome", headless=True,
                                    args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
            for nom, vp, fn in (("bureau", {"width": 1440, "height": 900}, scenario_bureau),
                                ("mobile", {"width": 390, "height": 844}, scenario_mobile)):
                ctx = nav.new_context(viewport=vp, accept_downloads=True, device_scale_factor=1,
                                      is_mobile=(nom == "mobile"), has_touch=(nom == "mobile"))
                page = ctx.new_page()
                surv = Surveillance(page, nom)
                try:
                    fn(page, url, surv)
                except Exception as e:  # une exception = échec explicite, pas d'arrêt silencieux
                    verifier(False, f"{nom} : exception {type(e).__name__}: {e}")
                    page.screenshot(path=str(CAPTURES / f"ERREUR_{nom}.png"))
                bl = surv.bloquantes()
                verifier(not bl, f"{nom} : aucune erreur console bloquante" + (f" — {bl[:5]}" if bl else ""))
                verifier(not surv.externes, f"{nom} : aucune requête vers un hôte externe" + (f" — {surv.externes[:5]}" if surv.externes else ""))
                ctx.close()
            nav.close()
    finally:
        arreter_serveur(proc)
        print("Serveur arrêté.")
    ok = sum(1 for r, _ in resultats if r)
    print(f"\n{ok}/{len(resultats)} vérifications réussies.")
    return 0 if ok == len(resultats) else 1


if __name__ == "__main__":
    sys.exit(main())

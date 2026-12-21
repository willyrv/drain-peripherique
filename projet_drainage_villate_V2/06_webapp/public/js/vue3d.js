// vue3d.js — maquette 3D (GLB exporté de FreeCAD) : orbite, vues, existant/projet, variantes, transparences, coupe, sélection.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { etat, on, selectionner, esc, nf, COULEURS, enregistrerObjet } from './etat.js';

const GROUPE_VARIANTE = { A: '06_Variante_A', B: '07_Variante_B', C: '08_Variante_C' };
const Z_REF_DEFAUT = 168.0;

let renderer, scene, camera, controls, conteneur;
let modele = null;
const meshes = [];          // { obj, id, groupe }
const parGroupe = new Map();
let mode = 'projet';
let actif = false;
let besoinRendu = true;
const plan = new THREE.Plane(new THREE.Vector3(1, 0, 0), 0);
let zRef = Z_REF_DEFAUT;

const local3 = (x, y, z = zRef) => new THREE.Vector3(x, z - zRef, -y);

export async function init() {
  conteneur = document.getElementById('scene3d');
  const msg = document.getElementById('v3-message');
  msg.textContent = 'Chargement de la maquette 3D…';
  try {
    renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  } catch (e) {
    msg.innerHTML = `<span class="alerte alerte-erreur">WebGL indisponible dans ce navigateur : ${esc(e.message)}</span>`;
    return;
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.localClippingEnabled = false;
  renderer.clippingPlanes = [];
  conteneur.appendChild(renderer.domElement);
  scene = new THREE.Scene();
  scene.background = new THREE.Color('#e9ece8');
  camera = new THREE.PerspectiveCamera(45, 1, 0.1, 2000);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x8a8a7a, 1.6));
  const sol = new THREE.DirectionalLight(0xffffff, 1.6);
  sol.position.set(-30, 60, 40);
  scene.add(sol);
  controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  controls.addEventListener('change', () => { besoinRendu = true; });
  new ResizeObserver(redimensionner).observe(conteneur);

  zRef = etat.donnees.glbIndex?.z_ref ?? Z_REF_DEFAUT;
  try {
    const gltf = await new GLTFLoader().loadAsync('data/Drainage_Villate.glb');
    modele = gltf.scene;
  } catch (e) {
    msg.innerHTML = `<span class="alerte alerte-erreur">Échec du chargement de <code>data/Drainage_Villate.glb</code> : ${esc(e.message || e)}</span>`;
    return;
  }
  preparerModele();
  scene.add(modele);
  msg.hidden = true;
  avertirRevision();
  brancherUI();
  appliquerVisibilites();
  appliquerOpacites();
  redimensionner();
  vueIso();
  on('variante', () => { appliquerVisibilites(); majSelection3D(etat.selection); });
  on('selection', majSelection3D);
  majSelection3D(etat.selection);
  conteneur.dataset.objets = String(meshes.length);
  conteneur.dataset.pret = '1';
  boucle();
}

/** Signale une maquette 3D d'une révision différente du modèle (ex. GLB pas encore régénéré). */
function avertirRevision() {
  const revG = etat.donnees.glbIndex?.revision;
  const revM = etat.donnees.modele?.revision;
  const el = document.getElementById('v3-avert-revision');
  if (!el) return;
  el.hidden = !(revG && revM && revG !== revM);
  if (!el.hidden) el.innerHTML = `Maquette 3D en révision <b>${esc(revG)}</b>, modèle en <b>${esc(revM)}</b> : la 3D n'est pas encore régénérée et peut ne pas correspondre aux variantes affichées ailleurs.`;
}

export function afficher() {
  actif = true;
  redimensionner();
  besoinRendu = true;
}

function boucle() {
  requestAnimationFrame(boucle);
  const visible = !document.getElementById('vue-3d').hidden;
  if (!visible) return;
  controls.update();
  if (besoinRendu) { renderer.render(scene, camera); besoinRendu = false; }
}

function redimensionner() {
  if (!renderer || !conteneur.clientWidth) return;
  const w = conteneur.clientWidth, h = conteneur.clientHeight || 400;
  renderer.setSize(w, h, false);
  renderer.domElement.style.width = '100%';
  renderer.domElement.style.height = '100%';
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  besoinRendu = true;
}

// ------------------------------------------------------------------ préparation
function identifier(o) {
  const ud = o.userData || {};
  if (ud.id && ud.groupe) return { id: ud.id, groupe: ud.groupe, statut: ud.statut };
  let n = o;
  while (n && !(n.name || '').includes('|')) n = n.parent;
  const [groupe, id] = (n?.name || '').split('|');
  // les noms sont « assainis » par three.js (points retirés) : on retrouve l'id via glb_index
  const idx = (etat.donnees.glbIndex?.objets || []).find((x) => x.noeud?.replace(/[.\s]/g, '') === (n?.name || '').replace(/[.\s]/g, ''));
  return { id: idx?.id || id, groupe: idx?.groupe || groupe };
}

function preparerModele() {
  modele.traverse((o) => {
    if (!o.isMesh && !o.isLine && !o.isLineSegments) return;
    const { id, groupe } = identifier(o);
    o.userData.id = id;
    o.userData.groupe = groupe;
    const mat = o.material.clone();
    if (o.isMesh) {
      mat.roughness = 0.85;
      mat.metalness = 0;
      mat.side = THREE.DoubleSide;
      mat.emissive = new THREE.Color(0x000000);
    }
    const col = o.geometry.getAttribute('color');
    let alphaMin = 1;
    if (col && col.itemSize === 4) for (let i = 0; i < col.count; i++) alphaMin = Math.min(alphaMin, col.getW(i));
    o.userData.alphaVertex = alphaMin;
    if (alphaMin < 0.99) { mat.transparent = true; mat.depthWrite = false; }
    if (groupe === '01_Terrain') o.renderOrder = 2;
    if (id === 'BAT-01-SS') o.renderOrder = 3;
    o.userData.couleurBase = mat.color.clone();
    o.material = mat;
    meshes.push({ obj: o, id, groupe });
    if (!parGroupe.has(groupe)) parGroupe.set(groupe, []);
    parGroupe.get(groupe).push(o);
    if (id && !id.startsWith('TR-') && !id.startsWith('FL-')) enregistrerObjet(id, { id, groupe }, `3D : ${groupe}`);
  });
}

// ------------------------------------------------------------------ visibilité / opacité
function appliquerVisibilites() {
  const V = etat.variante;
  document.getElementById('v3-var').textContent = V;
  const coche = (id) => document.getElementById(id).checked;
  for (const [g, objs] of parGroupe) {
    let vis = true;
    if (g.startsWith('06_') || g.startsWith('07_') || g.startsWith('08_')) vis = mode === 'projet' && g === GROUPE_VARIANTE[V];
    else if (g === '03_Parcelle') vis = coche('v3-parcelles');
    else if (g === '04_Reseaux_Existants') vis = coche('v3-reseaux');
    else if (g === '05_Contraintes') vis = coche('v3-contraintes');
    objs.forEach((o) => { o.visible = vis; });
  }
  document.getElementById('v3-existant').setAttribute('aria-pressed', String(mode === 'existant'));
  document.getElementById('v3-projet').setAttribute('aria-pressed', String(mode === 'projet'));
  besoinRendu = true;
}

function appliquerOpacites() {
  const ob = Number(document.getElementById('v3-op-bat').value) / 100;
  const ot = Number(document.getElementById('v3-op-ter').value) / 100;
  for (const o of parGroupe.get('02_Maison_Existant') || []) {
    if (o.userData.id === 'BAT-01-SS') continue; // enveloppe d'incertitude : transparence propre
    regler(o, ob);
  }
  for (const o of parGroupe.get('01_Terrain') || []) regler(o, ot);
  besoinRendu = true;
}

function regler(o, op) {
  const m = o.material;
  m.opacity = op;
  m.transparent = op < 0.999 || o.userData.alphaVertex < 0.99;
  m.depthWrite = op >= 0.999 && o.userData.alphaVertex >= 0.99;
  m.needsUpdate = true;
}

// ------------------------------------------------------------------ caméra
function boiteUtile() {
  const b = new THREE.Box3();
  for (const g of ['02_Maison_Existant', GROUPE_VARIANTE[etat.variante]]) for (const o of parGroupe.get(g) || []) b.expandByObject(o);
  if (b.isEmpty()) b.setFromObject(modele);
  return b;
}

function cadrer(direction) {
  const b = boiteUtile();
  const c = b.getCenter(new THREE.Vector3());
  const r = b.getSize(new THREE.Vector3()).length() / 2;
  const d = r / Math.sin((camera.fov * Math.PI) / 360) * 0.85;
  camera.position.copy(c).add(direction.clone().normalize().multiplyScalar(d));
  controls.target.copy(c);
  camera.near = Math.max(0.05, d / 200);
  camera.far = d * 20;
  camera.updateProjectionMatrix();
  controls.update();
  besoinRendu = true;
}
const vueDessus = () => cadrer(new THREE.Vector3(0, 1, 0.0001));
const vueIso = () => cadrer(new THREE.Vector3(1, 0.9, 1));
function recentrer() {
  const dir = camera.position.clone().sub(controls.target);
  cadrer(dir.lengthSq() > 0 ? dir : new THREE.Vector3(1, 0.9, 1));
}

// ------------------------------------------------------------------ coupe
function definitionCoupe(type) {
  const m = etat.donnees.modele;
  if (type === 'ns') return { n: new THREE.Vector3(1, 0, 0), p0: local3(0, 0), lib: 'Plan Nord-Sud, position = x local (m Est)' };
  if (type === 'eo') return { n: new THREE.Vector3(0, 0, -1), p0: local3(0, 0), lib: 'Plan Est-Ouest, position = y local (m Nord)' };
  if (type === 'cp2') {
    // B-CP2 relie R3 à R2 (vers l'impasse du Haumont en V2) ; repli : tout tronçon R3 → R2 d'une autre variante
    const cle = (v, id) => v?.noeuds?.find((n) => n.id === id)?.cle;
    let t = m?.variantes?.B?.troncons?.find((x) => x.id === 'B-CP2');
    if (!t?.geom_local) {
      for (const v of Object.values(m?.variantes || {})) {
        t = v.troncons.find((x) => cle(v, x.de) === 'R3' && cle(v, x.vers) === 'R2' && x.geom_local);
        if (t) break;
      }
    }
    if (!t?.geom_local) return null;
    const [[x1, y1], [x2, y2]] = t.geom_local;
    if (Math.hypot(x2 - x1, y2 - y1) < 1e-6) return null;
    const d = new THREE.Vector3(x2 - x1, 0, -(y2 - y1)).normalize();
    return { n: new THREE.Vector3(-d.z, 0, d.x), p0: local3(x1, y1), lib: `Plan vertical contenant ${t.id} (R3 → R2)` };
  }
  if (type === 'facade') {
    const S = m?.maison?.sommets;
    if (!S?.A || !S?.B) return null;
    const d = new THREE.Vector3(S.B[0] - S.A[0], 0, -(S.B[1] - S.A[1])).normalize();
    return { n: d, p0: local3((S.A[0] + S.B[0]) / 2, (S.A[1] + S.B[1]) / 2), lib: 'Plan vertical perpendiculaire à la façade NO (A–B), position le long de la façade' };
  }
  return null;
}

function appliquerCoupe() {
  const actifC = document.getElementById('v3-coupe').checked;
  const type = document.getElementById('v3-coupe-type').value;
  const pos = Number(document.getElementById('v3-coupe-pos').value);
  const inv = document.getElementById('v3-coupe-inverser').checked;
  document.getElementById('v3-coupe-val').textContent = `${nf(pos, 1)} m`;
  const def = definitionCoupe(type);
  if (!actifC || !def) {
    renderer.clippingPlanes = [];
    const lib = document.getElementById('v3-coupe-lib');
    if (lib) lib.textContent = actifC && !def ? 'Coupe indisponible : géométrie absente du modèle.' : '';
    besoinRendu = true;
    return;
  }
  const n = def.n.clone().multiplyScalar(inv ? -1 : 1);
  // plan : n·p + c = 0, déplacé de « pos » le long de la normale d'origine
  const origine = def.p0.clone().add(def.n.clone().multiplyScalar(pos));
  plan.set(n, -n.dot(origine));
  renderer.clippingPlanes = [plan];
  document.getElementById('v3-coupe-type').title = def.lib;
  const lib = document.getElementById('v3-coupe-lib');
  if (lib) lib.textContent = def.lib;
  besoinRendu = true;
}

function coupePredefinie(type) {
  document.getElementById('v3-coupe').checked = true;
  document.getElementById('v3-coupe-type').value = type;
  document.getElementById('v3-coupe-pos').value = 0;
  appliquerCoupe();
}

// ------------------------------------------------------------------ sélection
const idBase = (id) => String(id || '').replace(/^(TR|FL)-/, '');

function majSelection3D(sel) {
  const id = sel ? idBase(sel.id) : null;
  for (const { obj, id: oid } of meshes) {
    const s = id && idBase(oid) === id && !String(oid).startsWith('TR-');
    const m = obj.material;
    if (m.emissive) m.emissive.setHex(s ? 0xb08800 : 0x000000);
    else m.color.copy(s ? new THREE.Color(0xffd400) : obj.userData.couleurBase);
  }
  besoinRendu = true;
}

function brancherSelection() {
  const ray = new THREE.Raycaster();
  ray.params.Line.threshold = 0.3;
  let down = null;
  renderer.domElement.addEventListener('pointerdown', (e) => { down = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5 || e.button !== 0) return;
    const r = renderer.domElement.getBoundingClientRect();
    const v = new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    ray.setFromCamera(v, camera);
    const candidats = meshes.filter((m) => visibleReel(m.obj)).map((m) => m.obj);
    const hits = ray.intersectObjects(candidats, false)
      .filter((h) => !renderer.clippingPlanes.length || plan.distanceToPoint(h.point) >= 0)
      .filter((h) => !['TN-MNT', 'REF-ORIG'].includes(h.object.userData.id));
    // priorité aux objets du projet, puis bâti, puis le reste
    const rang = (h) => (h.object.userData.groupe?.match(/^0[678]_/) ? (String(h.object.userData.id).startsWith('TR-') ? 1 : 0) : 2);
    hits.sort((a, b) => rang(a) - rang(b) || a.distance - b.distance);
    const h = hits[0];
    selectionner(h ? idBase(h.object.userData.id) : null, '3d');
  });
}

function visibleReel(o) {
  let n = o;
  while (n) { if (!n.visible) return false; n = n.parent; }
  return true;
}

// ------------------------------------------------------------------ interface
function brancherUI() {
  document.getElementById('v3-dessus').addEventListener('click', vueDessus);
  document.getElementById('v3-iso').addEventListener('click', vueIso);
  document.getElementById('v3-recentrer').addEventListener('click', recentrer);
  document.getElementById('v3-existant').addEventListener('click', () => { mode = 'existant'; appliquerVisibilites(); });
  document.getElementById('v3-projet').addEventListener('click', () => { mode = 'projet'; appliquerVisibilites(); });
  ['v3-parcelles', 'v3-reseaux', 'v3-contraintes'].forEach((id) => document.getElementById(id).addEventListener('change', appliquerVisibilites));
  ['v3-op-bat', 'v3-op-ter'].forEach((id) => document.getElementById(id).addEventListener('input', appliquerOpacites));
  ['v3-coupe', 'v3-coupe-type', 'v3-coupe-inverser'].forEach((id) => document.getElementById(id).addEventListener('change', appliquerCoupe));
  document.getElementById('v3-coupe-pos').addEventListener('input', appliquerCoupe);
  document.getElementById('v3-coupe-cp2').addEventListener('click', () => coupePredefinie('cp2'));
  document.getElementById('v3-coupe-facade').addEventListener('click', () => coupePredefinie('facade'));
  brancherSelection();
  const sw = (c, a = 1) => `<span class="sw-point carre" style="background:${c};opacity:${a}"></span>`;
  document.getElementById('legende-3d').innerHTML = `<ul class="legende">
    <li>${sw(COULEURS.drain_perfore)} Drain perforé</li>
    <li>${sw(COULEURS.collecteur_prive)} Collecteur privé</li>
    <li>${sw(COULEURS.branchement_public)} Branchement public</li>
    <li>${sw(COULEURS.refoulement)} Refoulement (C)</li>
    <li>${sw('#3f3f3f')} Regards / ouvrages</li>
    <li>${sw('#99724c', 0.5)} Enveloppe de tranchée</li>
    <li>${sw('#e54c4c', 0.7)} Raccordement présumé (COLL) / <b>enveloppe sous-sol non mesurée</b></li>
    <li>${sw('#d8d1c1')} Maison (volume simplifié, sans toiture)</li>
    <li>${sw('#9eb284', 0.7)} Terrain MNT LiDAR (±0,15 m)</li>
    <li>${sw('#3372d8', 0.4)} Emprise EP public <b>présumé</b> (±5 m)</li>
    <li>${sw('#f2bf19')} Propriété (parcelle AC0268)</li>
    <li>${sw('#f27219', 0.4)} Contraintes (bande 2 m, bande mitoyenne, zone d'infiltration…)</li>
    <li>${sw('#ffd400')} Sélection</li></ul>
    <p class="note">Altitudes : y = Z<sub>NGF</sub> − ${nf(zRef, 1)} m. Repère local : x = Est, −z = Nord.</p>`;
}

/** Identifiants des objets 3D actuellement surlignés (contrôle / tests). */
export function idsSurlignes() {
  return meshes.filter(({ obj }) => (obj.material.emissive ? obj.material.emissive.getHex() !== 0 : !obj.material.color.equals(obj.userData.couleurBase)))
    .map(({ id }) => id);
}
/** Groupes 3D visibles (contrôle / tests). */
export function groupesVisibles() {
  return [...parGroupe].filter(([, objs]) => objs.some((o) => o.visible)).map(([g]) => g);
}
export const etatCoupe = () => ({ active: renderer?.clippingPlanes.length > 0, normale: plan.normal.toArray(), constante: plan.constant });

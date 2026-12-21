// carte.js — carte MapLibre (style local, sans tuiles externes), couches, swipe ortho/drone, mesures L93, sélection.
import {
  etat, on, selectionner, chargerJSON, esc, nf, enregistrerObjet, codeStatut, COULEURS, lireStockage, ecrireStockage,
} from './etat.js';
import { airePolygone, longueurPolyligne } from './calc.js';

/* global maplibregl, proj4 */
proj4.defs('EPSG:2154', '+proj=lcc +lat_0=46.5 +lon_0=3 +lat_1=49 +lat_2=44 +x_0=700000 +y_0=6600000 '
  + '+ellps=GRS80 +towgs84=0,0,0,0,0,0,0 +units=m +no_defs +type=crs');
export const versL93 = (lng, lat) => proj4('EPSG:4326', 'EPSG:2154', [lng, lat]);

export let map = null;
let carteSwipe = null;
const donnees = {}; // id de couche -> FeatureCollection
const marqueurs = { presume: [], noeuds: [], voisine: [], impasse: [] };
let modeMesure = null;
let ptsMesure = [];
let ptCurseur = null;

const STYLE_BASE = {
  version: 8,
  name: 'Fond neutre local',
  sources: {},
  layers: [{ id: 'fond', type: 'background', paint: { 'background-color': '#eceeea' } }],
};

// Couches vectorielles : fichier, rendu, visibilité par défaut, précision
const COUCHES_VECTEUR = [
  { id: 'parcelles', titre: 'Parcelles cadastrales', fichier: 'data/parcelles.geojson', visible: true, faible: true,
    note: 'PCI Express — non borné, ~0,5-1 m' },
  { id: 'propriete', titre: 'Propriété — parcelle AC0268 (terrain du projet)', fichier: 'data/propriete_presumee.geojson', visible: true,
    note: 'AC0268 seule (déclaration du propriétaire) ; limites non bornées' },
  { id: 'batiments', titre: 'Bâtiments voisins', fichier: 'data/batiments_voisins.geojson', visible: true, faible: true, note: 'PCI, ~0,5-1 m' },
  { id: 'maison_voisine', titre: 'Maison voisine jumelée (AC0270) — hors projet', fichier: null, visible: true, faible: true,
    note: 'BATV-JUM : partie du bâtiment cadastral sur AC0270, mur mitoyen sur la limite' },
  { id: 'maison', titre: 'Maison (emprise)', fichier: 'data/maison.geojson', visible: true, note: 'PCI ~0,5-1 m ; sous-sol non mesuré' },
  { id: 'voirie', titre: 'Axes de voirie (impasse du Haumont VOI-18 en évidence)', fichier: 'data/voirie_axes.geojson', visible: true,
    note: 'BD TOPO ; exutoire présumé sous l\'impasse du Haumont' },
  { id: 'reseau', titre: 'Réseau EP public — présumé', fichier: 'data/reseau_ep_public_presume.geojson', visible: true, faible: true,
    note: 'tracé schématique PLU 2018, ±5 m, profondeur inconnue' },
  { id: 'contraintes', titre: 'Contraintes (CT-01 à CT-04)', fichier: 'data/contraintes.geojson', visible: true,
    note: 'bande 2 m, limite avec l\'impasse, bande mitoyenne 1 m, zone admissible d\'infiltration' },
  { id: 'points_cotes', titre: 'Points cotés TN (LiDAR)', fichier: 'data/terrain_points_cotes.geojson', visible: false, faible: true,
    note: '±0,15 m, plus faible au pied du bâti' },
  { id: 'points_bas', titre: 'Points bas (MNT)', fichier: 'data/points_bas.geojson', visible: true, note: 'ESTIME — à confirmer sur site' },
  { id: 'recalage', titre: 'Points de contrôle du recalage drone', fichier: 'data_recalage/points_controle_drone.geojson', visible: false,
    faible: true, note: 'écarts au sol vs BD ORTHO', optionnel: true },
  { id: 'variante', titre: 'Variante courante (nœuds, tronçons, sens)', fichier: null, visible: true, note: 'PROJETE — avant-projet' },
];

const ORDRE_RASTERS = ['ortho_ign_contexte', 'plan_pluvial_plu', 'ortho_ign_2000_2005', 'ortho_ign_2025', 'mnt_lidar', 'drone_rectifie'];
const RASTERS_VISIBLES = ['ortho_ign_contexte', 'ortho_ign_2025'];

function rastersTries() {
  const r = etat.donnees.rasters || [];
  return [...r].sort((a, b) => ORDRE_RASTERS.indexOf(a.id) - ORDRE_RASTERS.indexOf(b.id));
}
const rasterFaible = (r) => ['ILLUSTRATIF', 'A_VERIFIER'].includes(codeStatut(r.statut)) || (r.resolution_m || 0) >= 0.5;

// ------------------------------------------------------------------ initialisation
export async function init() {
  const errEl = document.getElementById('carte-erreur');
  if (typeof maplibregl === 'undefined') {
    errEl.hidden = false;
    errEl.textContent = 'Bibliothèque MapLibre absente (public/vendor) : lancer « npm ci && npm run vendor » dans 06_webapp/source.';
    return;
  }
  // chargement des GeoJSON
  const resultats = await Promise.all(COUCHES_VECTEUR.filter((c) => c.fichier)
    .map(async (c) => [c, await chargerJSON(c.fichier, { optionnel: c.optionnel })]));
  const manquants = [];
  for (const [c, fc] of resultats) {
    if (fc) { donnees[c.id] = fc; preparer(c.id, fc, c.titre); } else manquants.push(c);
  }
  separerMaisonVoisine();
  for (const V of ['A', 'B', 'C']) {
    const [n, t] = await Promise.all([chargerJSON(`data/variante_${V}_noeuds.geojson`), chargerJSON(`data/variante_${V}_troncons.geojson`)]);
    donnees[`var_${V}_noeuds`] = n || vide();
    donnees[`var_${V}_troncons`] = t || vide();
    if (!n || !t) manquants.push({ titre: `variante ${V}`, fichier: `data/variante_${V}_*.geojson` });
    preparer(`var_${V}_noeuds`, donnees[`var_${V}_noeuds`], `Variante ${V} — nœuds`);
    preparer(`var_${V}_troncons`, donnees[`var_${V}_troncons`], `Variante ${V} — tronçons`);
  }
  const recal = await chargerJSON('data_recalage/transformation_drone.json', { optionnel: true });
  if (manquants.length) {
    errEl.hidden = false;
    errEl.innerHTML = `Couches non chargées : ${manquants.map((c) => `${esc(c.titre)} (<code>${esc(c.fichier)}</code>)`).join(', ')}.`
      + (manquants.some((c) => c.optionnel) ? ' Pour le recalage : lancer <code>scripts_demarrage/copier_donnees.sh</code>.' : '');
  }

  const centre = centreMaison();
  map = new maplibregl.Map({
    container: 'carte', style: STYLE_BASE, center: centre, zoom: 19.2, maxZoom: 23.5, minZoom: 14,
    attributionControl: false, preserveDrawingBuffer: true, fadeDuration: 0,
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), 'top-right');
  map.addControl(new maplibregl.ScaleControl({ unit: 'metric', maxWidth: 140 }), 'bottom-left');
  map.addControl(new maplibregl.AttributionControl({
    compact: true,
    customAttribution: [...new Set(rastersTries().map((r) => r.attribution))].concat(['Cadastre PCI Express / BD TOPO © IGN']).join(' · '),
  }), 'bottom-right');
  map.dragRotate.disable();
  map.touchZoomRotate.disableRotation();
  await new Promise((res) => map.on('load', res));

  ajouterRasters(map);
  ajouterVecteurs(map);
  construireListeCouches();
  construireLegende();
  rendreRecalage(recal);
  majVariante();
  brancherInteractions();
  brancherSwipe();
  brancherMesure();
  cadrerProjet();
  on('variante', majVariante);
  on('selection', majSelectionCarte);
  majSelectionCarte(etat.selection);
  document.getElementById('carte').dataset.pret = '1';
}

export function afficher() {
  if (map) {
    map.resize();
    carteSwipe?.resize();
    majPoigneeSwipe();
  }
}

const vide = () => ({ type: 'FeatureCollection', features: [] });

const ID_MAISON_VOISINE = 'BATV-JUM';
const ID_AXE_IMPASSE = 'VOI-18';
const estMulti = (t) => ['in', ['geometry-type'], ['literal', t === 'Polygon' ? ['Polygon', 'MultiPolygon'] : ['LineString', 'MultiLineString']]];

/** Coordonnées locales du modèle (m, origine E0/N0) → WGS84. */
function localVersWgs([x, y]) {
  const o = etat.donnees.modele?.transformation?.origine_locale_l93_m || [568560, 6264430];
  return proj4('EPSG:2154', 'EPSG:4326', [x + o[0], y + o[1]]);
}

/** Isole la maison jumelée voisine (BATV-JUM) des autres bâtiments ; repli sur modele.maison_voisine si absente du GeoJSON. */
function separerMaisonVoisine() {
  const bat = donnees.batiments;
  const jum = (bat?.features || []).filter((f) => f.properties?.id === ID_MAISON_VOISINE);
  if (bat) bat.features = bat.features.filter((f) => f.properties?.id !== ID_MAISON_VOISINE);
  if (!jum.length && etat.donnees.modele?.maison_voisine?.polygone) {
    const mv = etat.donnees.modele.maison_voisine;
    jum.push({ type: 'Feature', geometry: { type: 'Polygon', coordinates: [mv.polygone.map(localVersWgs)] },
      properties: { id: mv.id || ID_MAISON_VOISINE, statut: 'DOCUMENTE', source: 'modele_donnees.json (maison_voisine)' } });
  }
  const note = etat.donnees.modele?.maison_voisine?.note || 'maison jumelée voisine (AC0270) — hors projet';
  jum.forEach((f) => { Object.assign(f.properties, { nature: 'maison_voisine_hors_projet', note, _verif: false }); enregistrerObjet(f.properties.id, f.properties, 'Maison voisine (hors projet)'); });
  donnees.maison_voisine = jum.length ? { type: 'FeatureCollection', features: jum } : null;
}

/** Vue initiale : parcelle AC0268, maison voisine et ouvrages des trois variantes (le COLL est au nord-est de la maison). */
function cadrerProjet() {
  const feats = [donnees.propriete, donnees.maison, donnees.maison_voisine,
    ...['A', 'B', 'C'].map((V) => donnees[`var_${V}_noeuds`])].flatMap((fc) => fc?.features || []);
  const b = boundsDe({ features: feats });
  if (b) map.fitBounds(b, { padding: 50, duration: 0, maxZoom: 20.5 });
}

function preparer(id, fc, titre) {
  for (const f of fc.features || []) {
    const p = f.properties || (f.properties = {});
    p._verif = codeStatut(p.statut) === 'A_VERIFIER';
    if (p.id) enregistrerObjet(p.id, p, titre);
  }
  if (id === 'recalage') fc.features.forEach((f, i) => { f.properties.id = f.properties.id || `RCL-${f.properties.image}-${String(i).padStart(3, '0')}`; enregistrerObjet(f.properties.id, f.properties, titre); });
}

function centreMaison() {
  const c = etat.donnees.maison?.features?.[0]?.geometry?.coordinates?.[0];
  if (!c) return [1.3765, 43.46705];
  const s = c.reduce((a, p) => [a[0] + p[0], a[1] + p[1]], [0, 0]);
  return [s[0] / c.length, s[1] / c.length];
}

function boundsDe(fc) {
  if (!fc?.features?.length) return null;
  fc = { features: fc.features.filter((f) => f?.geometry?.coordinates) };
  if (!fc.features.length) return null;
  let minx = Infinity, miny = Infinity, maxx = -Infinity, maxy = -Infinity;
  const visiter = (c) => {
    if (typeof c[0] === 'number') { minx = Math.min(minx, c[0]); maxx = Math.max(maxx, c[0]); miny = Math.min(miny, c[1]); maxy = Math.max(maxy, c[1]); }
    else c.forEach(visiter);
  };
  fc.features.forEach((f) => visiter(f.geometry.coordinates));
  return [[minx, miny], [maxx, maxy]];
}

// ------------------------------------------------------------------ couches
function ajouterRasters(m, filtre = null) {
  for (const r of rastersTries()) {
    if (filtre && !filtre.includes(r.id)) continue;
    m.addSource(`r-${r.id}`, { type: 'image', url: r.fichier, coordinates: r.coins_wgs84 });
    const vis = filtre ? true : lireStockage(`villate.couche.${r.id}`, RASTERS_VISIBLES.includes(r.id));
    const op = filtre ? 1 : lireStockage(`villate.opacite.${r.id}`, r.id === 'drone_rectifie' ? 0.9 : 1);
    m.addLayer({
      id: `r-${r.id}`, type: 'raster', source: `r-${r.id}`,
      layout: { visibility: vis ? 'visible' : 'none' },
      paint: { 'raster-opacity': op, 'raster-fade-duration': 0 },
    });
  }
}

function imageFleche() {
  const w = 24, h = 24;
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  const g = c.getContext('2d');
  g.fillStyle = '#ffffff';
  g.strokeStyle = '#111';
  g.lineWidth = 1.5;
  g.beginPath(); g.moveTo(3, 5); g.lineTo(21, 12); g.lineTo(3, 19); g.lineTo(8, 12); g.closePath();
  g.fill(); g.stroke();
  return { width: w, height: h, data: new Uint8Array(g.getImageData(0, 0, w, h).data.buffer) };
}

const COULEUR_TYPE = ['match', ['get', 'type'],
  'drain_perfore', COULEURS.drain_perfore, 'collecteur_prive', COULEURS.collecteur_prive,
  'branchement_public', COULEURS.branchement_public, 'refoulement', COULEURS.refoulement, '#555'];

function ajouterCouchesVariante(m, prefixe = '') {
  m.addSource(`${prefixe}var-troncons`, { type: 'geojson', data: vide() });
  m.addSource(`${prefixe}var-noeuds`, { type: 'geojson', data: vide() });
  m.addLayer({ id: `${prefixe}var-troncons-halo`, type: 'line', source: `${prefixe}var-troncons`,
    paint: { 'line-color': '#ffffff', 'line-width': 7, 'line-opacity': 0.8 }, layout: { 'line-cap': 'round' } });
  m.addLayer({ id: `${prefixe}var-troncons`, type: 'line', source: `${prefixe}var-troncons`, filter: ['!', ['get', '_verif']],
    paint: { 'line-color': COULEUR_TYPE, 'line-width': 4 }, layout: { 'line-cap': 'round' } });
  m.addLayer({ id: `${prefixe}var-troncons-verif`, type: 'line', source: `${prefixe}var-troncons`, filter: ['get', '_verif'],
    paint: { 'line-color': COULEUR_TYPE, 'line-width': 4, 'line-dasharray': [2, 1.2] } });
  if (!m.hasImage('fleche')) m.addImage('fleche', imageFleche());
  m.addLayer({ id: `${prefixe}var-fleches`, type: 'symbol', source: `${prefixe}var-troncons`,
    layout: { 'symbol-placement': 'line-center', 'icon-image': 'fleche', 'icon-size': 0.75, 'icon-allow-overlap': true,
      'icon-ignore-placement': true, 'icon-rotation-alignment': 'map' } });
  m.addLayer({ id: `${prefixe}var-noeuds`, type: 'circle', source: `${prefixe}var-noeuds`,
    paint: {
      'circle-radius': ['case', ['==', ['get', 'cle'], 'COLL'], 6, ['==', ['get', 'type'], 'puisard_infiltration'], 8, 5],
      'circle-color': ['case', ['==', ['get', 'cle'], 'COLL'], '#ffffff', ['==', ['get', 'type'], 'puisard_infiltration'], '#1a7a3d', COULEURS.regard],
      'circle-stroke-color': ['case', ['get', '_verif'], '#e07b00', '#ffffff'],
      'circle-stroke-width': ['case', ['get', '_verif'], 2.5, 1.5],
    } });
}

function ajouterVecteurs(m) {
  const add = (id, data) => { if (!m.getSource(id)) m.addSource(id, { type: 'geojson', data: data || vide() }); };
  add('parcelles', donnees.parcelles);
  m.addLayer({ id: 'parcelles-fill', type: 'fill', source: 'parcelles', paint: { 'fill-color': '#ffffff', 'fill-opacity': 0.01 } });
  m.addLayer({ id: 'parcelles-ligne', type: 'line', source: 'parcelles', paint: { 'line-color': '#b8860b', 'line-width': 1 } });
  add('batiments', donnees.batiments);
  m.addLayer({ id: 'batiments-fill', type: 'fill', source: 'batiments', paint: { 'fill-color': '#9aa0a6', 'fill-opacity': 0.45, 'fill-outline-color': '#5f6368' } });
  add('maison_voisine', donnees.maison_voisine);
  m.addLayer({ id: 'maison_voisine-fill', type: 'fill', source: 'maison_voisine', paint: { 'fill-color': '#80868b', 'fill-opacity': 0.55 } });
  m.addLayer({ id: 'maison_voisine-ligne', type: 'line', source: 'maison_voisine', paint: { 'line-color': '#3c4043', 'line-width': 1.5, 'line-dasharray': [2, 1.5] } });
  add('reseau', donnees.reseau);
  m.addLayer({ id: 'reseau-fill', type: 'fill', source: 'reseau', paint: { 'fill-color': '#0e7c86', 'fill-opacity': 0.12 } });
  m.addLayer({ id: 'reseau-ligne', type: 'line', source: 'reseau', paint: { 'line-color': '#0e7c86', 'line-width': 1.6, 'line-dasharray': [0.6, 1.6] } });
  add('voirie', donnees.voirie);
  m.addLayer({ id: 'voirie-ligne', type: 'line', source: 'voirie', paint: { 'line-color': '#e8a33d', 'line-width': 2.5, 'line-opacity': 0.9 } });
  m.addLayer({ id: 'voirie-impasse-halo', type: 'line', source: 'voirie', filter: ['==', ['get', 'id'], ID_AXE_IMPASSE],
    paint: { 'line-color': '#ffffff', 'line-width': 9, 'line-opacity': 0.85 }, layout: { 'line-cap': 'round' } });
  m.addLayer({ id: 'voirie-impasse', type: 'line', source: 'voirie', filter: ['==', ['get', 'id'], ID_AXE_IMPASSE],
    paint: { 'line-color': '#c26a00', 'line-width': 5 }, layout: { 'line-cap': 'round' } });
  add('contraintes', donnees.contraintes);
  const COUL_CT = ['match', ['get', 'id'], 'CT-03', '#8e24aa', 'CT-04', '#1a7a3d', '#d93025'];
  m.addLayer({ id: 'contraintes-fill', type: 'fill', source: 'contraintes', filter: estMulti('Polygon'),
    paint: { 'fill-color': COUL_CT, 'fill-opacity': ['match', ['get', 'id'], 'CT-04', 0.16, 'CT-03', 0.22, 0.13] } });
  m.addLayer({ id: 'contraintes-ligne', type: 'line', source: 'contraintes',
    paint: { 'line-color': COUL_CT, 'line-width': ['case', estMulti('LineString'), 2.5, 1.2], 'line-dasharray': [3, 2] } });
  add('maison', donnees.maison);
  m.addLayer({ id: 'maison-fill', type: 'fill', source: 'maison', paint: { 'fill-color': '#c5563f', 'fill-opacity': 0.35 } });
  m.addLayer({ id: 'maison-ligne', type: 'line', source: 'maison', paint: { 'line-color': '#8c2f1d', 'line-width': 2 } });
  add('propriete', donnees.propriete);
  m.addLayer({ id: 'propriete-fill', type: 'fill', source: 'propriete', paint: { 'fill-color': '#e07b00', 'fill-opacity': 0.01 } });
  m.addLayer({ id: 'propriete-ligne', type: 'line', source: 'propriete', paint: { 'line-color': '#e07b00', 'line-width': 2.5, 'line-dasharray': [3, 2] } });
  add('points_cotes', donnees.points_cotes);
  m.addLayer({ id: 'points_cotes-cercle', type: 'circle', source: 'points_cotes',
    paint: { 'circle-radius': 2.5, 'circle-color': ['interpolate', ['linear'], ['get', 'z'], 167.5, '#2c7bb6', 168.0, '#ffffbf', 168.6, '#d7191c'],
      'circle-stroke-color': '#333', 'circle-stroke-width': 0.5 } });
  add('points_bas', donnees.points_bas);
  m.addLayer({ id: 'points_bas-cercle', type: 'circle', source: 'points_bas',
    paint: { 'circle-radius': 6, 'circle-color': '#2c7bb6', 'circle-opacity': 0.25, 'circle-stroke-color': '#2c7bb6', 'circle-stroke-width': 2 } });
  add('recalage', donnees.recalage);
  m.addLayer({ id: 'recalage-cercle', type: 'circle', source: 'recalage',
    paint: { 'circle-radius': 3.5, 'circle-color': ['match', ['get', 'role'], 'ajustement', '#1a73e8', 'controle_independant', '#f29900', '#888'],
      'circle-stroke-color': '#fff', 'circle-stroke-width': 0.8 } });
  ajouterCouchesVariante(m);
  // sélection
  m.addSource('selection', { type: 'geojson', data: vide() });
  m.addLayer({ id: 'sel-poly', type: 'line', source: 'selection', filter: estMulti('Polygon'),
    paint: { 'line-color': '#ffd400', 'line-width': 4 } });
  m.addLayer({ id: 'sel-ligne', type: 'line', source: 'selection', filter: estMulti('LineString'),
    paint: { 'line-color': '#ffd400', 'line-width': 9, 'line-opacity': 0.75 } }, 'var-troncons-halo');
  m.addLayer({ id: 'sel-point', type: 'circle', source: 'selection', filter: ['==', ['geometry-type'], 'Point'],
    paint: { 'circle-radius': 11, 'circle-color': 'rgba(0,0,0,0)', 'circle-stroke-color': '#ffd400', 'circle-stroke-width': 4 } });
  // mesure
  m.addSource('mesure', { type: 'geojson', data: vide() });
  m.addLayer({ id: 'mesure-fill', type: 'fill', source: 'mesure', filter: ['==', ['geometry-type'], 'Polygon'],
    paint: { 'fill-color': '#ff00aa', 'fill-opacity': 0.15 } });
  m.addLayer({ id: 'mesure-ligne', type: 'line', source: 'mesure', filter: ['!=', ['geometry-type'], 'Point'],
    paint: { 'line-color': '#ff00aa', 'line-width': 2.5, 'line-dasharray': [2, 1] } });
  m.addLayer({ id: 'mesure-pts', type: 'circle', source: 'mesure', filter: ['==', ['geometry-type'], 'Point'],
    paint: { 'circle-radius': 4, 'circle-color': '#fff', 'circle-stroke-color': '#ff00aa', 'circle-stroke-width': 2 } });

  // étiquettes HTML « présumé » (pas de polices distantes : marqueurs DOM)
  const fr = donnees.reseau?.features || [];
  fr.forEach((f, i) => {
    if (i % 6 !== 2) return;
    const c = boundsDe({ features: [f] });
    const el = document.createElement('div');
    el.className = 'etiquette-presume';
    el.textContent = 'EP public présumé';
    marqueurs.presume.push(new maplibregl.Marker({ element: el }).setLngLat([(c[0][0] + c[1][0]) / 2, (c[0][1] + c[1][1]) / 2]).addTo(m));
  });
  // étiquettes : maison voisine « hors projet », axe de l'impasse du Haumont
  for (const f of donnees.maison_voisine?.features || []) {
    const c = boundsDe({ features: [f] });
    const el = document.createElement('div');
    el.className = 'etiquette-hors-projet';
    el.textContent = 'Maison voisine — hors projet';
    marqueurs.voisine.push(new maplibregl.Marker({ element: el }).setLngLat([(c[0][0] + c[1][0]) / 2, (c[0][1] + c[1][1]) / 2]).addTo(m));
  }
  const axe = (donnees.voirie?.features || []).find((f) => f.properties?.id === ID_AXE_IMPASSE);
  if (axe) {
    const co = axe.geometry.type === 'LineString' ? axe.geometry.coordinates : axe.geometry.coordinates.flat();
    const el = document.createElement('div');
    el.className = 'etiquette-impasse';
    el.textContent = `Impasse du Haumont (${ID_AXE_IMPASSE})`;
    marqueurs.impasse.push(new maplibregl.Marker({ element: el }).setLngLat(co[Math.floor(co.length / 2)]).addTo(m));
  }
  for (const c of COUCHES_VECTEUR) appliquerVisibilite(c.id, lireStockage(`villate.couche.${c.id}`, c.visible));
}

const CALQUES = {
  parcelles: ['parcelles-fill', 'parcelles-ligne'],
  propriete: ['propriete-fill', 'propriete-ligne'],
  batiments: ['batiments-fill'],
  maison_voisine: ['maison_voisine-fill', 'maison_voisine-ligne'],
  maison: ['maison-fill', 'maison-ligne'],
  voirie: ['voirie-ligne', 'voirie-impasse-halo', 'voirie-impasse'],
  reseau: ['reseau-fill', 'reseau-ligne'],
  contraintes: ['contraintes-fill', 'contraintes-ligne'],
  points_cotes: ['points_cotes-cercle'],
  points_bas: ['points_bas-cercle'],
  recalage: ['recalage-cercle'],
  variante: ['var-troncons-halo', 'var-troncons', 'var-troncons-verif', 'var-fleches', 'var-noeuds'],
};
const CALQUES_CLIQUABLES = ['var-noeuds', 'var-troncons', 'var-troncons-verif', 'points_bas-cercle', 'recalage-cercle',
  'points_cotes-cercle', 'maison-fill', 'maison_voisine-fill', 'contraintes-fill', 'contraintes-ligne', 'reseau-fill', 'voirie-impasse', 'voirie-ligne', 'batiments-fill',
  'propriete-ligne', 'parcelles-fill'];

function appliquerVisibilite(id, vis) {
  const v = vis ? 'visible' : 'none';
  for (const l of CALQUES[id] || []) if (map.getLayer(l)) map.setLayoutProperty(l, 'visibility', v);
  if (id === 'reseau') marqueurs.presume.forEach((mk) => { mk.getElement().style.display = vis ? '' : 'none'; });
  if (id === 'variante') marqueurs.noeuds.forEach((mk) => { mk.getElement().style.display = vis ? '' : 'none'; });
  if (id === 'maison_voisine') marqueurs.voisine.forEach((mk) => { mk.getElement().style.display = vis ? '' : 'none'; });
  if (id === 'voirie') marqueurs.impasse.forEach((mk) => { mk.getElement().style.display = vis ? '' : 'none'; });
}

function construireListeCouches() {
  const el = document.getElementById('liste-couches');
  const rasters = rastersTries().slice().reverse();
  const vecteurs = COUCHES_VECTEUR.slice().reverse();
  el.innerHTML = `<h4>Données vectorielles</h4>${vecteurs.map((c) => `
    <div class="couche ${donnees[c.id] || c.id === 'variante' ? '' : 'indispo'}">
      <label class="ligne-case"><input type="checkbox" id="couche-${c.id}" data-couche="${c.id}"
        ${lireStockage(`villate.couche.${c.id}`, c.visible) ? 'checked' : ''} ${donnees[c.id] || c.id === 'variante' ? '' : 'disabled'}>
        ${esc(c.titre)}${c.faible ? ' <span class="faible" title="Faible précision">⚠</span>' : ''}</label>
      <div class="note">${esc(c.note)}${donnees[c.id] || c.id === 'variante' ? '' : ' — <b>non chargée</b>'}</div>
    </div>`).join('')}
    <h4>Images (rasters)</h4>${rasters.map((r) => `
    <div class="couche">
      <label class="ligne-case"><input type="checkbox" id="couche-${r.id}" data-raster="${r.id}"
        ${lireStockage(`villate.couche.${r.id}`, RASTERS_VISIBLES.includes(r.id)) ? 'checked' : ''}>
        ${esc(r.titre)}${rasterFaible(r) ? ' <span class="faible" title="Faible précision / illustratif">⚠</span>' : ''}</label>
      <label class="ligne-curseur petit">Opacité <input type="range" id="opacite-${r.id}" data-opacite="${r.id}" min="0" max="100"
        value="${Math.round(100 * lireStockage(`villate.opacite.${r.id}`, r.id === 'drone_rectifie' ? 0.9 : 1))}"></label>
      <div class="note">${esc(r.date)} · ${esc(r.precision)} · <span class="badge-mini">${esc(r.statut)}</span>
        ${r.id === 'drone_rectifie' ? '<br><b>Illustratif</b> : rectification 2D du sol, pas une orthophoto.' : ''}</div>
    </div>`).join('')}`;
  el.addEventListener('change', (e) => {
    const t = e.target;
    if (t.dataset.couche) { appliquerVisibilite(t.dataset.couche, t.checked); ecrireStockage(`villate.couche.${t.dataset.couche}`, t.checked); }
    if (t.dataset.raster) {
      const id = t.dataset.raster;
      ecrireStockage(`villate.couche.${id}`, t.checked);
      if (!(id === 'drone_rectifie' && swipeActif())) map.setLayoutProperty(`r-${id}`, 'visibility', t.checked ? 'visible' : 'none');
      if (id === 'drone_rectifie' && carteSwipe) carteSwipe.setLayoutProperty('r-drone_rectifie', 'visibility', t.checked ? 'visible' : 'none');
    }
  });
  el.addEventListener('input', (e) => {
    const id = e.target.dataset.opacite;
    if (!id) return;
    const v = Number(e.target.value) / 100;
    map.setPaintProperty(`r-${id}`, 'raster-opacity', v);
    if (id === 'drone_rectifie' && carteSwipe) carteSwipe.setPaintProperty('r-drone_rectifie', 'raster-opacity', v);
    ecrireStockage(`villate.opacite.${id}`, v);
  });
}

function construireLegende() {
  const sw = (c, dash = false, w = 4) => `<span class="sw-ligne" style="border-top:${w}px ${dash ? 'dashed' : 'solid'} ${c}"></span>`;
  document.getElementById('legende-carte').innerHTML = `
    <ul class="legende">
      <li>${sw(COULEURS.drain_perfore)} Drain perforé</li>
      <li>${sw(COULEURS.collecteur_prive)} Collecteur privé</li>
      <li>${sw(COULEURS.branchement_public)} Branchement public</li>
      <li>${sw(COULEURS.refoulement)} Refoulement (C)</li>
      <li><span class="sw-point" style="background:${COULEURS.regard}"></span> Regard / ouvrage</li>
      <li><span class="sw-point" style="background:#fff;border:2.5px solid #e07b00"></span> Ouvrage A_VERIFIER</li>
      <li>${sw('#555', true, 3)} Tronçon A_VERIFIER (tireté)</li>
      <li><span class="sw-fleche">➤</span> Sens d'écoulement</li>
      <li>${sw('#0e7c86', true, 2)} EP public <b>présumé</b> (pointillés, ±5 m)</li>
      <li><span class="sw-point" style="background:#1a7a3d;width:14px;height:14px"></span> Puisard d'infiltration (A)</li>
      <li>${sw('#e07b00', true, 3)} Propriété : parcelle AC0268</li>
      <li><span class="sw-poly" style="background:rgba(128,134,139,.55);border:1px dashed #3c4043"></span> Maison voisine jumelée (AC0270) — <b>hors projet</b></li>
      <li>${sw('#c26a00', false, 5)} Axe de l'impasse du Haumont (VOI-18)</li>
      <li><span class="sw-poly" style="background:rgba(217,48,37,.2);border:1px dashed #d93025"></span> CT-01 bande 2 m (fondations) · CT-02 limite avec l'impasse</li>
      <li><span class="sw-poly" style="background:rgba(142,36,170,.25);border:1px dashed #8e24aa"></span> CT-03 bande mitoyenne 1 m (limite AC0270)</li>
      <li><span class="sw-poly" style="background:rgba(26,122,61,.2);border:1px dashed #1a7a3d"></span> CT-04 zone admissible pour l'infiltration (A)</li>
      <li><span class="sw-point" style="background:#1a73e8"></span> Recalage : ajustement</li>
      <li><span class="sw-point" style="background:#f29900"></span> Recalage : contrôle indépendant</li>
      <li><span class="faible">⚠</span> Couche à faible précision</li>
    </ul>`;
}

function rendreRecalage(recal) {
  const el = document.getElementById('recalage-panneau');
  if (!recal) {
    el.innerHTML = '<p class="alerte">Données de recalage absentes de <code>public/data_recalage/</code> : lancer <code>scripts_demarrage/copier_donnees.sh</code>.</p>';
    return;
  }
  const liste = Array.isArray(recal) ? recal : [recal];
  const nPts = donnees.recalage?.features?.length || 0;
  el.innerHTML = `<table class="tableau compact"><thead><tr><th>Image</th><th>Ajust. RMSE</th><th>Contrôle indép. RMSE</th><th>Médiane</th><th>Max</th></tr></thead><tbody>
    ${liste.map((t) => `<tr><td>${esc(t.image)}</td><td>${nf(t.ajustement?.rmse_plani_m, 2)} m (n=${t.ajustement?.n ?? '—'})</td>
    <td><b>${nf(t.controle_independant?.rmse_plani_m, 2)} m</b> (n=${t.controle_independant?.n ?? '—'})</td>
    <td>${nf(t.controle_independant?.mediane_m, 2)} m</td><td>${nf(t.controle_independant?.max_m, 2)} m</td></tr>`).join('')}
    </tbody></table>
    <p class="note">Objectif RMSE ${nf(liste[0]?.objectif_rmse_m, 2)} m · classe « ${esc(liste[0]?.classe || '')} » · ${esc(liste[0]?.reference || '')}.
    ${esc(liste[0]?.remarque || '')} ${nPts} points disponibles (couche « Points de contrôle du recalage drone »).</p>`;
}

// ------------------------------------------------------------------ variante
function majVariante() {
  if (!map) return;
  const V = etat.variante;
  const t = donnees[`var_${V}_troncons`], n = donnees[`var_${V}_noeuds`];
  map.getSource('var-troncons').setData(t);
  map.getSource('var-noeuds').setData(n);
  if (carteSwipe?.getSource('s-var-troncons')) {
    carteSwipe.getSource('s-var-troncons').setData(t);
    carteSwipe.getSource('s-var-noeuds').setData(n);
  }
  marqueurs.noeuds.forEach((mk) => mk.remove());
  marqueurs.noeuds = [];
  const vis = document.getElementById('couche-variante')?.checked ?? true;
  for (const f of n.features) {
    const el = document.createElement('div');
    el.className = `etiquette-noeud${f.properties.cle === 'COLL' ? ' presume' : ''}`;
    el.textContent = f.properties.cle === 'COLL' ? 'COLL (présumé)' : f.properties.type === 'puisard_infiltration' ? `${f.properties.cle} (puisard)` : f.properties.cle;
    el.style.display = vis ? '' : 'none';
    marqueurs.noeuds.push(new maplibregl.Marker({ element: el, anchor: 'left', offset: [8, -8] }).setLngLat(f.geometry.coordinates).addTo(map));
  }
  const lbl = document.querySelector('label[for="couche-variante"], #couche-variante')?.closest('label');
  if (lbl) lbl.lastChild.textContent = ` Variante ${V} (courante) — nœuds, tronçons, sens`;
  majSelectionCarte(etat.selection);
}

// ------------------------------------------------------------------ sélection
const idBase = (id) => String(id || '').replace(/^(TR|FL)-/, '');

function majSelectionCarte(sel) {
  if (!map?.getSource('selection')) return;
  if (!sel) { map.getSource('selection').setData(vide()); return; }
  const id = idBase(sel.id);
  const ordre = [`var_${etat.variante}_troncons`, `var_${etat.variante}_noeuds`, ...Object.keys(donnees)];
  for (const k of ordre) {
    const f = donnees[k]?.features?.find((x) => x.properties?.id === id);
    if (f) {
      map.getSource('selection').setData({ type: 'FeatureCollection', features: [f] });
      if (sel.origine !== 'carte') {
        const b = boundsDe({ features: [f] });
        const c = [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2];
        if (!map.getBounds().contains(c)) map.easeTo({ center: c, duration: 300 });
      }
      return;
    }
  }
  map.getSource('selection').setData(vide());
}

function brancherInteractions() {
  const coords = document.getElementById('coords-l93');
  map.on('mousemove', (e) => {
    const [E, N] = versL93(e.lngLat.lng, e.lngLat.lat);
    coords.textContent = `L93 : E ${nf(E, 2)} · N ${nf(N, 2)} m`;
    if (modeMesure && ptsMesure.length) { ptCurseur = [e.lngLat.lng, e.lngLat.lat]; majMesure(); }
    const f = modeMesure ? [] : map.queryRenderedFeatures(e.point, { layers: CALQUES_CLIQUABLES.filter((l) => map.getLayer(l)) });
    map.getCanvas().style.cursor = modeMesure ? 'crosshair' : (f.length ? 'pointer' : '');
  });
  const nord = document.querySelector('#fleche-nord svg');
  map.on('rotate', () => { nord.style.transform = `rotate(${-map.getBearing()}deg)`; });
  map.on('click', (e) => {
    if (modeMesure) return;
    const bb = [[e.point.x - 4, e.point.y - 4], [e.point.x + 4, e.point.y + 4]];
    const f = map.queryRenderedFeatures(bb, { layers: CALQUES_CLIQUABLES.filter((l) => map.getLayer(l) && map.getLayoutProperty(l, 'visibility') !== 'none') });
    if (!f.length) { selectionner(null); return; }
    const p = f[0].properties;
    if (p.id) selectionner(p.id, 'carte');
  });
}

// ------------------------------------------------------------------ swipe (deux cartes synchronisées + découpe CSS)
const swipeActif = () => document.getElementById('swipe-actif').checked;

function brancherSwipe() {
  const chk = document.getElementById('swipe-actif');
  const pos = document.getElementById('swipe-pos');
  const poignee = document.getElementById('swipe-poignee');
  chk.addEventListener('change', () => {
    pos.disabled = !chk.checked;
    if (chk.checked) activerSwipe(); else desactiverSwipe();
  });
  pos.addEventListener('input', majPoigneeSwipe);
  let glisse = false;
  poignee.addEventListener('pointerdown', (e) => { glisse = true; poignee.setPointerCapture(e.pointerId); });
  poignee.addEventListener('pointerup', () => { glisse = false; });
  poignee.addEventListener('pointermove', (e) => {
    if (!glisse) return;
    const r = document.getElementById('carte').getBoundingClientRect();
    pos.value = Math.max(0, Math.min(100, ((e.clientX - r.left) / r.width) * 100));
    majPoigneeSwipe();
  });
}

function activerSwipe() {
  const drone = (etat.donnees.rasters || []).find((r) => r.id === 'drone_rectifie');
  if (!drone) { alert('Raster drone absent de rasters_web.json'); return; }
  map.setLayoutProperty('r-drone_rectifie', 'visibility', 'none');
  const elS = document.getElementById('carte-swipe');
  // la carte « drone » est insérée sous les contrôles de la carte principale (boutons toujours visibles)
  const ctrl = map.getContainer().querySelector('.maplibregl-control-container');
  if (elS.parentElement !== map.getContainer()) map.getContainer().insertBefore(elS, ctrl);
  elS.style.display = 'block';
  document.getElementById('swipe-poignee').hidden = false;
  if (!carteSwipe) {
    carteSwipe = new maplibregl.Map({
      container: 'carte-swipe', style: { ...STYLE_BASE, layers: [{ id: 'fond', type: 'background', paint: { 'background-color': '#d9dcd6' } }] },
      center: map.getCenter(), zoom: map.getZoom(), bearing: map.getBearing(), interactive: false, attributionControl: false,
      preserveDrawingBuffer: true, fadeDuration: 0,
    });
    carteSwipe.on('load', () => {
      ajouterRasters(carteSwipe, ['drone_rectifie']);
      const op = Number(document.getElementById('opacite-drone_rectifie')?.value ?? 90) / 100;
      carteSwipe.setPaintProperty('r-drone_rectifie', 'raster-opacity', op);
      carteSwipe.addSource('s-maison', { type: 'geojson', data: donnees.maison || vide() });
      carteSwipe.addLayer({ id: 's-maison', type: 'line', source: 's-maison', paint: { 'line-color': '#8c2f1d', 'line-width': 2 } });
      carteSwipe.addSource('s-var-troncons', { type: 'geojson', data: donnees[`var_${etat.variante}_troncons`] });
      carteSwipe.addSource('s-var-noeuds', { type: 'geojson', data: donnees[`var_${etat.variante}_noeuds`] });
      carteSwipe.addLayer({ id: 's-var-t', type: 'line', source: 's-var-troncons', paint: { 'line-color': COULEUR_TYPE, 'line-width': 4 } });
      carteSwipe.addLayer({ id: 's-var-n', type: 'circle', source: 's-var-noeuds',
        paint: { 'circle-radius': 5, 'circle-color': COULEURS.regard, 'circle-stroke-color': '#fff', 'circle-stroke-width': 1.5 } });
      elS.dataset.pret = '1';
    });
    map.on('move', synchroSwipe);
  }
  synchroSwipe();
  carteSwipe.resize();
  majPoigneeSwipe();
}

function synchroSwipe() {
  if (!carteSwipe || !swipeActif()) return;
  carteSwipe.jumpTo({ center: map.getCenter(), zoom: map.getZoom(), bearing: map.getBearing(), pitch: map.getPitch() });
}

function desactiverSwipe() {
  document.getElementById('carte-swipe').style.display = 'none';
  document.getElementById('swipe-poignee').hidden = true;
  const vis = document.getElementById('couche-drone_rectifie')?.checked;
  map.setLayoutProperty('r-drone_rectifie', 'visibility', vis ? 'visible' : 'none');
}

function majPoigneeSwipe() {
  const pos = Number(document.getElementById('swipe-pos').value);
  const zone = document.getElementById('carte');
  const w = zone.clientWidth;
  const x = Math.round((pos / 100) * w);
  document.getElementById('carte-swipe').style.clipPath = `inset(0 0 0 ${x}px)`;
  document.getElementById('swipe-poignee').style.left = `${x}px`;
}

// ------------------------------------------------------------------ mesure
function brancherMesure() {
  const bD = document.getElementById('mesure-distance');
  const bS = document.getElementById('mesure-surface');
  const choisir = (mode) => {
    modeMesure = modeMesure === mode ? null : mode;
    ptsMesure = []; ptCurseur = null;
    bD.setAttribute('aria-pressed', String(modeMesure === 'distance'));
    bS.setAttribute('aria-pressed', String(modeMesure === 'surface'));
    if (modeMesure) map.doubleClickZoom.disable(); else map.doubleClickZoom.enable();
    majMesure();
  };
  bD.addEventListener('click', () => choisir('distance'));
  bS.addEventListener('click', () => choisir('surface'));
  document.getElementById('mesure-effacer').addEventListener('click', () => { ptsMesure = []; ptCurseur = null; majMesure(); });
  map.on('click', (e) => {
    if (!modeMesure) return;
    ptsMesure.push([e.lngLat.lng, e.lngLat.lat]);
    majMesure();
  });
  map.on('dblclick', (e) => {
    if (!modeMesure) return;
    e.preventDefault();
    ptCurseur = null;
    // le double-clic a ajouté deux fois le même point : on retire le doublon
    if (ptsMesure.length >= 2) {
      const [a, b] = ptsMesure.slice(-2);
      if (Math.abs(a[0] - b[0]) < 1e-9 && Math.abs(a[1] - b[1]) < 1e-9) ptsMesure.pop();
    }
    const m = modeMesure;
    modeMesure = null;
    bD.setAttribute('aria-pressed', 'false');
    bS.setAttribute('aria-pressed', 'false');
    map.doubleClickZoom.enable();
    majMesure(m);
  });
}

/** Calcule distance / surface en Lambert-93 (m) à partir de points WGS84. */
export function mesurerL93(ptsWgs, mode) {
  const l93 = ptsWgs.map(([lng, lat]) => versL93(lng, lat));
  if (mode === 'surface') {
    return { surface: l93.length >= 3 ? airePolygone(l93) : 0, perimetre: l93.length >= 2 ? longueurPolyligne([...l93, l93[0]]) : 0 };
  }
  return { distance: longueurPolyligne(l93) };
}

function majMesure(modeFini) {
  const mode = modeMesure || modeFini;
  const pts = ptCurseur && modeMesure ? [...ptsMesure, ptCurseur] : ptsMesure;
  const feats = pts.map((p) => ({ type: 'Feature', geometry: { type: 'Point', coordinates: p }, properties: {} }));
  if (mode === 'surface' && pts.length >= 3) feats.push({ type: 'Feature', geometry: { type: 'Polygon', coordinates: [[...pts, pts[0]]] }, properties: {} });
  else if (pts.length >= 2) feats.push({ type: 'Feature', geometry: { type: 'LineString', coordinates: pts }, properties: {} });
  map.getSource('mesure').setData({ type: 'FeatureCollection', features: feats });
  const out = document.getElementById('mesure-resultat');
  if (!mode) { out.textContent = 'Choisissez un outil puis cliquez sur la carte (double-clic pour terminer).'; return; }
  const r = mesurerL93(pts, mode);
  const enCours = modeMesure ? ' (en cours — double-clic pour terminer)' : ' (terminée)';
  out.innerHTML = mode === 'surface'
    ? `Surface : <b>${nf(r.surface, 2)} m²</b> · périmètre ${nf(r.perimetre, 2)} m · ${ptsMesure.length} sommets${enCours}`
    : `Distance : <b>${nf(r.distance, 2)} m</b> · ${ptsMesure.length} points${enCours}`;
  out.innerHTML += '<br><span class="note">Calcul plan en Lambert-93 (EPSG:2154, proj4) ; facteur d\'échelle local (~0,5 mm/m) non appliqué.</span>';
  out.dataset.valeur = mode === 'surface' ? r.surface : r.distance;
}

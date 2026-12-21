// docs.js — plans (galerie + visionneuse), nomenclature filtrable + export CSV, bibliothèque, checklist mémorisée.
import { etat, esc, nf, telecharger, lireStockage, ecrireStockage, LIB_TYPE } from './etat.js';

const CATEGORIES = { plans: 'Plans', etudes: 'Études', sources: 'Sources', sig: 'Données SIG', maquette: 'Maquette' };

export const RELEVES = [
  ['rel-collecteur', 'Fil d\'eau, diamètre et tampon du pluvial de l\'impasse du Haumont au droit du branchement envisagé (position présumée ±5 m, cote inconnue)'],
  ['rel-permeabilite', 'Essai de perméabilité (Porchet / Matsuo) au fond du puisard envisagé (TN − 2,00 m) — préalable obligatoire à la variante A'],
  ['rel-nappe', 'Sondage de nappe : niveau des plus hautes eaux (≥ 1 m sous le fond du puisard pour la variante A)'],
  ['rel-ac0131', 'Statut public de la parcelle AC0131 (aire de l\'impasse) : rétrocession à la commune à vérifier en mairie'],
  ['rel-boite', 'Existence éventuelle d\'un regard ou d\'une boîte EP en limite AC0268 / AC0131 (aucun branchement connu côté nord)'],
  ['rel-gouttieres', 'Positions et exutoires des descentes de gouttières'],
  ['rel-soussol', 'Cote du plancher bas du sous-sol et profondeur des fondations (y compris le mur mitoyen)'],
  ['rel-tn', 'Cotes TN (pieds de façades, points bas du jardin, seuils, bord de l\'impasse) au niveau, à ±2 cm'],
  ['rel-sol', 'Nature du sol et présence d\'eau (sondages, étude G12/G5 — argiles B2)'],
  ['rel-reseaux', 'Repérage des réseaux enterrés (DT-DICT)'],
  ['rel-limites', 'Limites de propriété AC0268 (titre de propriété, limite mitoyenne AC0270, limite avec AC0131)'],
];
export const QUESTIONS_SAGE = [
  ['q-admission', 'Admission des eaux de drainage au réseau EP (règlement, art. 31) ?'],
  ['q-collecteur', 'Présence, diamètre et profondeur du pluvial sous l\'impasse du Haumont + extrait de récolement ?'],
  ['q-infiltration', 'Infiltration à la parcelle (puisard, sans rejet) : admise, et à quelles conditions (essai, nappe, distance au bâti) ?'],
  ['q-ac0131', 'Le branchement peut-il traverser AC0131 (déclarée publique, à confirmer) jusqu\'au collecteur ?'],
  ['q-debit', 'Débit admissible et régulation (art. 32) ?'],
  ['q-antirefoulement', 'Exigences anti-refoulement (art. 41.2.8) et décantation ?'],
  ['q-relevage', 'Acceptation d\'un relevage (pompe) ?'],
  ['q-pieces', 'Pièces à fournir pour une maison existante sans permis de construire ?'],
  ['q-delais', 'Délais et coût ; gestionnaire de l\'impasse du Haumont et permission de voirie (règlement de voirie du Muretain, REF-VOI-1.1) ?'],
];

let filtres = { variante: '', poste: '', texte: '' };
let zoom = 1;

export function init() {
  document.querySelectorAll('#vue-documents [data-onglet]').forEach((b) => b.addEventListener('click', () => onglet(b.dataset.onglet)));
  rendrePlans();
  rendreNomenclature();
  rendreSources();
  rendreChecklist();
  brancherVisionneuse();
}

export function afficher() {
  const q = (location.hash.split('?')[1] || '').trim();
  if (['plans', 'nomenclature', 'sources', 'checklist'].includes(q)) onglet(q);
}

function onglet(nom) {
  document.querySelectorAll('#vue-documents [data-onglet]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.onglet === nom)));
  document.querySelectorAll('#vue-documents .onglet-panneau').forEach((p) => { p.hidden = p.id !== `doc-${nom}`; });
  document.body.dataset.onglet = nom;
}

const ext = (f) => String(f || '').split('?')[0].split('.').pop().toLowerCase();
const estImage = (f) => ['svg', 'png', 'jpg', 'jpeg', 'webp', 'gif'].includes(ext(f));
const estPdf = (f) => ext(f) === 'pdf';

function manifesteIndispo() {
  return '<div class="alerte alerte-erreur">Le manifeste <code>data/documents.json</code> n\'a pas pu être chargé.</div>';
}

// ------------------------------------------------------------------ plans
function rendrePlans() {
  const el = document.getElementById('doc-plans');
  const d = etat.donnees.documents;
  if (!d) { el.innerHTML = manifesteIndispo(); return; }
  const plans = d.plans || [];
  if (!plans.length) {
    el.innerHTML = `<div class="vide"><b>Aucun plan référencé pour l'instant.</b><br>Le manifeste <code>documents.json</code> est vide ;
      il sera rempli lors de la livraison des plans (${esc(d._note || '')}). Cette galerie se mettra à jour automatiquement.</div>`;
    return;
  }
  const revM = etat.donnees.modele?.revision;
  const avertRev = d.revision && revM && d.revision !== revM
    ? `<div class="alerte">Manifeste des documents en révision <b>${esc(d.revision)}</b>, modèle en <b>${esc(revM)}</b> : certains plans peuvent ne pas encore être régénérés.</div>` : '';
  el.innerHTML = `${avertRev}<div class="galerie">${plans.map((p, i) => {
    const dispo = p.disponible !== false;
    const vign = !dispo ? '<div class="vignette indispo">non disponible</div>'
      : p.apercu ? `<img class="vignette" src="${esc(p.apercu)}" alt="Aperçu ${esc(p.titre)}" loading="lazy">`
      : estImage(p.fichier) ? `<img class="vignette" src="${esc(p.fichier)}" alt="${esc(p.titre)}" loading="lazy">`
        : estPdf(p.fichier) ? `<iframe class="vignette" src="${esc(p.fichier)}#toolbar=0&view=Fit" title="${esc(p.titre)}" loading="lazy"></iframe>`
          : `<div class="vignette">${esc(ext(p.fichier).toUpperCase() || 'fichier')}</div>`;
    return `<figure class="fiche-doc ${dispo ? '' : 'indispo'}">${vign}
      <figcaption><b>${esc(p.titre)}</b><br><span class="note">${esc(p.type || ext(p.fichier))} · ${esc(p.date || '')}</span>
      <p>${esc(p.description || '')}</p>
      <div class="boutons">${dispo ? `<button class="btn btn-sec" data-ouvrir="${i}">Ouvrir / zoom</button><a class="btn btn-sec" href="${esc(p.fichier)}" download>Télécharger</a>` : '<span class="note">Fichier pas encore produit.</span>'}</div>
      </figcaption></figure>`;
  }).join('')}</div>`;
  el.querySelectorAll('[data-ouvrir]').forEach((b) => b.addEventListener('click', () => ouvrir(plans[Number(b.dataset.ouvrir)])));
}

function brancherVisionneuse() {
  const vis = document.getElementById('visionneuse');
  document.getElementById('vis-fermer').addEventListener('click', () => { vis.hidden = true; document.getElementById('visionneuse-corps').innerHTML = ''; });
  document.getElementById('vis-plus').addEventListener('click', () => regleZoom(zoom * 1.25));
  document.getElementById('vis-moins').addEventListener('click', () => regleZoom(zoom / 1.25));
  document.getElementById('visionneuse-corps').addEventListener('wheel', (e) => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    regleZoom(zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1));
  }, { passive: false });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !vis.hidden) document.getElementById('vis-fermer').click(); });
}

function regleZoom(z) {
  zoom = Math.max(0.2, Math.min(8, z));
  document.getElementById('vis-zoom').textContent = `${Math.round(zoom * 100)} %`;
  const img = document.querySelector('#visionneuse-corps img');
  if (img) img.style.width = `${zoom * 100}%`;
}

function ouvrir(p) {
  const vis = document.getElementById('visionneuse');
  document.getElementById('visionneuse-titre').textContent = p.titre;
  document.getElementById('vis-telecharger').href = p.fichier;
  const corps = document.getElementById('visionneuse-corps');
  const img = estImage(p.fichier);
  corps.innerHTML = img ? `<img src="${esc(p.fichier)}" alt="${esc(p.titre)}">` : `<iframe src="${esc(p.fichier)}" title="${esc(p.titre)}"></iframe>`;
  ['vis-plus', 'vis-moins', 'vis-zoom'].forEach((id) => { document.getElementById(id).hidden = !img; });
  zoom = 1;
  regleZoom(1);
  vis.hidden = false;
}

// ------------------------------------------------------------------ nomenclature
function lignesFiltrees() {
  const t = filtres.texte.toLowerCase();
  return (etat.donnees.nomenclature || []).filter((l) => (!filtres.variante || l.variante === filtres.variante)
    && (!filtres.poste || l.poste === filtres.poste)
    && (!t || `${l.id} ${l.designation} ${l.type}`.toLowerCase().includes(t)));
}

function rendreNomenclature() {
  const el = document.getElementById('doc-nomenclature');
  const nom = etat.donnees.nomenclature;
  if (!nom) { el.innerHTML = '<div class="alerte alerte-erreur">Le fichier <code>data/nomenclature.json</code> n\'a pas pu être chargé.</div>'; return; }
  const postes = [...new Set(nom.map((l) => l.poste))].sort();
  const variantes = [...new Set(nom.map((l) => l.variante))].sort();
  el.innerHTML = `<div class="filtres">
      <label>Variante <select id="nom-variante"><option value="">Toutes</option>${variantes.map((v) => `<option>${esc(v)}</option>`).join('')}</select></label>
      <label>Poste <select id="nom-poste"><option value="">Tous</option>${postes.map((p) => `<option>${esc(p)}</option>`).join('')}</select></label>
      <label>Recherche <input type="search" id="nom-texte" placeholder="id, désignation…"></label>
      <button class="btn" id="nom-csv">Exporter CSV</button>
    </div>
    <p class="note">Quantités d'avant-projet (aucun prix : pas de base de prix sourcée). Les statuts de quantité indiquent la méthode.</p>
    <div id="nom-table" class="tableau-defilant"></div>`;
  const maj = () => {
    filtres = { variante: el.querySelector('#nom-variante').value, poste: el.querySelector('#nom-poste').value, texte: el.querySelector('#nom-texte').value };
    const ls = lignesFiltrees();
    el.querySelector('#nom-table').innerHTML = ls.length ? `<table class="tableau compact"><thead><tr><th>Var.</th><th>Id</th><th>Type</th><th>Domaine</th><th>Poste</th>
      <th>Désignation</th><th>Quantité</th><th>Unité</th><th>Statut quantité</th></tr></thead><tbody>
      ${ls.map((l) => `<tr><td>${esc(l.variante)}</td><td><a href="#/documents" data-selectionner="${esc(l.id)}">${esc(l.id)}</a></td><td>${esc(LIB_TYPE[l.type] || l.type)}</td>
      <td>${esc(l.domaine)}</td><td>${esc(l.poste)}</td><td>${esc(l.designation)}</td><td class="num">${nf(l.quantite, Number.isInteger(l.quantite) ? 0 : 2)}</td>
      <td>${esc(l.unite)}</td><td>${esc(l.statut_quantite)}</td></tr>`).join('')}</tbody>
      <tfoot><tr><td colspan="9">${ls.length} ligne(s) sur ${nom.length}</td></tr></tfoot></table>` : '<p class="vide">Aucune ligne ne correspond aux filtres.</p>';
  };
  el.addEventListener('input', maj);
  el.addEventListener('change', maj);
  el.querySelector('#nom-csv').addEventListener('click', exporterCSV);
  maj();
}

function exporterCSV() {
  const cols = ['variante', 'id', 'type', 'longueur_m', 'domaine', 'poste', 'designation', 'quantite', 'unite', 'statut_quantite'];
  const cell = (v) => {
    const s = typeof v === 'number' ? String(v).replace('.', ',') : String(v ?? '');
    return /[;"\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const ls = lignesFiltrees();
  const csv = '﻿' + [cols.join(';'), ...ls.map((l) => cols.map((c) => cell(l[c])).join(';'))].join('\r\n') + '\r\n';
  const suffixe = [filtres.variante && `var${filtres.variante}`, filtres.poste].filter(Boolean).join('_') || 'complete';
  telecharger(`nomenclature_${suffixe}.csv`, csv, 'text/csv;charset=utf-8');
}

// ------------------------------------------------------------------ bibliothèque
function rendreSources() {
  const el = document.getElementById('doc-sources');
  const d = etat.donnees.documents;
  if (!d) { el.innerHTML = manifesteIndispo(); return; }
  const cats = ['etudes', 'sources', 'sig', 'maquette'];
  const total = cats.reduce((s, k) => s + (d[k]?.length || 0), 0);
  el.innerHTML = `${total ? '' : '<div class="vide"><b>Bibliothèque vide pour l\'instant</b> : le manifeste <code>documents.json</code> ne référence encore aucune étude, source, donnée SIG ni maquette.</div>'}
    ${cats.map((k) => `<h2>${CATEGORIES[k]} <span class="note">(${d[k]?.length || 0})</span></h2>
      ${(d[k] || []).length ? `<table class="tableau compact"><thead><tr><th>Titre</th><th>Type</th><th>Date</th><th>Description</th><th>Fichier</th></tr></thead><tbody>
        ${d[k].map((x) => `<tr class="${x.disponible === false ? 'indispo' : ''}"><td>${esc(x.titre)}</td><td>${esc(x.type || ext(x.fichier))}</td><td>${esc(x.date || '')}</td>
        <td>${esc(x.description || '')}</td><td>${x.disponible === false ? '<i>non disponible</i>'
          : `<a href="${esc(x.fichier)}" target="_blank" rel="noopener">ouvrir</a> · <a href="${esc(x.fichier)}" download>télécharger</a>`}</td></tr>`).join('')}
        </tbody></table>` : '<p class="note">Aucune entrée.</p>'}`).join('')}
    <h2>Données de l'application</h2>
    <ul class="liste-fichiers">
      <li><a href="data/modele_donnees.json" download>modele_donnees.json</a> — modèle de données (source de vérité)</li>
      <li><a href="data/nomenclature.json" download>nomenclature.json</a> — nomenclature</li>
      <li><a href="data/Drainage_Villate.glb" download>Drainage_Villate.glb</a> — maquette 3D (export FreeCAD${(etat.donnees.glbIndex?.revision && etat.donnees.glbIndex.revision !== etat.donnees.modele?.revision) ? ` — <b>révision ${esc(etat.donnees.glbIndex.revision)}, différente du modèle ${esc(etat.donnees.modele?.revision)}</b>` : ''})</li>
      <li><a href="data/rasters_web.json" download>rasters_web.json</a> — catalogue des images</li>
    </ul>`;
}

// ------------------------------------------------------------------ checklist
function rendreChecklist() {
  const el = document.getElementById('doc-checklist');
  const etatCases = lireStockage('villate.checklist', {});
  let memoOk = true;
  try { localStorage.setItem('villate.test', '1'); localStorage.removeItem('villate.test'); } catch { memoOk = false; }
  const liste = (items) => `<ul class="checklist">${items.map(([k, t]) => `<li><label><input type="checkbox" data-cle="${k}" ${etatCases[k] ? 'checked' : ''}> ${esc(t)}</label></li>`).join('')}</ul>`;
  el.innerHTML = `<div class="vue-entete secondaire"><h2>Relevés, vérifications et questions au SAGe</h2>
      <div class="boutons"><button class="btn" data-imprimer>Imprimer la checklist</button><button class="btn btn-sec" id="chk-raz">Tout décocher</button></div></div>
    ${memoOk ? '<p class="note">Les cases cochées sont mémorisées dans ce navigateur (localStorage).</p>'
    : '<p class="alerte">Mémorisation indisponible dans ce navigateur (stockage local bloqué) : les cases ne seront pas conservées.</p>'}
    <div class="deux-colonnes">
      <section><h3>Relevés, essais et vérifications</h3>${liste(RELEVES)}</section>
      <section><h3>Questions au SAGe</h3>${liste(QUESTIONS_SAGE)}</section>
    </div>
    <p class="note" id="chk-compte"></p>`;
  const compte = () => {
    const n = el.querySelectorAll('input[data-cle]:checked').length;
    el.querySelector('#chk-compte').textContent = `${n} / ${RELEVES.length + QUESTIONS_SAGE.length} éléments cochés.`;
  };
  el.addEventListener('change', (e) => {
    const k = e.target.dataset.cle;
    if (!k) return;
    const s = lireStockage('villate.checklist', {});
    s[k] = e.target.checked;
    ecrireStockage('villate.checklist', s);
    compte();
  });
  el.querySelector('#chk-raz').addEventListener('click', () => {
    el.querySelectorAll('input[data-cle]').forEach((c) => { c.checked = false; });
    ecrireStockage('villate.checklist', {});
    compte();
  });
  compte();
}

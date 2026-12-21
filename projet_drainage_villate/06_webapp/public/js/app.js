// app.js — navigation, chargement des données, synthèse, panneau de propriétés.
import {
  etat, on, emettre, choisirVariante, selectionner, chargerJSON, lireStockage,
  esc, nf, pct, badgeStatut, badgeFaisabilite, LIB_TYPE, entiteModele, codeStatut, registre, enregistrerObjet, PRINCIPES,
} from './etat.js';
import { longueursParType } from './calc.js';

const VUES = ['synthese', 'carte', '3d', 'profils', 'variantes', 'documents', 'aide'];
const modules = {}; // modules chargés à la demande : { carte, vue3d, profils, variantes, docs }
const initialises = new Set();


// ------------------------------------------------------------------ chargement
async function charger() {
  const [modele, rasters, nomenclature, documents, glbIndex, maison] = await Promise.all([
    chargerJSON('data/modele_donnees.json'),
    chargerJSON('data/rasters_web.json'),
    chargerJSON('data/nomenclature.json'),
    chargerJSON('data/documents.json'),
    chargerJSON('data/glb_index.json'),
    chargerJSON('data/maison.geojson'),
  ]);
  Object.assign(etat.donnees, { modele, rasters, nomenclature, documents, glbIndex, maison });
  for (const o of glbIndex?.objets || []) enregistrerObjet(o.id, { ...o }, `3D : ${o.groupe}`);
  for (const f of maison?.features || []) enregistrerObjet(f.properties.id, f.properties, 'Maison');
  afficherErreurs();
  if (modele) document.querySelectorAll('#revision, .rev').forEach((el) => { el.textContent = modele.revision; });
}

export function afficherErreurs() {
  const el = document.getElementById('erreurs-chargement');
  const err = Object.entries(etat.erreurs);
  if (!err.length) { el.hidden = true; return; }
  el.hidden = false;
  el.innerHTML = `<b>Échec de chargement de ${err.length} fichier(s)</b> — les vues concernées sont incomplètes :<ul>${
    err.map(([f, m]) => `<li><code>${esc(f)}</code> : ${esc(m)}</li>`).join('')}</ul>`;
}

// ------------------------------------------------------------------ navigation
function vueCourante() {
  const h = (location.hash || '').replace(/^#\/?/, '').split('?')[0];
  return VUES.includes(h) ? h : 'synthese';
}

async function afficherVue() {
  const v = vueCourante();
  document.querySelectorAll('.vue').forEach((s) => { s.hidden = s.dataset.vue !== v; });
  document.querySelectorAll('#nav a').forEach((a) => a.classList.toggle('actif', a.dataset.vue === v));
  document.body.dataset.vue = v;
  fermerMenu();
  try {
    await initialiserVue(v);
    modules[nomModule(v)]?.afficher?.();
  } catch (e) {
    console.error(e);
    const s = document.getElementById(`vue-${v}`);
    const d = document.createElement('div');
    d.className = 'alerte alerte-erreur';
    d.textContent = `Erreur à l'initialisation de la vue : ${e.message}`;
    s.prepend(d);
  }
}

function nomModule(v) {
  return { carte: 'carte', '3d': 'vue3d', profils: 'profils', variantes: 'variantes', documents: 'docs' }[v];
}

async function initialiserVue(v) {
  if (initialises.has(v)) return;
  initialises.add(v);
  if (v === 'synthese') { rendreSynthese(); return; }
  if (v === 'aide') return;
  const nom = nomModule(v);
  const mod = await import(`./${nom}.js`);
  modules[nom] = mod;
  await mod.init?.();
}

function fermerMenu() {
  document.body.classList.remove('menu-ouvert');
  document.getElementById('btn-menu').setAttribute('aria-expanded', 'false');
}

// ------------------------------------------------------------------ synthèse
function rendreSynthese() {
  const el = document.getElementById('synthese-contenu');
  el.classList.remove('chargement');
  const m = etat.donnees.modele;
  if (!m) { el.innerHTML = '<div class="alerte alerte-erreur">Modèle <code>modele_donnees.json</code> indisponible : synthèse impossible.</div>'; return; }
  const V = etat.variante;
  const v = m.variantes[V];
  const L = longueursParType(v);
  const nbRegards = v.noeuds.filter((n) => n.type !== 'raccordement_collecteur_public_presume').length;
  const sim = v.faisabilite.simulation;
  const par = m.parametres;
  const maison = etat.donnees.maison?.features?.[0]?.properties || {};
  const docs = etat.donnees.documents;
  const nDocs = docs ? ['plans', 'etudes', 'sources', 'sig', 'maquette'].reduce((s, k) => s + (docs[k]?.length || 0), 0) : 0;

  const manquantes = Object.entries(par).filter(([, p]) => p.valeur === null || codeStatut(p.statut) === 'INCONNU');
  const scenarios = Object.entries(par).filter(([, p]) => codeStatut(p.statut) === 'SCENARIO');
  const aVerifier = [...v.noeuds, ...v.troncons].filter((o) => codeStatut(o.statut) === 'A_VERIFIER');

  const pCote = par.cote_fe_collecteur_public;
  el.innerHTML = `
  <div class="grille-synthese">
    <article class="carte-info large">
      <h2>Objectif</h2>
      <p>Éloigner l'eau des façades de la maison (sous-sol, argiles gonflantes) : d'abord par des <b>mesures de surface</b>
      (reprofilage du terrain, gouttières), puis, si nécessaire, par un <b>drain périphérique peu profond</b> côté jardin
      évacuant vers le réseau d'eaux pluviales public de l'avenue des Platanes (RD56).</p>
      <dl class="dl-ligne">
        <dt>Étape</dt><dd>Avant-projet (${esc(m.revision)}) — généré le ${esc(new Date(m.genere_le).toLocaleString('fr-FR'))}</dd>
        <dt>Variante courante</dt><dd><b>${V}</b> — ${esc(PRINCIPES[V])}</dd>
        <dt>Statut</dt><dd>${badgeStatut('PROJETE')} non exécutoire · aucune autorisation</dd>
      </dl>
    </article>

    <article class="carte-info">
      <h2>Métriques — variante ${V}</h2>
      <table class="tableau compact"><tbody>
        <tr><th>Drain perforé</th><td>${nf(L.drain_perfore, 1)} m</td></tr>
        <tr><th>Collecteur privé</th><td>${nf(L.collecteur_prive, 1)} m</td></tr>
        <tr><th>Refoulement</th><td>${nf(L.refoulement, 1)} m</td></tr>
        <tr><th>Branchement public</th><td>${nf(L.branchement_public, 1)} m</td></tr>
        <tr><th>Regards / ouvrages</th><td>${nbRegards}</td></tr>
        <tr><th>Fil d'eau d'arrivée requis</th><td>${nf(v.faisabilite.cote_arrivee_branchement, 2)} m NGF</td></tr>
        <tr><th>Faisabilité réelle</th><td>${badgeFaisabilite(v.faisabilite.reelle.statut)}</td></tr>
        <tr><th>Faisabilité simulée</th><td>${badgeFaisabilite(sim.statut)} marge ${nf(sim.marge, 3)} m</td></tr>
      </tbody></table>
      <p class="note">${esc(sim.avertissement)}</p>
    </article>

    <article class="carte-info">
      <h2>Contraintes majeures</h2>
      <ul class="liste-contraintes">
        <li><b>Argiles</b> — zone PPR retrait-gonflement <b>B2</b> : pas de tranchée à moins de 2 m des fondations sans étude (G12/G5).</li>
        <li><b>Sous-sol</b> : ${esc(maison.sous_sol || 'présent, profondeur inconnue')} ; fondations : ${esc(maison.fondations || 'inconnues')}.</li>
        <li><b>Cuvette du jardin NO</b> plus basse que l'avenue : points bas ${(m.points_bas || []).map((p) => `${esc(p.id)} ${nf(p.z, 2)} m`).join(', ')} (MNT, à confirmer).</li>
        <li><b>Cote du collecteur public inconnue</b> : <code>cote_fe_collecteur_public</code> = ${pCote?.valeur === null ? '<b>vide</b>' : esc(pCote?.valeur)} (${esc(pCote?.source || '')}).</li>
        <li><b>Autorisation SAGe non obtenue</b> (admission des eaux de drainage au réseau EP).</li>
        <li><b>RD56</b> (avenue des Platanes, gestion départementale) : intervention sur domaine public, délai ≥ 75 jours.</li>
      </ul>
    </article>

    <article class="carte-info">
      <h2>Autorisations</h2>
      <table class="tableau compact"><thead><tr><th>Démarche</th><th>Statut</th></tr></thead><tbody>
        <tr><td>Admission des eaux de drainage au réseau EP (SAGe)</td><td><span class="badge st-inconnu">NON OBTENUE — à demander</span></td></tr>
        <tr><td>Création / réutilisation du branchement EP (SAGe)</td><td><span class="badge st-inconnu">NON OBTENUE — à demander</span></td></tr>
        <tr><td>Permission de voirie / travaux RD56 (Département)</td><td><span class="badge st-inconnu">NON OBTENUE — à demander</span></td></tr>
        <tr><td>DT-DICT avant travaux</td><td><span class="badge st-inconnu">NON FAITE — à faire</span></td></tr>
      </tbody></table>
    </article>

    <article class="carte-info">
      <h2>Données manquantes</h2>
      <ul>
        ${manquantes.map(([k, p]) => `<li><b>${esc(p.description || k)}</b> <span class="note">(${esc(k)} — ${esc(p.source)})</span></li>`).join('')}
        <li><b>Profondeur du sous-sol et des fondations</b> <span class="note">(maison.geojson : ${esc(maison.fondations || 'inconnues')})</span></li>
        ${aVerifier.map((o) => `<li><b>${esc(o.id)}</b> : ${esc(o.statut)} <a href="#/carte" data-selectionner="${esc(o.id)}">voir</a></li>`).join('')}
      </ul>
      ${scenarios.length ? `<p class="note">Valeurs de <b>scénario</b> (à remplacer par des mesures) : ${scenarios.map(([k, p]) => `${esc(k)} = ${esc(p.valeur)} ${esc(p.unite)}`).join(' ; ')}.</p>` : ''}
    </article>

    <article class="carte-info">
      <h2>Accès directs</h2>
      <div class="liens-directs">
        <a class="btn" href="#/carte">Carte</a>
        <a class="btn" href="#/3d">Vue 3D</a>
        <a class="btn" href="#/profils">Profils et simulation</a>
        <a class="btn" href="#/variantes">Comparateur</a>
        <a class="btn" href="#/documents">Plans et documents (${nDocs})</a>
        <a class="btn btn-sec" href="#/documents?checklist" data-onglet-cible="checklist">Checklist relevés / SAGe</a>
      </div>
    </article>
  </div>`;
}


// ------------------------------------------------------------------ panneau de propriétés
const CHAMPS_DIM = ['longueur', 'longueur_m', 'd_ext', 'd_int', 'diametre', 'pente', 'z_amont', 'z_aval', 'tn', 'tn_amont', 'tn_aval',
  'fe_entree', 'fe_sortie', 'fe_arrivee_branchement', 'fond_decantation', 'fond_puisard', 'volume_utile_m3',
  'profondeur_amont', 'profondeur_aval', 'couverture_min', 'capacite_pleine_l_s', 'distance_bati_m', 'surface_m2', 'z',
  'K', 'materiau'];
const UNITES = {
  longueur: 'm', longueur_m: 'm', d_ext: 'm', d_int: 'm', diametre: 'm', pente: '', z_amont: 'm NGF', z_aval: 'm NGF', tn: 'm NGF',
  tn_amont: 'm NGF', tn_aval: 'm NGF', fe_entree: 'm NGF', fe_sortie: 'm NGF', fe_arrivee_branchement: 'm NGF', fond_decantation: 'm NGF',
  fond_puisard: 'm NGF', volume_utile_m3: 'm³', profondeur_amont: 'm', profondeur_aval: 'm', couverture_min: 'm', capacite_pleine_l_s: 'L/s',
  distance_bati_m: 'm', surface_m2: 'm²', z: 'm NGF', K: 'm^1/3/s',
};
const CHAMPS_SOURCE = ['source', 'tn_source'];
const CHAMPS_INCERT = ['incertitude_plani_m', 'precision', 'incertitude', 'note'];

function valeurAffichee(k, v) {
  if (v === null || v === undefined || v === '') return '—';
  if (k === 'pente' && typeof v === 'number') return pct(v, 2);
  if (Array.isArray(v)) return v.length > 6 ? `[${v.length} éléments]` : esc(v.map((x) => (Array.isArray(x) ? `[${x.map((y) => nf(y, 2)).join(' ; ')}]` : x)).join(' · '));
  if (typeof v === 'number') return `${nf(v, Math.abs(v) < 1 && v !== 0 ? 3 : 3)}${UNITES[k] ? ` ${UNITES[k]}` : ''}`;
  if (typeof v === 'boolean') return v ? 'oui' : 'non';
  if (typeof v === 'object') return esc(JSON.stringify(v));
  return esc(v);
}

function incertitudeDeduite(props) {
  const par = etat.donnees.modele?.parametres || {};
  const l = [];
  if (props.tn_amont !== undefined || props.tn !== undefined) {
    l.push(`<dt>TN</dt><dd>MNT LiDAR HD : ±${nf(par.incertitude_mnt?.valeur, 2)} m (${esc(par.incertitude_mnt?.statut || '')}), plus faible au pied du bâti</dd>`);
  }
  if (props.z_amont !== undefined || props.fe_entree !== undefined) {
    l.push('<dt>Fils d\'eau</dt><dd>calculés depuis le TN et des hypothèses (profondeurs/pentes minimales) — non relevés</dd>');
  }
  return l.length ? l.join('') : '<dt>—</dt><dd>non renseignée dans les données</dd>';
}

function rendrePanneau(sel) {
  const pan = document.getElementById('panneau');
  if (!sel) { pan.hidden = true; document.body.classList.remove('panneau-ouvert'); return; }
  const id = sel.id;
  const ent = entiteModele(id);
  const reg = registre.get(id);
  let props, origine;
  if (ent) { props = { ...ent.obj }; origine = `Modèle ${etat.donnees.modele.revision} — variante ${ent.variante}`; }
  else if (reg) { props = { ...reg.props }; origine = reg.couche; }
  else { props = { id }; origine = 'objet sans attributs connus'; }
  if (reg && ent) { // statut GLB complémentaire
    if (reg.props.groupe) props.groupe_3d = reg.props.groupe;
  }
  const controles = Array.isArray(props.controles) ? props.controles : (props.controles ? String(props.controles).split(/\s*[;|]\s*/) : []);
  const type = props.type || props.nature || '';
  const dims = CHAMPS_DIM.filter((k) => k in props && props[k] !== null && props[k] !== '');
  const sources = CHAMPS_SOURCE.filter((k) => props[k]);
  const incert = CHAMPS_INCERT.filter((k) => props[k] !== undefined && props[k] !== null && props[k] !== '');
  const deja = new Set(['id', 'type', 'statut', 'controles', 'geom_local', 'profil_tn', ...dims, ...sources, ...incert]);
  const autres = Object.keys(props).filter((k) => !deja.has(k) && props[k] !== null && props[k] !== '');
  const estTroncon = ent?.genre === 'troncon';
  const statutCode = codeStatut(props.statut);

  document.getElementById('panneau-titre').textContent = id;
  document.getElementById('panneau-contenu').innerHTML = `
    <p class="note">${esc(origine)}</p>
    <dl class="dl-props">
      <dt>Identifiant</dt><dd><code>${esc(id)}</code></dd>
      <dt>Type</dt><dd>${esc(LIB_TYPE[type] || type || '—')}</dd>
      <dt>Statut</dt><dd>${props.statut ? `${badgeStatut(props.statut)} <span class="note">${esc(props.statut)}</span>` : '—'}</dd>
      ${statutCode === 'A_VERIFIER' ? '<dt></dt><dd class="avert">À vérifier sur site avant toute utilisation.</dd>' : ''}
    </dl>
    ${dims.length ? `<h3>Dimensions et cotes</h3><dl class="dl-props">${dims.map((k) => `<dt>${esc(k)}</dt><dd>${valeurAffichee(k, props[k])}</dd>`).join('')}</dl>` : ''}
    <h3>Source</h3><dl class="dl-props">${sources.length ? sources.map((k) => `<dt>${esc(k)}</dt><dd>${esc(props[k])}</dd>`).join('') : `<dt>source</dt><dd>${esc(origine)}</dd>`}</dl>
    <h3>Incertitude</h3><dl class="dl-props">${incert.length ? incert.map((k) => `<dt>${esc(k)}</dt><dd>${valeurAffichee(k, props[k])}</dd>`).join('')
    : incertitudeDeduite(props)}</dl>
    ${controles.length ? `<h3>Contrôles</h3><ul class="controles">${controles.map((c) => `<li class="${/OK/.test(c) ? 'ok' : 'ko'}">${esc(c)}</li>`).join('')}</ul>` : ''}
    ${autres.length ? `<details><summary>Autres attributs (${autres.length})</summary><dl class="dl-props">${autres.map((k) => `<dt>${esc(k)}</dt><dd>${valeurAffichee(k, props[k])}</dd>`).join('')}</dl></details>` : ''}
    <div class="boutons">
      <a class="btn btn-sec" href="#/carte">Voir sur la carte</a>
      <a class="btn btn-sec" href="#/3d">Voir en 3D</a>
      ${estTroncon ? `<a class="btn btn-sec" href="#/profils" data-profil="${esc(id)}">Profil en long</a>` : ''}
    </div>`;
  pan.hidden = false;
  pan.dataset.id = id;
  document.body.classList.add('panneau-ouvert');
  if (ent && ent.variante !== etat.variante) choisirVariante(ent.variante);
}

// ------------------------------------------------------------------ démarrage
function majSelecteurVariante() {
  document.querySelectorAll('.selecteur-variante button').forEach((b) => {
    b.setAttribute('aria-pressed', String(b.dataset.variante === etat.variante));
  });
  document.getElementById('nav-etat').innerHTML = `Variante <b>${etat.variante}</b><br><span class="note">${esc(PRINCIPES[etat.variante])}</span>`;
}

async function demarrer() {
  etat.variante = lireStockage('villate.variante', 'B');
  if (!['A', 'B', 'C'].includes(etat.variante)) etat.variante = 'B';
  majSelecteurVariante();

  document.querySelectorAll('.selecteur-variante button').forEach((b) => b.addEventListener('click', () => choisirVariante(b.dataset.variante)));
  document.getElementById('btn-menu').addEventListener('click', () => {
    const o = document.body.classList.toggle('menu-ouvert');
    document.getElementById('btn-menu').setAttribute('aria-expanded', String(o));
  });
  document.getElementById('panneau-fermer').addEventListener('click', () => selectionner(null));
  document.addEventListener('click', (e) => {
    const s = e.target.closest('[data-selectionner]');
    if (s) selectionner(s.dataset.selectionner, 'liste');
    const p = e.target.closest('[data-profil]');
    if (p) { etat.profilDemande = p.dataset.profil; emettre('profil-demande', p.dataset.profil); }
    const imp = e.target.closest('[data-imprimer]');
    if (imp) window.print();
  });

  await charger();
  on('variante', () => {
    majSelecteurVariante();
    if (initialises.has('synthese')) rendreSynthese();
  });
  on('selection', rendrePanneau);
  window.addEventListener('hashchange', afficherVue);
  await afficherVue();
  document.body.dataset.pret = '1';
}

window.__explorateur = { etat, selectionner, choisirVariante, modules };
demarrer();

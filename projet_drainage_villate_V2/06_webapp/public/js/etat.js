// etat.js — état partagé de l'application (variante courante, sélection, données chargées) + utilitaires.

const ecouteurs = new Map();

export const etat = {
  variante: 'B',
  selection: null, // { id, origine: 'carte' | '3d' | 'liste' | 'profil' }
  donnees: {},     // contenu des fichiers chargés
  erreurs: {},     // fichier -> message
};

export function on(evt, fn) {
  if (!ecouteurs.has(evt)) ecouteurs.set(evt, new Set());
  ecouteurs.get(evt).add(fn);
  return () => ecouteurs.get(evt).delete(fn);
}

export function emettre(evt, detail) {
  for (const fn of ecouteurs.get(evt) || []) {
    try { fn(detail); } catch (e) { console.error(`[etat] écouteur « ${evt} » :`, e); }
  }
}

export function lireStockage(cle, defaut) {
  try {
    const v = localStorage.getItem(cle);
    return v === null ? defaut : JSON.parse(v);
  } catch { return defaut; }
}

export function ecrireStockage(cle, val) {
  try { localStorage.setItem(cle, JSON.stringify(val)); return true; } catch { return false; }
}

export function choisirVariante(v) {
  if (!['A', 'B', 'C'].includes(v) || v === etat.variante) return;
  etat.variante = v;
  ecrireStockage('villate.variante', v);
  emettre('variante', v);
}

export function selectionner(id, origine = 'liste') {
  etat.selection = id ? { id, origine } : null;
  emettre('selection', etat.selection);
}

/** Charge un fichier JSON relatif à public/ ; mémorise l'erreur au lieu de lever. */
export async function chargerJSON(chemin, { optionnel = false } = {}) {
  try {
    const r = await fetch(chemin, { cache: 'no-cache' });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const j = await r.json();
    etat.donnees[chemin] = j;
    return j;
  } catch (e) {
    if (!optionnel) etat.erreurs[chemin] = e.message || String(e);
    return null;
  }
}

// ------------------------------------------------------------------ utilitaires d'affichage
export function esc(s) {
  return String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

/** Nombre au format français, n décimales. */
export function nf(x, n = 2) {
  if (x === null || x === undefined || x === '' || Number.isNaN(Number(x))) return '—';
  if (!Number.isFinite(Number(x))) return '∞';
  return Number(x).toLocaleString('fr-FR', { minimumFractionDigits: n, maximumFractionDigits: n });
}

export const pct = (x, n = 2) => (x === null || x === undefined ? '—' : `${nf(x * 100, n)} %`);

/** Code de statut normalisé (sans suffixe « — … »). */
export function codeStatut(s) {
  if (!s) return '';
  return String(s).split(/\s+[—–(-]\s*/)[0].trim().toUpperCase().replace('É', 'E');
}

const CLASSES_STATUT = {
  OBSERVE: 'st-observe', MESURE: 'st-mesure', DOCUMENTE: 'st-documente', ESTIME: 'st-estime',
  A_VERIFIER: 'st-verifier', PROJETE: 'st-projete', AUTORISE: 'st-autorise', HYPOTHESE: 'st-estime',
  SCENARIO: 'st-scenario', INCONNU: 'st-inconnu', ILLUSTRATIF: 'st-illustratif', 'NON MESURE': 'st-inconnu',
  'NON MESURÉ': 'st-inconnu',
};

export function badgeStatut(s) {
  if (!s) return '';
  const c = codeStatut(s);
  return `<span class="badge ${CLASSES_STATUT[c] || 'st-autre'}" title="${esc(s)}">${esc(c || s)}</span>`;
}

const LIB_FAIS = {
  INCONNU: 'INCONNU', FAVORABLE_SOUS_RESERVE: 'FAVORABLE SOUS RÉSERVE', INDETERMINE: 'INDÉTERMINÉ', DEFAVORABLE: 'DÉFAVORABLE',
};
export function badgeFaisabilite(s) {
  return `<span class="badge fais-${esc(s)}">${esc(LIB_FAIS[s] || s)}</span>`;
}

export const LIB_TYPE = {
  drain_perfore: 'Drain perforé',
  collecteur_prive: 'Collecteur privé',
  branchement_public: 'Branchement public',
  refoulement: 'Refoulement',
  regard_curage_amont: 'Regard de curage amont',
  regard_curage: 'Regard de curage',
  regard_collecte_decantation: 'Regard de collecte / décantation',
  regard_visite: 'Regard de visite',
  regard_jonction_anti_refoulement: 'Regard de jonction anti-refoulement',
  boite_branchement_public: 'Boîte de branchement public',
  raccordement_collecteur_public_presume: 'Raccordement au collecteur public (présumé)',
  puisard_relevage: 'Puisard de relevage',
  puisard_infiltration: 'Puisard d\'infiltration',
};

export const COULEURS = {
  drain_perfore: '#1aa64d',
  collecteur_prive: '#1a66e6',
  branchement_public: '#7333bf',
  refoulement: '#d9268c',
  regard: '#3a3f44',
};

export function telecharger(nomFichier, contenu, type) {
  const blob = new Blob([contenu], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = nomFichier;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

/** Recherche d'une entité (nœud / tronçon) du modèle par id, toutes variantes. */
export function entiteModele(id) {
  const m = etat.donnees.modele;
  if (!m || !id) return null;
  for (const [V, v] of Object.entries(m.variantes)) {
    const n = v.noeuds.find((x) => x.id === id);
    if (n) return { genre: 'noeud', variante: V, obj: n };
    const t = v.troncons.find((x) => x.id === id);
    if (t) return { genre: 'troncon', variante: V, obj: t };
  }
  return null;
}

// Registre des objets non issus du modèle (couches SIG, objets GLB) : id -> { props, couche }
export const registre = new Map();
export function enregistrerObjet(id, props, couche) {
  if (!id) return;
  const ex = registre.get(id);
  registre.set(id, { props: { ...(ex?.props || {}), ...props }, couche: couche || ex?.couche });
}

export const PRINCIPES = {
  A: 'puisard d\'infiltration sur AC0268, sans rejet au réseau (perméabilité et nappe NON mesurées)',
  B: 'branchement gravitaire neuf au pluvial présumé de l\'impasse du Haumont (SAGe)',
  C: 'puisard de relevage (pompe) + refoulement vers le pluvial présumé nord (impasse du Haumont)',
};

/** Révision du projet lue dans le modèle (repli : « AVP »). */
export function revision() {
  return etat.donnees.modele?.revision || 'AVP';
}

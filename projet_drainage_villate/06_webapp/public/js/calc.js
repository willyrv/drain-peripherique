// calc.js — formules hydrauliques et altimétriques (unités SI : m, m/m, m3/s sauf mention).
// Réimplémentation fidèle de villate/hydraulique.py et de la propagation de villate/conception.py.
// Module pur (aucun accès au DOM) : importable par le navigateur et par Node (07_verification/tests/test_calc.mjs).

export const STATUTS_FAISABILITE = ['INCONNU', 'FAVORABLE_SOUS_RESERVE', 'INDETERMINE', 'DEFAVORABLE'];

/** Pente = (fil d'eau amont − fil d'eau aval) / longueur horizontale. Positive = écoulement vers l'aval. */
export function pente(zAmont, zAval, longueur) {
  if (!(longueur > 0)) throw new RangeError('longueur horizontale nulle ou négative');
  return (zAmont - zAval) / longueur;
}

export function filEauAval(zAmont, longueur, penteMM) {
  return zAmont - penteMM * longueur;
}

/**
 * Propage les fils d'eau de l'amont vers l'aval.
 * z_i = min(z_sortie_{i−1} − pente_min·L_i, TN_i − prof_min) ; sortie_i = z_i − chute_i.
 * @returns {{zIn:number[], zOut:number[]}}
 */
export function propagerFilsEau(tn, longueurs, zDepart, penteMin, profondeurMin, chutes) {
  const ch = chutes || tn.map(() => 0);
  const zIn = [zDepart];
  const zOut = [zDepart - ch[0]];
  for (let i = 1; i <= longueurs.length; i++) {
    const z = Math.min(zOut[i - 1] - penteMin * longueurs[i - 1], tn[i] - profondeurMin);
    zIn.push(z);
    zOut.push(z - ch[i]);
  }
  return { zIn, zOut };
}

export function sectionPleine(dInt) {
  return Math.PI * dInt * dInt / 4;
}

/** Manning-Strickler pleine section : Q = K·(πD²/4)·(D/4)^(2/3)·√I (m3/s). */
export function manningStricklerPlein(dInt, penteMM, K) {
  if (!(penteMM > 0)) return 0;
  return K * sectionPleine(dInt) * Math.pow(dInt / 4, 2 / 3) * Math.sqrt(penteMM);
}

/**
 * Remplissage partiel : hauteur relative y/D et vitesse (m/s) pour un débit q (m3/s),
 * par dichotomie sur l'angle mouillé θ (A = D²/8·(θ − sin θ), P = D·θ/2).
 * Retourne {yD: Infinity, v: NaN} si q dépasse le débit maximal (mise en charge).
 */
export function remplissagePartiel(dInt, penteMM, K, q) {
  if (!(q > 0)) return { yD: 0, v: 0 };
  if (!(penteMM > 0)) return { yD: Infinity, v: NaN };
  const Q = (theta) => {
    const A = dInt * dInt / 8 * (theta - Math.sin(theta));
    const P = dInt * theta / 2;
    return { q: K * A * Math.pow(A / P, 2 / 3) * Math.sqrt(penteMM), A };
  };
  let tmax = 0, qmax = -Infinity;
  for (let i = 1; i <= 1000; i++) {
    const t = i / 1000 * 2 * Math.PI;
    const qq = Q(t).q;
    if (qq > qmax) { qmax = qq; tmax = t; }
  }
  if (q > qmax) return { yD: Infinity, v: NaN };
  let lo = 1e-6, hi = tmax;
  for (let k = 0; k < 100; k++) {
    const mid = (lo + hi) / 2;
    if (Q(mid).q < q) lo = mid; else hi = mid;
  }
  const th = (lo + hi) / 2;
  const y = dInt / 2 * (1 - Math.cos(th / 2));
  return { yD: y / dInt, v: q / Q(th).A };
}

/**
 * Faisabilité gravitaire : compare la cote d'arrivée du branchement au fil d'eau du collecteur public.
 * Jamais de statut « conforme ».
 */
export function faisabilite(zArrivee, zColl, incertitude = 0.15) {
  if (zColl === null || zColl === undefined || zColl === '' || Number.isNaN(Number(zColl))) {
    return { statut: 'INCONNU', marge: null };
  }
  const marge = zArrivee - Number(zColl);
  if (marge > incertitude) return { statut: 'FAVORABLE_SOUS_RESERVE', marge };
  if (marge >= -incertitude) return { statut: 'INDETERMINE', marge };
  return { statut: 'DEFAVORABLE', marge };
}

export const LIBELLES_FAISABILITE = {
  INCONNU: 'INCONNU — cote du collecteur non renseignée',
  FAVORABLE_SOUS_RESERVE: 'FAVORABLE SOUS RÉSERVE (relevé et accord SAGe requis)',
  INDETERMINE: 'INDÉTERMINÉ — marge dans l\'incertitude',
  DEFAVORABLE: 'DÉFAVORABLE — gravitaire impossible dans ce scénario',
};

const dist = (a, b) => Math.hypot(b.x - a.x, b.y - a.y);

/** Chemin ordonné amont → aval (RC1 → … → COLL) d'une variante du modèle. */
export function cheminVariante(variante) {
  const nd = Object.fromEntries(variante.noeuds.map((n) => [n.id, n]));
  const parDe = Object.fromEntries(variante.troncons.map((t) => [t.de, t]));
  const vers = new Set(variante.troncons.map((t) => t.vers));
  const depart = variante.troncons.map((t) => t.de).find((d) => !vers.has(d));
  const troncons = [];
  const noeuds = [nd[depart]];
  let cur = depart;
  const vus = new Set();
  while (parDe[cur] && !vus.has(cur)) {
    vus.add(cur);
    const t = parDe[cur];
    troncons.push(t);
    noeuds.push(nd[t.vers]);
    cur = t.vers;
  }
  return { noeuds, troncons };
}

/** Paramètres de simulation par défaut, issus du modèle approuvé. */
export function parametresDefaut(modele, cleVariante) {
  const P = (k, d) => (modele.parametres?.[k]?.valeur ?? d);
  const v = modele.variantes[cleVariante];
  const drain = v.troncons.find((t) => t.type === 'drain_perfore');
  const coll = v.troncons.find((t) => t.type === 'collecteur_prive');
  const cote = P('cote_fe_collecteur_public', null);
  return {
    variante: cleVariante,
    cote_collecteur: cote === null ? null : Number(cote),
    pente_collecteur: P('pente_collecteur', 0.01),
    profondeur_min_drain: drain?.profondeur_min ?? P('profondeur_min_drain', 0.5),
    d_int_collecteur: coll?.d_int ?? (P('diam_collecteur_ext', 0.1) - 2 * P('epaisseur_collecteur', 0.0032)),
    debit_l_s: 1.0,
    K: P('rugosite_strickler_pvc', 100),
    // paramètres fixes (non exposés en curseur) repris du modèle
    pente_min_drain: P('pente_min_drain', 0.005),
    pente_min_branchement: P('pente_min_branchement_public', 0.01),
    profondeur_min_collecteur: P('profondeur_min_collecteur', 0.6),
    chute_regard: P('chute_regard', 0.02),
    chute_clapet: P('chute_clapet', 0.05),
    couverture_min_public: P('couverture_min_public', 0.8),
    incertitude: P('incertitude_mnt', 0.15),
    K_drain: P('rugosite_strickler_drain', 70),
    profondeur_refoulement: 0.5,
  };
}

/**
 * Recalcule une variante avec des paramètres de scénario (même algorithme que conception.py).
 * Ne modifie jamais l'objet du modèle : renvoie de nouveaux objets.
 */
export function simulerVariante(variante, cle, p) {
  const { noeuds, troncons } = cheminVariante(variante);
  const N = (k) => noeuds.find((n) => n.cle === k);
  const tnOf = (n) => n.tn;
  const res = { noeuds: {}, troncons: [], alertes: [] };
  const setN = (n, fe_entree, fe_sortie) => { res.noeuds[n.id] = { id: n.id, cle: n.cle, tn: n.tn, fe_entree, fe_sortie }; };

  // 1. drain perforé RC1 → … → R1
  const iR1 = noeuds.findIndex((n) => n.cle === 'R1');
  const dr = noeuds.slice(0, iR1 + 1);
  const L = dr.slice(1).map((n, i) => dist(dr[i], n));
  const { zIn, zOut } = propagerFilsEau(dr.map(tnOf), L, tnOf(dr[0]) - p.profondeur_min_drain,
    p.pente_min_drain, p.profondeur_min_drain, dr.map(() => p.chute_regard));
  dr.forEach((n, i) => setN(n, zIn[i], zOut[i]));

  const tronconsSim = [];
  const pushT = (t, zA, zB, extra = {}) => tronconsSim.push({ t, z_amont: zA, z_aval: zB, ...extra });
  troncons.slice(0, iR1).forEach((t, i) => pushT(t, zOut[i], zIn[i + 1]));

  if (cle !== 'C') {
    const seq = ['R1', 'R3', 'R2', 'BB', 'COLL'];
    let z = zOut[iR1];
    for (let i = 1; i < seq.length; i++) {
      const a = N(seq[i - 1]), b = N(seq[i]);
      const Li = dist(a, b);
      const pe = seq[i] === 'COLL' ? p.pente_min_branchement : p.pente_collecteur;
      const zi = seq[i] === 'COLL' ? z - pe * Li : Math.min(z - pe * Li, b.tn - p.profondeur_min_collecteur);
      const chute = seq[i] === 'R2' ? p.chute_clapet : (seq[i] === 'R3' || seq[i] === 'BB') ? p.chute_regard : 0;
      const t = troncons.find((tt) => tt.de === a.id && tt.vers === b.id);
      pushT(t, z, zi);
      setN(b, zi, seq[i] === 'COLL' ? zi : zi - chute);
      z = zi - chute;
    }
  } else {
    const r1 = N('R1'), r3 = N('R3'), r2 = N('R2'), bb = N('BB'), coll = N('COLL');
    const pr = p.profondeur_refoulement;
    pushT(troncons.find((t) => t.de === r1.id), r1.tn - pr, r3.tn - pr, { refoulement: true });
    setN(r3, r3.tn - pr, r3.tn - pr - p.chute_clapet);
    pushT(troncons.find((t) => t.de === r3.id), r3.tn - pr, r2.tn - pr, { refoulement: true });
    const tBR = troncons.find((t) => t.type === 'branchement_public');
    const dExtBr = tBR?.d_ext ?? 0.16;
    const Lbb = dist(r2, bb);
    const zCov = bb.tn - p.couverture_min_public - dExtBr + p.pente_collecteur * Lbb + p.chute_regard;
    let z = Math.min(r2.tn - pr - p.chute_clapet, zCov);
    setN(r2, r2.tn - pr, z);
    const zbb = z - p.pente_collecteur * Lbb;
    pushT(troncons.find((t) => t.de === r2.id), z, zbb);
    setN(bb, zbb, zbb - p.chute_regard);
    z = zbb - p.chute_regard;
    const zc = z - p.pente_min_branchement * dist(bb, coll);
    pushT(tBR, z, zc);
    setN(coll, zc, zc);
  }

  // 2. calculs par tronçon
  const q = p.debit_l_s / 1000;
  for (const s of tronconsSim) {
    const t = s.t;
    const a = noeuds.find((n) => n.id === t.de), b = noeuds.find((n) => n.id === t.vers);
    const longueur = dist(a, b);
    const estRef = t.type === 'refoulement';
    const dInt = t.type === 'collecteur_prive' ? p.d_int_collecteur : t.d_int;
    const dExt = t.type === 'collecteur_prive' ? Math.max(t.d_ext, p.d_int_collecteur + 0.0064) : t.d_ext;
    const K = t.type === 'drain_perfore' ? t.K : estRef ? t.K : p.K;
    const pe = estRef ? null : pente(s.z_amont, s.z_aval, longueur);
    const profA = a.tn - s.z_amont, profB = b.tn - s.z_aval;
    const couverture = Math.min(profA, profB) - dExt;
    const r = {
      id: t.id, type: t.type, de: t.de, vers: t.vers, longueur, d_int: dInt, d_ext: dExt, K,
      z_amont: s.z_amont, z_aval: s.z_aval, pente: pe, tn_amont: a.tn, tn_aval: b.tn,
      profondeur_amont: profA, profondeur_aval: profB, couverture_min: couverture,
      capacite_l_s: null, remplissage: null, vitesse: null, alertes: [],
    };
    if (!estRef) {
      r.capacite_l_s = manningStricklerPlein(dInt, Math.max(pe, 0), K) * 1000;
      const rp = remplissagePartiel(dInt, pe, K, q);
      r.remplissage = rp.yD;
      r.vitesse = rp.v;
      if (pe <= 0) r.alertes.push('CONTRE-PENTE');
      else if (t.type === 'drain_perfore' && pe < p.pente_min_drain - 1.5e-3 / longueur) r.alertes.push('pente < minimum drain');
      else if (t.type !== 'drain_perfore' && pe < 0.005 - 1.5e-3 / longueur) r.alertes.push('pente insuffisante (< 0,5 %)');
      if (!Number.isFinite(rp.yD)) r.alertes.push('mise en charge au débit testé');
    }
    if (t.type === 'branchement_public' && couverture < p.couverture_min_public) {
      r.alertes.push(`couverture < ${String(p.couverture_min_public).replace('.', ',')} m (domaine public)`);
    }
    if (t.type === 'drain_perfore' && Math.min(profA, profB) < p.profondeur_min_drain - 1e-6) r.alertes.push('profondeur < minimum drain');
    if (profA > 1.3 || profB > 1.3) r.alertes.push('tranchée > 1,30 m : blindage obligatoire');
    if (profA < 0 || profB < 0) r.alertes.push('fil d\'eau au-dessus du TN');
    res.troncons.push(r);
    r.alertes.forEach((al) => res.alertes.push(`${t.id} : ${al}`));
  }
  const coll = N('COLL');
  res.z_arrivee = res.noeuds[coll.id].fe_entree;
  const f = faisabilite(res.z_arrivee, p.cote_collecteur, p.incertitude);
  res.statut = f.statut;
  res.marge = f.marge;
  if (p.cote_collecteur !== null && p.cote_collecteur !== undefined && Number.isFinite(Number(p.cote_collecteur))) {
    const couvPub = coll.tn - Number(p.cote_collecteur);
    res.profondeur_collecteur_public = couvPub;
  }
  res.profondeur_max = Math.max(...res.troncons.map((t) => Math.max(t.profondeur_amont, t.profondeur_aval)));
  return res;
}

/** Totaux de longueurs par type de tronçon. */
export function longueursParType(variante) {
  const out = { drain_perfore: 0, collecteur_prive: 0, branchement_public: 0, refoulement: 0 };
  for (const t of variante.troncons) out[t.type] = (out[t.type] || 0) + (t.longueur || 0);
  return out;
}

/** Aire (m²) d'un polygone plan [[x,y],…] (formule du lacet). */
export function airePolygone(pts) {
  let a = 0;
  for (let i = 0; i < pts.length; i++) {
    const [x1, y1] = pts[i];
    const [x2, y2] = pts[(i + 1) % pts.length];
    a += x1 * y2 - x2 * y1;
  }
  return Math.abs(a) / 2;
}

/** Longueur (m) d'une polyligne plane. */
export function longueurPolyligne(pts) {
  let l = 0;
  for (let i = 1; i < pts.length; i++) l += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  return l;
}

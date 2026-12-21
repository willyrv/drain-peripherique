// profils.js — profils en long (SVG), tableau des cotes, panneau de simulation (recalcul temps réel via calc.js).
import { etat, on, esc, nf, pct, badgeFaisabilite, telecharger, COULEURS, LIB_TYPE, selectionner } from './etat.js';
import { cheminVariante, parametresDefaut, simulerVariante, LIBELLES_FAISABILITE } from './calc.js';

let p = null;        // paramètres de simulation courants
let sim = null;      // résultat de simulation courant
const CHEMIN = '__chemin__';

export function init() {
  const m = etat.donnees.modele;
  if (!m) {
    document.getElementById('profil-svg').innerHTML = '<div class="alerte alerte-erreur">Modèle indisponible : profils impossibles.</div>';
    return;
  }
  document.getElementById('sim-prof-scen').textContent = nf(m.parametres.profondeur_collecteur_public_scenario?.valeur ?? 1.3, 2);
  brancherSimulation();
  on('variante', () => { reinitialiser(); remplirChoix(); rendre(); });
  on('profil-demande', (id) => { choisirProfil(id); });
  document.getElementById('profil-choix').addEventListener('change', rendre);
  window.addEventListener('resize', () => { if (!document.getElementById('vue-profils').hidden) rendreProfil(); });
  reinitialiser();
  remplirChoix();
  if (etat.profilDemande) choisirProfil(etat.profilDemande);
  rendre();
}

export function afficher() {
  if (etat.profilDemande) { choisirProfil(etat.profilDemande); etat.profilDemande = null; }
  rendreProfil();
}

function choisirProfil(id) {
  const sel = document.getElementById('profil-choix');
  if ([...sel.options].some((o) => o.value === id)) { sel.value = id; rendre(); }
}

function variante() { return etat.donnees.modele.variantes[etat.variante]; }

function remplirChoix() {
  const sel = document.getElementById('profil-choix');
  const { troncons } = cheminVariante(variante());
  const avant = sel.value;
  sel.innerHTML = `<option value="${CHEMIN}">Chemin complet ${etat.variante} : RC1 → COLL</option>`
    + troncons.map((t) => `<option value="${esc(t.id)}">${esc(t.id)} — ${esc(LIB_TYPE[t.type] || t.type)} (${nf(t.longueur, 1)} m)</option>`).join('');
  if ([...sel.options].some((o) => o.value === avant)) sel.value = avant;
}

function selectionProfil() {
  const v = variante();
  const ch = cheminVariante(v);
  const choix = document.getElementById('profil-choix').value;
  if (!choix || choix === CHEMIN) return ch;
  const t = ch.troncons.find((x) => x.id === choix);
  if (!t) return ch;
  const nd = (id) => v.noeuds.find((n) => n.id === id);
  return { troncons: [t], noeuds: [nd(t.de), nd(t.vers)] };
}

function rendre() {
  rendreProfil();
  rendreTableau();
  recalculer();
}

// ------------------------------------------------------------------ profil SVG
function rendreProfil() {
  const el = document.getElementById('profil-svg');
  const { troncons, noeuds } = selectionProfil();
  if (!troncons.length) { el.innerHTML = '<p class="vide">Aucun tronçon.</p>'; return; }
  const W = Math.max(320, el.clientWidth || 900);
  const H = W < 600 ? 300 : 360;
  const mg = { g: 58, d: 16, h: 34, b: 44 };
  // séries
  let d0 = 0;
  const tn = [], fe = [], gen = [], feSim = [], regards = [];
  const simT = sim ? Object.fromEntries(sim.troncons.map((t) => [t.id, t])) : {};
  for (const t of troncons) {
    for (const [d, z] of t.profil_tn || []) tn.push([d0 + d, z]);
    fe.push({ t, a: [d0, t.z_amont], b: [d0 + t.longueur, t.z_aval] });
    gen.push({ a: [d0, t.z_amont + t.d_ext], b: [d0 + t.longueur, t.z_aval + t.d_ext] });
    const s = simT[t.id];
    if (s) feSim.push({ a: [d0, s.z_amont], b: [d0 + t.longueur, s.z_aval], ecart: Math.max(Math.abs(s.z_amont - t.z_amont), Math.abs(s.z_aval - t.z_aval)) });
    regards.push({ d: d0, id: t.de });
    d0 += t.longueur;
  }
  regards.push({ d: d0, id: troncons[troncons.length - 1].vers });
  const nd = Object.fromEntries(noeuds.map((n) => [n.id, n]));
  const zs = [...tn.map((x) => x[1]), ...fe.flatMap((f) => [f.a[1], f.b[1]]), ...gen.flatMap((g) => [g.a[1], g.b[1]])];
  for (const r of regards) { const n = nd[r.id]; if (n) zs.push(n.fond_decantation ?? n.fond_puisard ?? n.fe_sortie ?? n.fe_arrivee_branchement ?? n.tn); }
  const afficheSim = feSim.some((f) => f.ecart > 0.001);
  if (afficheSim) zs.push(...feSim.flatMap((f) => [f.a[1], f.b[1]]));
  const zmin = Math.floor((Math.min(...zs) - 0.1) * 4) / 4, zmax = Math.ceil((Math.max(...zs) + 0.15) * 4) / 4;
  const X = (d) => mg.g + (d / d0) * (W - mg.g - mg.d);
  const Y = (z) => mg.h + ((zmax - z) / (zmax - zmin)) * (H - mg.h - mg.b);
  const mParPxH = d0 / (W - mg.g - mg.d), mParPxV = (zmax - zmin) / (H - mg.h - mg.b);
  const px = 0.0254 / 96; // taille d'un pixel CSS (m)
  const echH = Math.round(mParPxH / px), echV = Math.round(mParPxV / px);
  const pasX = d0 > 40 ? 5 : d0 > 12 ? 2 : d0 > 4 ? 1 : 0.5;
  const ticksX = []; for (let d = 0; d <= d0 + 1e-9; d += pasX) ticksX.push(d);
  const ticksY = []; for (let z = zmin; z <= zmax + 1e-9; z += 0.25) ticksY.push(z);
  const ligne = (pts) => pts.map((q, i) => `${i ? 'L' : 'M'}${X(q[0]).toFixed(1)},${Y(q[1]).toFixed(1)}`).join(' ');
  const couleur = (t) => COULEURS[t.type] || '#333';

  el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Profil en long" class="profil">
    <g class="grille">${ticksY.map((z) => `<line x1="${mg.g}" x2="${W - mg.d}" y1="${Y(z)}" y2="${Y(z)}"/><text x="${mg.g - 6}" y="${Y(z) + 4}" text-anchor="end">${nf(z, 2)}</text>`).join('')}
      ${ticksX.map((d) => `<line x1="${X(d)}" x2="${X(d)}" y1="${mg.h}" y2="${H - mg.b}"/><text x="${X(d)}" y="${H - mg.b + 15}" text-anchor="middle">${nf(d, d < 10 && pasX < 1 ? 1 : 0)}</text>`).join('')}</g>
    <text x="${(W + mg.g) / 2}" y="${H - 8}" text-anchor="middle" class="axe">distance cumulée (m)</text>
    <text x="14" y="${(H) / 2}" transform="rotate(-90 14 ${H / 2})" text-anchor="middle" class="axe">altitude (m NGF)</text>
    <path d="${ligne(tn)} L${X(d0)},${H - mg.b} L${X(0)},${H - mg.b} Z" class="sol"/>
    <path d="${ligne(tn)}" class="tn"/>
    ${gen.map((g, i) => `<path d="${ligne([g.a, g.b])}" class="gen" stroke="${couleur(fe[i].t)}"/>`).join('')}
    ${fe.map((f) => `<path d="${ligne([f.a, f.b])}" class="fe${f.t.type === 'refoulement' ? ' ref' : ''}" stroke="${couleur(f.t)}" data-id="${esc(f.t.id)}"><title>${esc(f.t.id)} : ${nf(f.t.z_amont, 3)} → ${nf(f.t.z_aval, 3)} m NGF</title></path>`).join('')}
    ${afficheSim ? feSim.map((f) => `<path d="${ligne([f.a, f.b])}" class="fe-sim"/>`).join('') : ''}
    ${regards.map((r) => {
      const n = nd[r.id]; if (!n) return '';
      const bas = n.fond_decantation ?? n.fond_puisard ?? Math.min(n.fe_sortie ?? Infinity, n.fe_entree ?? Infinity, n.fe_arrivee_branchement ?? Infinity);
      const presume = n.cle === 'COLL';
      return `<g class="regard${presume ? ' presume' : ''}" data-id="${esc(n.id)}"><line x1="${X(r.d)}" x2="${X(r.d)}" y1="${Y(n.tn)}" y2="${Y(Number.isFinite(bas) ? bas : n.tn - 0.5)}"/>
        <text x="${X(r.d)}" y="${mg.h - 8}" text-anchor="middle">${esc(n.cle)}${presume ? ' (présumé)' : ''}</text><title>${esc(n.id)} — TN ${nf(n.tn, 2)}</title></g>`;
    }).join('')}
  </svg>
  <div class="profil-legende">
    <span><i class="l tn"></i>TN (MNT LiDAR ±0,15 m)</span><span><i class="l fe"></i>Fil d'eau (modèle ${esc(etat.donnees.modele.revision)})</span>
    <span><i class="l gen"></i>Génératrice sup. (FE + Ø ext.)</span>${afficheSim ? '<span><i class="l fesim"></i>Fil d\'eau SIMULÉ</span>' : ''}
    <span><i class="l regard"></i>Regards (TN → fond)</span>
    <span class="echelle">Échelle à l'écran (96 dpi) : H 1:${echH} · V 1:${echV} · exagération verticale ×${nf(echH / echV, 1)}</span>
  </div>`;
  el.querySelectorAll('[data-id]').forEach((g) => g.addEventListener('click', () => selectionner(g.dataset.id, 'profil')));
}

function rendreTableau() {
  const { troncons } = selectionProfil();
  document.getElementById('profil-tableau').innerHTML = `<table class="tableau">
    <caption>Cotes et caractéristiques — modèle approuvé ${esc(etat.donnees.modele.revision)} (non modifié par la simulation)</caption>
    <thead><tr><th>Tronçon</th><th>Type</th><th>L (m)</th><th>FE amont</th><th>FE aval</th><th>Pente</th><th>TN amont</th><th>TN aval</th>
    <th>Prof. amont</th><th>Prof. aval</th><th>Couv. min</th><th>Ø int (mm)</th><th>Capacité pleine (L/s)</th><th>Contrôles</th><th>Statut</th></tr></thead>
    <tbody>${troncons.map((t) => `<tr>
      <td><a href="#/profils" data-selectionner="${esc(t.id)}">${esc(t.id)}</a></td><td><span class="pastille" style="background:${COULEURS[t.type]}"></span>${esc(LIB_TYPE[t.type] || t.type)}</td>
      <td>${nf(t.longueur, 2)}</td><td>${nf(t.z_amont, 3)}</td><td>${nf(t.z_aval, 3)}</td><td>${t.pente === null ? 'refoulement' : pct(t.pente, 2)}</td>
      <td>${nf(t.tn_amont, 2)}</td><td>${nf(t.tn_aval, 2)}</td><td>${nf(t.profondeur_amont, 2)}</td><td>${nf(t.profondeur_aval, 2)}</td>
      <td>${nf(t.couverture_min, 2)}</td><td>${nf(t.d_int * 1000, 1)}</td><td>${t.capacite_pleine_l_s === undefined ? '—' : nf(t.capacite_pleine_l_s, 2)}</td>
      <td>${(t.controles || []).map((c) => `<span class="${/OK/.test(c) ? 'ok' : 'ko'}">${esc(c)}</span>`).join('<br>')}</td><td>${esc(t.statut)}</td></tr>`).join('')}
    </tbody></table>`;
}

// ------------------------------------------------------------------ simulation
const CHAMPS = [
  // [id, clé, facteur d'affichage]
  ['sim-pente', 'pente_collecteur', 100],
  ['sim-prof', 'profondeur_min_drain', 1],
  ['sim-dint', 'd_int_collecteur', 1000],
  ['sim-debit', 'debit_l_s', 1],
  ['sim-k', 'K', 1],
];

function reinitialiser() {
  p = parametresDefaut(etat.donnees.modele, etat.variante);
  ecrireChamps();
}

function ecrireChamps() {
  for (const [id, cle, f] of CHAMPS) {
    const v = +(p[cle] * f).toFixed(4);
    document.getElementById(id).value = v;
    document.getElementById(`${id}-r`).value = v;
  }
  document.getElementById('sim-cote').value = p.cote_collecteur ?? '';
}

function brancherSimulation() {
  for (const [id, cle, f] of CHAMPS) {
    const num = document.getElementById(id), rng = document.getElementById(`${id}-r`);
    const maj = (src, autre) => {
      const v = Number(src.value);
      if (!Number.isFinite(v) || src.value === '') return;
      autre.value = v;
      p[cle] = v / f;
      recalculer();
    };
    num.addEventListener('input', () => maj(num, rng));
    rng.addEventListener('input', () => maj(rng, num));
  }
  const cote = document.getElementById('sim-cote');
  cote.addEventListener('input', () => {
    const v = cote.value.trim();
    p.cote_collecteur = v === '' || !Number.isFinite(Number(v)) ? null : Number(v);
    recalculer();
  });
  document.getElementById('sim-scenario').addEventListener('click', () => {
    const m = etat.donnees.modele;
    const coll = variante().noeuds.find((n) => n.cle === 'COLL');
    const prof = m.parametres.profondeur_collecteur_public_scenario?.valeur ?? 1.3;
    p.cote_collecteur = +(coll.tn - prof).toFixed(3);
    cote.value = p.cote_collecteur;
    recalculer();
  });
  document.getElementById('sim-cote-vider').addEventListener('click', () => { p.cote_collecteur = null; cote.value = ''; recalculer(); });
  document.getElementById('sim-reset').addEventListener('click', () => { reinitialiser(); recalculer(); rendreProfil(); });
  document.getElementById('sim-export').addEventListener('click', exporter);
}

function recalculer() {
  const el = document.getElementById('sim-resultats');
  try {
    sim = simulerVariante(variante(), etat.variante, p);
  } catch (e) {
    el.innerHTML = `<div class="alerte alerte-erreur">Calcul impossible : ${esc(e.message)}</div>`;
    return;
  }
  const v = variante();
  el.dataset.statut = sim.statut;
  el.dataset.zArrivee = sim.z_arrivee.toFixed(3);
  el.dataset.capacite = sim.troncons.map((t) => (t.capacite_l_s ?? 0).toFixed(3)).join(',');
  el.innerHTML = `
    <div class="sim-statut">
      <div>Faisabilité gravitaire (scénario) : ${badgeFaisabilite(sim.statut)}</div>
      <div class="note">${esc(LIBELLES_FAISABILITE[sim.statut])}</div>
      <dl class="dl-ligne">
        <dt>Fil d'eau d'arrivée du branchement</dt><dd><b>${nf(sim.z_arrivee, 3)} m NGF</b> (modèle : ${nf(v.faisabilite.cote_arrivee_branchement, 3)})</dd>
        <dt>Cote du collecteur (saisie)</dt><dd>${p.cote_collecteur === null ? '<b>inconnue</b>' : `${nf(p.cote_collecteur, 3)} m NGF — <i>valeur de scénario, non mesurée</i>`}</dd>
        <dt>Marge</dt><dd>${sim.marge === null ? '—' : `${nf(sim.marge, 3)} m`} (incertitude ±${nf(p.incertitude, 2)} m)</dd>
        <dt>Condition</dt><dd>gravitaire possible seulement si FE collecteur ≤ ${nf(sim.z_arrivee, 2)} m NGF (à relever)</dd>
        <dt>Profondeur max de tranchée (FE)</dt><dd>${nf(sim.profondeur_max, 2)} m</dd>
      </dl>
    </div>
    <div class="alertes-sim">${sim.alertes.length ? `<h4>Alertes (${sim.alertes.length})</h4><ul>${sim.alertes.map((a) => `<li>${esc(a)}</li>`).join('')}</ul>` : '<p class="ok">Aucune alerte géométrique dans ce scénario (sous hypothèses).</p>'}</div>
    <div class="tableau-defilant"><table class="tableau compact">
      <thead><tr><th>Tronçon</th><th>FE amont</th><th>FE aval</th><th>Pente</th><th>Ø int (mm)</th><th>K</th><th>Q plein (L/s)</th><th>y/D à ${nf(p.debit_l_s, 1)} L/s</th><th>V (m/s)</th><th>Prof. max</th><th>Couv. min</th></tr></thead>
      <tbody>${sim.troncons.map((t) => `<tr class="${t.alertes.length ? 'ligne-alerte' : ''}"><td>${esc(t.id)}</td><td>${nf(t.z_amont, 3)}</td><td>${nf(t.z_aval, 3)}</td>
        <td>${t.pente === null ? 'refoul.' : pct(t.pente, 2)}</td><td>${nf(t.d_int * 1000, 1)}</td><td>${nf(t.K, 0)}</td>
        <td>${t.capacite_l_s === null ? '—' : nf(t.capacite_l_s, 2)}</td>
        <td>${t.remplissage === null ? '—' : Number.isFinite(t.remplissage) ? pct(t.remplissage, 0) : '<b>en charge</b>'}</td>
        <td>${t.vitesse === null || !Number.isFinite(t.vitesse) ? '—' : nf(t.vitesse, 2)}</td>
        <td>${nf(Math.max(t.profondeur_amont, t.profondeur_aval), 2)}</td><td>${nf(t.couverture_min, 2)}</td></tr>`).join('')}</tbody></table></div>`;
  rendreProfil();
}

function exporter() {
  const m = etat.donnees.modele;
  const contenu = {
    type: 'scenario_simulation_drainage_villate',
    avertissement: 'SIMULATION — ne modifie pas le modèle approuvé ; valeurs de scénario non mesurées ; aucune conformité ni autorisation.',
    revision_modele: m.revision,
    variante: etat.variante,
    date_export: new Date().toISOString(),
    parametres: { ...p },
    resultats: {
      statut_faisabilite: sim.statut,
      marge_m: sim.marge,
      z_arrivee_branchement_m_ngf: +sim.z_arrivee.toFixed(3),
      alertes: sim.alertes,
      troncons: sim.troncons.map((t) => ({
        id: t.id, type: t.type, z_amont: +t.z_amont.toFixed(3), z_aval: +t.z_aval.toFixed(3),
        pente: t.pente === null ? null : +t.pente.toFixed(5), capacite_l_s: t.capacite_l_s === null ? null : +t.capacite_l_s.toFixed(3),
        remplissage_y_D: t.remplissage === null || !Number.isFinite(t.remplissage) ? (t.remplissage === null ? null : 'en_charge') : +t.remplissage.toFixed(3),
        alertes: t.alertes,
      })),
    },
  };
  telecharger(`scenario_variante_${etat.variante}_${new Date().toISOString().slice(0, 10)}.json`, JSON.stringify(contenu, null, 2), 'application/json');
}

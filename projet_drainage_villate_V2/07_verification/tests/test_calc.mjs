// Test des formules de l'application web (06_webapp/public/js/calc.js) contre les cas partagés avec Python.
// Lancement : node 07_verification/tests/test_calc.mjs
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ici = dirname(fileURLToPath(import.meta.url));
const ROOT = join(ici, '..', '..');
const calc = await import(pathToFileURL(join(ROOT, '06_webapp', 'public', 'js', 'calc.js')).href);
const cas = JSON.parse(readFileSync(join(ici, 'cas_calcul.json'), 'utf8'));

let ok = 0, ko = 0;
function verifier(cond, msg) {
  if (cond) { ok++; console.log('  OK  ', msg); } else { ko++; console.error('  ÉCHEC', msg); }
}
const proche = (a, b, rel) => Math.abs(a - b) <= rel * Math.abs(b);

console.log('Manning-Strickler pleine section (L/s, tolérance relative 1e-3)');
for (const c of cas.manning) {
  const q = calc.manningStricklerPlein(c.d, c.i, c.K) * 1000;
  verifier(proche(q, c.q_l_s, 1e-3), `D=${c.d} I=${c.i} K=${c.K} → ${q.toFixed(6)} (attendu ${c.q_l_s})`);
}

console.log('Faisabilité gravitaire');
for (const c of cas.faisabilite) {
  const f = calc.faisabilite(c.z_arrivee, c.z_collecteur, c.incertitude);
  verifier(f.statut === c.statut, `z_arr=${c.z_arrivee} z_coll=${c.z_collecteur} → ${f.statut} (attendu ${c.statut})`);
  verifier(f.statut !== 'CONFORME', 'aucun statut « conforme »');
}

console.log('Infiltration (variante A) — cas issus de conception.faisabilite_infiltration');
for (const c of cas.infiltration || []) {
  const f = calc.faisabiliteInfiltration(c);
  verifier(f.statut === c.statut && Math.abs(f.duree_vidange_h - c.duree_vidange_h) <= 0.051
    && Math.abs(f.volume_entrant_m3 - c.volume_entrant_m3) <= 0.0051,
  `k=${c.permeabilite} V=${c.volume_utile_m3} A=${c.surface_infiltration_m2} → ${f.statut}, vidange ${f.duree_vidange_h.toFixed(1)} h (attendu ${c.statut}, ${c.duree_vidange_h} h)`);
}
verifier(calc.faisabiliteInfiltration({ ...(cas.infiltration || [{}])[0], permeabilite: null }).statut === 'INCONNU', 'infiltration : perméabilité vide → INCONNU');
const gp = calc.geometriePuisard(167.309, 166.061, 1.0);
verifier(gp.volume_utile_m3 === 0.98 && gp.surface_infiltration_m2 === 2.75, `géométrie puisard Ø1,00 hu=1,248 m → V=${gp.volume_utile_m3} m³, A=${gp.surface_infiltration_m2} m²`);

console.log('Propriétés complémentaires (identiques à test_hydraulique.py)');
verifier(Math.abs(calc.pente(167.5, 167.3, 20) - 0.01) < 1e-12, 'pente 1 % sur 20 m');
verifier(calc.pente(167.3, 167.5, 20) < 0, 'contre-pente détectée');
let leve = false; try { calc.pente(1, 0, 0); } catch { leve = true; }
verifier(leve, 'longueur nulle refusée');
const { zIn, zOut } = calc.propagerFilsEau([168.4, 168.1, 168.05], [13, 13], 167.9, 0.005, 0.5, [0.02, 0.02, 0.02]);
verifier([1, 2].every((i) => [168.4, 168.1, 168.05][i] - zIn[i] >= 0.5 - 1e-9 && (zOut[i - 1] - zIn[i]) / 13 >= 0.005 - 1e-9),
  'propagation : profondeur et pente minimales respectées');
const qf = calc.manningStricklerPlein(0.0936, 0.01, 100);
const r1 = calc.remplissagePartiel(0.0936, 0.01, 100, qf);
verifier(r1.yD > 0.75 && r1.yD < 0.9, `remplissage à Q plein : y/D=${r1.yD.toFixed(3)} ∈ ]0,75 ; 0,9[`);
const r2 = calc.remplissagePartiel(0.0936, 0.01, 100, qf * 0.1);
verifier(r2.yD > 0.15 && r2.yD < 0.35, `remplissage à 10 % : y/D=${r2.yD.toFixed(3)} ∈ ]0,15 ; 0,35[`);
verifier(calc.remplissagePartiel(0.0936, 0.01, 100, qf * 2).yD === Infinity, 'mise en charge détectée à 2·Q plein');

// Cohérence avec le modèle approuvé : la simulation aux paramètres par défaut reproduit les fils d'eau du modèle.
const fModele = join(ROOT, '06_webapp', 'public', 'data', 'modele_donnees.json');
let modele = null;
try { modele = JSON.parse(readFileSync(fModele, 'utf8')); } catch { console.log('  (modèle absent : contrôle de cohérence ignoré)'); }
if (modele) {
  console.log('Simulation aux paramètres par défaut = modèle AVP (±2 mm)');
  for (const V of Object.keys(modele.variantes)) {
    const v = modele.variantes[V];
    const p = calc.parametresDefaut(modele, V);
    const s = calc.simulerVariante(v, V, p);
    const ecartMax = Math.max(...v.troncons.filter((t) => t.type !== 'refoulement').map((t) => {
      const st = s.troncons.find((x) => x.id === t.id);
      return Math.max(Math.abs(st.z_amont - t.z_amont), Math.abs(st.z_aval - t.z_aval));
    }));
    verifier(ecartMax <= 0.002, `variante ${V} : écart max fils d'eau ${(ecartMax * 1000).toFixed(2)} mm`);
    const fa = v.faisabilite;
    if (fa.type === 'infiltration') {
      // pas de COLL ni de cote d'arrivée : on compare la vidange et le statut de la simulation du modèle
      const ms = fa.simulation;
      verifier(fa.cote_arrivee_branchement === null && s.z_arrivee === null && s.marge === null,
        `variante ${V} : pas de cote d'arrivée (null) ni de marge`);
      verifier(Math.abs(s.infiltration.duree_vidange_h - ms.duree_vidange_h) <= 0.051,
        `variante ${V} : vidange ${s.infiltration.duree_vidange_h.toFixed(1)} h vs modèle ${ms.duree_vidange_h} h`);
      verifier(s.statut === ms.statut, `variante ${V} : statut simulé ${s.statut} vs modèle ${ms.statut}`);
      verifier(s.infiltration.volume_utile_m3 === ms.volume_utile_m3 && s.infiltration.surface_infiltration_m2 === ms.surface_infiltration_m2
        && Math.abs(s.infiltration.volume_entrant_m3 - ms.volume_entrant_m3) <= 0.0051,
      `variante ${V} : volume utile ${s.infiltration.volume_utile_m3} m³, surface ${s.infiltration.surface_infiltration_m2} m², volume entrant ${s.infiltration.volume_entrant_m3.toFixed(2)} m³`);
      const pi = v.noeuds.find((n) => n.type === 'puisard_infiltration');
      verifier(Math.abs(s.infiltration.fe_arrivee_puisard - pi.fe_entree) <= 0.002, `variante ${V} : FE d'arrivée au puisard ${s.infiltration.fe_arrivee_puisard.toFixed(3)} vs ${pi.fe_entree}`);
      verifier(fa.reelle.statut === 'INCONNU', `variante ${V} : statut réel INCONNU (perméabilité non mesurée)`);
    } else {
      verifier(Math.abs(s.z_arrivee - fa.cote_arrivee_branchement) <= 0.002,
        `variante ${V} : arrivée ${s.z_arrivee.toFixed(3)} vs modèle ${fa.cote_arrivee_branchement}`);
      verifier(s.statut === 'INCONNU', `variante ${V} : statut réel INCONNU (cote collecteur non renseignée)`);
      const sc = fa.simulation?.cote_collecteur_scenario;
      if (sc !== undefined && sc !== null) {
        const s2 = calc.simulerVariante(v, V, { ...p, cote_collecteur: sc });
        verifier(s2.statut === fa.simulation.statut && Math.abs(s2.marge - fa.simulation.marge) <= 0.002,
          `variante ${V} : scénario ${sc} → ${s2.statut}, marge ${s2.marge.toFixed(3)} (modèle ${fa.simulation.statut}, ${fa.simulation.marge})`);
      }
    }
  }
}

console.log(`\n${ok} vérifications réussies, ${ko} échec(s).`);
process.exit(ko ? 1 : 0);

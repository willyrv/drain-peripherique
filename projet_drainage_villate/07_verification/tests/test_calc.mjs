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
    verifier(Math.abs(s.z_arrivee - v.faisabilite.cote_arrivee_branchement) <= 0.002,
      `variante ${V} : arrivée ${s.z_arrivee.toFixed(3)} vs modèle ${v.faisabilite.cote_arrivee_branchement}`);
    verifier(s.statut === 'INCONNU', `variante ${V} : statut réel INCONNU (cote collecteur non renseignée)`);
  }
}

console.log(`\n${ok} vérifications réussies, ${ko} échec(s).`);
process.exit(ko ? 1 : 0);

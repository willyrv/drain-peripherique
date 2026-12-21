// Copie les bibliothèques installées (versions verrouillées par package-lock.json) dans public/vendor/.
// Usage : npm ci && npm run vendor
import { cpSync, mkdirSync, rmSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const ici = dirname(fileURLToPath(import.meta.url));
const nm = join(ici, 'node_modules');
const dest = join(ici, '..', 'public', 'vendor');

const fichiers = [
  ['maplibre-gl/dist/maplibre-gl.js', 'maplibre-gl/maplibre-gl.js'],
  ['maplibre-gl/dist/maplibre-gl.css', 'maplibre-gl/maplibre-gl.css'],
  ['maplibre-gl/LICENSE.txt', 'maplibre-gl/LICENSE.txt'],
  ['proj4/dist/proj4.js', 'proj4/proj4.js'],
  ['proj4/LICENSE.md', 'proj4/LICENSE.md'],
  ['three/build/three.module.js', 'three/three.module.js'],
  ['three/LICENSE', 'three/LICENSE'],
  ['three/examples/jsm/loaders/GLTFLoader.js', 'three/addons/loaders/GLTFLoader.js'],
  ['three/examples/jsm/controls/OrbitControls.js', 'three/addons/controls/OrbitControls.js'],
  ['three/examples/jsm/utils/BufferGeometryUtils.js', 'three/addons/utils/BufferGeometryUtils.js'],
];

if (existsSync(dest)) rmSync(dest, { recursive: true, force: true });
let n = 0;
for (const [src, dst] of fichiers) {
  const s = join(nm, src);
  if (!existsSync(s)) { console.error('Manquant :', s, '— lancer « npm ci » d\'abord'); process.exit(1); }
  const d = join(dest, dst);
  mkdirSync(dirname(d), { recursive: true });
  cpSync(s, d);
  n++;
}
console.log(`${n} fichiers copiés dans ${dest}`);

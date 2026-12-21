// variantes.js — comparateur A/B/C calculé depuis modele_donnees.json, nomenclature.json et documents.json.
import { etat, on, esc, nf, badgeFaisabilite, badgeStatut, choisirVariante, codeStatut, PRINCIPES, LIB_TYPE } from './etat.js';
import { longueursParType, typeExutoire } from './calc.js';

export function init() {
  rendre();
  on('variante', rendre);
}
export function afficher() { rendre(); }

const TEXTES = {
  entretien: {
    A: 'Curage annuel des regards (RC1, R1 décantation) ; contrôle du colmatage du puisard (décantation amont indispensable), remplacement éventuel du gravier/géotextile.',
    B: 'Curage annuel des regards (RC1, R1 décantation, R3) ; contrôle du clapet anti-retour R2 ; boîte de branchement SAGe (domaine public).',
    C: 'Curage des regards ; entretien de la pompe (flotteur, clapet, alarme), nettoyage du puisard de relevage ; contrôle du clapet R2.',
  },
  avantages: {
    A: 'Aucun rejet au réseau public ni travaux sous l\'impasse ; pas d\'autorisation de branchement SAGe ; ouvrages entièrement sur AC0268.',
    B: 'Gravitaire, sans énergie ; exutoire au plus court (côté nord, impasse du Haumont) ; voir la cote d\'arrivée et la marge simulée (scénario, non mesurée) ci-dessus.',
    C: 'Drain moins profond ; utile seulement si la partie privée ne peut pas être gravitaire. Aucun gain altimétrique au raccordement par rapport à B.',
  },
  risques: {
    A: 'Perméabilité et nappe NON mesurées : en sol argileux (perméabilité de scénario) la vidange est très lente ; risque de réhumidifier les argiles (B2).',
    B: 'Gravitaire impossible si le fil d\'eau du pluvial de l\'impasse est plus haut que la cote d\'arrivée requise ; statut public d\'AC0131 à vérifier ; tranchée proche de la limite mitoyenne.',
    C: 'Dépend d\'une pompe (panne, coupure électrique) ; acceptation du relevage par le SAGe à obtenir ; même cote d\'arrivée que B (couverture du branchement public).',
  },
  autorisations: {
    A: ['Compatibilité de l\'infiltration avec le règlement pluvial (essai de perméabilité, nappe)', 'Étude G12/G5 (argiles B2, sous-sol)', 'DT-DICT'],
    B: ['Admission des eaux de drainage au réseau EP (SAGe, art. 31)', 'Création du branchement sous l\'impasse du Haumont par le SAGe (devis, délais)',
      'Permission de voirie, impasse du Haumont (gestionnaire à confirmer en mairie, REF-VOI-1.1)', 'Vérification du statut public d\'AC0131', 'DT-DICT'],
    C: ['Admission des eaux de drainage au réseau EP (SAGe, art. 31)', 'Acceptation d\'un relevage par le SAGe', 'Création du branchement / boîte EP sous l\'impasse du Haumont par le SAGe',
      'Permission de voirie, impasse du Haumont (gestionnaire à confirmer en mairie, REF-VOI-1.1)', 'Vérification du statut public d\'AC0131', 'DT-DICT'],
  },
};

const fmtK = (k) => (k === null || k === undefined || !Number.isFinite(Number(k)) ? '—'
  : Number(k).toExponential(1).replace(/\.0e/, 'e').replace('e-', 'e−').replace('.', ','));

/** Cellule « exutoire / cote d'arrivée » : cote pour le gravitaire, indicateurs d'infiltration pour A. */
function celluleArrivee(c) {
  const fa = c.v.faisabilite || {};
  if (c.infiltr) {
    const pi = c.v.noeuds.find((n) => n.type === 'puisard_infiltration');
    return `<b>Sans objet</b> (infiltration, pas de rejet)<br>Puisard Ø${nf(pi?.diametre, 2)} m, fond ${nf(pi?.fond_puisard, 2)} m NGF,
      à ${nf(pi?.distance_bati_m, 1)} m du bâti et ${nf(pi?.distance_limite_m, 1)} m des limites
      <br><span class="note">${esc(fa.niveau_raccordement_minimal_requis || '')}</span>`;
  }
  return `<b>${nf(fa.cote_arrivee_branchement, 2)} m NGF</b><br><span class="note">${esc(fa.niveau_raccordement_minimal_requis || '')}</span>`;
}

function celluleSimulee(c) {
  const s = c.v.faisabilite?.simulation || {};
  if (c.infiltr) {
    return `${badgeFaisabilite(s.statut)} vidange ${nf(s.duree_vidange_h, 0)} h (max. ${nf(etat.donnees.modele.parametres.duree_vidange_max?.valeur, 0)} h)
      <br>k = ${esc(fmtK(s.permeabilite_scenario))} m/s (min. ${esc(fmtK(s.permeabilite_min))}) · volume utile ${nf(s.volume_utile_m3, 2)} m³ / entrant ${nf(s.volume_entrant_m3, 2)} m³
      <br><span class="note">${esc(s.avertissement || '')}</span>`;
  }
  return `${badgeFaisabilite(s.statut)} marge ${nf(s.marge, 3)} m<br><span class="note">${esc(s.avertissement || '')}</span>`;
}

function plansVariante(V) {
  const d = etat.donnees.documents;
  if (!d) return null;
  // noms de fichiers génériques : champ « variante » s'il existe, sinon « Projet_A », « variante A », « _A.pdf »…
  const motif = new RegExp(`(projet|variante)[ _-]*${V}(?![A-Za-z0-9])|_${V}\\.[a-z0-9]+$`, 'i');
  const tous = ['plans', 'etudes', 'sources', 'sig', 'maquette'].flatMap((k) => d[k] || []);
  return tous.filter((x) => (x.variante ? String(x.variante).toUpperCase() === V : motif.test(`${x.titre || ''} ${x.fichier || ''}`) || motif.test(String(x.fichier || ''))));
}

function calcul(V) {
  const m = etat.donnees.modele;
  const v = m.variantes[V];
  const L = longueursParType(v);
  const ouvrages = v.noeuds.filter((n) => n.type !== 'raccordement_collecteur_public_presume');
  const profMax = Math.max(...v.troncons.map((t) => Math.max(t.profondeur_amont, t.profondeur_aval)));
  const ctl = [...new Set(v.troncons.flatMap((t) => (t.controles || []).filter((c) => !/^OK/.test(c)).map((c) => `${t.id} : ${c}`)))];
  const nom = (etat.donnees.nomenclature || []).filter((l) => l.variante === V);
  const somme = (poste, unite) => nom.filter((l) => l.poste === poste && l.unite === unite).reduce((s, l) => s + (Number(l.quantite) || 0), 0);
  const refoul = v.troncons.some((t) => t.type === 'refoulement');
  const aVerif = [...v.noeuds, ...v.troncons].filter((o) => codeStatut(o.statut) === 'A_VERIFIER').map((o) => o.id);
  const infiltr = typeExutoire(v) === 'infiltration';
  return { v, L, ouvrages, profMax, ctl, nom, refoul, aVerif, infiltr,
    fouille: somme('fouille', 'm3'), nbOuvragesNom: somme('ouvrage', 'u'), reprofilage: somme('reprofilage', 'm2') };
}

function rendre() {
  const el = document.getElementById('variantes-contenu');
  el.classList.remove('chargement');
  const m = etat.donnees.modele;
  if (!m) { el.innerHTML = '<div class="alerte alerte-erreur">Modèle indisponible.</div>'; return; }
  const Vs = Object.keys(m.variantes).sort();
  const C = Object.fromEntries(Vs.map((V) => [V, calcul(V)]));
  const P = m.parametres;
  const lit = P.lit_pose?.valeur ?? 0;
  const col = (fn) => Vs.map((V) => `<td class="${V === etat.variante ? 'courante' : ''}">${fn(V, C[V])}</td>`).join('');
  const nomManquante = !etat.donnees.nomenclature;
  const docsManquants = !etat.donnees.documents;
  const coteB = m.variantes.B?.faisabilite?.cote_arrivee_branchement;
  const kMin = P.permeabilite_min_infiltration?.valeur;

  el.innerHTML = `
  <div class="alerte">Aucune variante n'est <b>autorisée</b> ni « conforme » : comparaison d'avant-projet sous hypothèses (${esc(m.revision)}). Cote du pluvial de l'impasse du Haumont <b>inconnue</b> ; perméabilité du sol et nappe <b>non mesurées</b>.</div>
  <div class="tableau-defilant"><table class="tableau comparateur">
    <thead><tr><th>Critère</th>${Vs.map((V) => `<th class="${V === etat.variante ? 'courante' : ''}">Variante ${V}
      <button class="btn btn-mini" data-choisir="${V}" ${V === etat.variante ? 'disabled' : ''}>${V === etat.variante ? 'courante' : 'choisir'}</button></th>`).join('')}</tr></thead>
    <tbody>
      <tr><th>Principe</th>${col((V) => esc(PRINCIPES[V]))}</tr>
      <tr><th>Exutoire</th>${col((V, c) => (c.infiltr ? 'Infiltration sur AC0268 (puisard)' : 'Pluvial présumé de l\'impasse du Haumont (côté nord)'))}</tr>
      <tr><th>Drain perforé</th>${col((V, c) => `${nf(c.L.drain_perfore, 1)} m`)}</tr>
      <tr><th>Collecteur privé</th>${col((V, c) => `${nf(c.L.collecteur_prive, 1)} m`)}</tr>
      <tr><th>Refoulement</th>${col((V, c) => `${nf(c.L.refoulement, 1)} m`)}</tr>
      <tr><th>Branchement public</th>${col((V, c) => `${nf(c.L.branchement_public, 1)} m ${badgeStatut(c.v.troncons.find((t) => t.type === 'branchement_public')?.statut)}`)}</tr>
      <tr><th>Ouvrages</th>${col((V, c) => `<b>${c.ouvrages.length}</b><br><span class="note">${c.ouvrages.map((n) => esc(n.cle)).join(', ')}</span>`)}</tr>
      <tr><th>Profondeur max de tranchée</th>${col((V, c) => `${nf(c.profMax, 2)} m au fil d'eau (+${nf(lit, 2)} m lit de pose)${c.profMax + lit > 1.3 ? '<br><span class="ko">&gt; 1,30 m : blindage</span>' : ''}`)}</tr>
      <tr><th>Fil d'eau d'arrivée requis / condition</th>${col((V, c) => celluleArrivee(c))}</tr>
      <tr><th>Faisabilité réelle</th>${col((V, c) => badgeFaisabilite(c.v.faisabilite?.reelle?.statut))}</tr>
      <tr><th>Faisabilité simulée</th>${col((V, c) => celluleSimulee(c))}</tr>
      <tr><th>Énergie / pompe</th>${col((V, c) => (c.refoul
        ? `Pompe de relevage, HMT ≈ ${nf(P.hauteur_manometrique_relevage?.valeur, 1)} m (${esc(P.hauteur_manometrique_relevage?.statut)}), puisard ${nf(P.volume_puisard_relevage?.valeur, 1)} m³ ; alimentation électrique + alarme`
        : c.infiltr ? 'Aucune — gravitaire jusqu\'au puisard, puis infiltration' : 'Aucune — écoulement gravitaire'))}</tr>
      <tr><th>Entretien</th>${col((V) => esc(TEXTES.entretien[V]))}</tr>
      <tr><th>Risques</th>${col((V, c) => `${esc(TEXTES.risques[V])}${c.ctl.length ? `<ul class="mini">${c.ctl.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}${c.aVerif.length ? `<p class="note">À vérifier : ${c.aVerif.map(esc).join(', ')}</p>` : ''}`)}</tr>
      <tr><th>Autorisations requises</th>${col((V) => `<ul class="mini">${TEXTES.autorisations[V].map((a) => `<li>${esc(a)} — <i>non obtenue</i></li>`).join('')}</ul>`)}</tr>
      <tr><th>Avantages</th>${col((V) => esc(TEXTES.avantages[V]))}</tr>
      <tr><th>Nomenclature</th>${col((V, c) => (nomManquante ? '<span class="ko">nomenclature.json indisponible</span>'
        : `${c.nom.length} lignes · fouille ${nf(c.fouille, 2)} m³ · ${nf(c.nbOuvragesNom, 0)} ouvrage(s) à fournir · reprofilage ${nf(c.reprofilage, 1)} m²`))}</tr>
      <tr><th>Plans</th>${col((V) => {
        if (docsManquants) return '<span class="ko">documents.json indisponible</span>';
        const pl = plansVariante(V);
        return pl.length ? pl.map((d) => (d.disponible === false ? `<span class="indispo">${esc(d.titre)} (non disponible)</span>`
          : `<a href="${esc(d.fichier)}" target="_blank" rel="noopener">${esc(d.titre)}</a>`)).join('<br>') : `<span class="note">Aucun document propre à la variante ${V} dans documents.json pour l'instant.</span>`;
      })}</tr>
    </tbody></table></div>

  <article class="carte-info choix-motive">
    <h2>Choix motivé conditionnel</h2>
    <ol>
      <li><b>Étape 1 (commune, à faire d'abord)</b> : mesures de surface — reprofilage du terrain en pente ≥ 3 % vers l'extérieur sur 2 m
        (≈ ${nf(m.zone_reprofilage_m2, 0)} m²) et reprise des gouttières vers un exutoire EP distinct. Observer l'effet avant de drainer.</li>
      <li><b>Étape 2 — investigations</b> (si un drain reste nécessaire) : faire relever le <b>fil d'eau du pluvial de l'impasse du Haumont</b>
        au droit du branchement envisagé, réaliser un <b>essai de perméabilité</b> (Porchet / Matsuo) au niveau du fond du puisard et un <b>sondage de nappe</b>,
        et vérifier le <b>statut public d'AC0131</b>. Ensuite :
        <ul>
          <li>fil d'eau mesuré <b>≤ ${nf(coteB, 2)} m NGF − marge</b> (incertitude ±${nf(P.incertitude_mnt?.valeur, 2)} m) → <b>variante B</b> (gravitaire, branchement neuf par le SAGe), après accord écrit du SAGe ;</li>
          <li><b>variante A</b> seulement si l'essai donne <b>k ≥ ${esc(fmtK(kMin))} m/s</b> et que la nappe est basse (la simulation à k = ${esc(fmtK(P.permeabilite_sol_scenario?.valeur))} m/s est ${badgeFaisabilite(m.variantes.A?.faisabilite?.simulation?.statut)}) ;</li>
          <li><b>variante C</b> seulement si la partie privée ne peut pas être gravitaire (elle n'apporte aucun gain altimétrique au raccordement par rapport à B).</li>
        </ul></li>
      <li>Dans tous les cas : accord écrit du SAGe (admission des eaux de drainage), étude G12/G5 pour les tranchées proches des fondations
        (argiles B2, sous-sol de profondeur inconnue), DT-DICT.</li>
    </ol>
    <p class="note">Aucune variante n'est retenue ni autorisée à ce stade (${esc(m.revision)}).</p>
  </article>`;
  el.querySelectorAll('[data-choisir]').forEach((b) => b.addEventListener('click', () => choisirVariante(b.dataset.choisir)));
}

export { LIB_TYPE };

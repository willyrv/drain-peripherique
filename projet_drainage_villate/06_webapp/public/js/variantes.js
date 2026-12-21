// variantes.js — comparateur A/B/C calculé depuis modele_donnees.json, nomenclature.json et documents.json.
import { etat, on, esc, nf, badgeFaisabilite, badgeStatut, choisirVariante, codeStatut, PRINCIPES, LIB_TYPE } from './etat.js';
import { longueursParType } from './calc.js';

export function init() {
  rendre();
  on('variante', rendre);
}
export function afficher() { rendre(); }

const TEXTES = {
  entretien: {
    A: 'Curage annuel des regards (RC1, RC2, R1 décantation) ; contrôle du clapet R2 ; état du branchement existant inconnu.',
    B: 'Curage annuel des regards (RC1, RC2, R1 décantation) ; contrôle du clapet R2 ; boîte de branchement SAGe.',
    C: 'Curage des regards ; entretien de la pompe (flotteur, clapet, alarme), nettoyage du puisard ; contrôle du clapet R2.',
  },
  avantages: {
    A: 'Pas de création de branchement si un branchement existant compatible est trouvé ; travaux publics réduits.',
    B: 'Gravitaire, sans énergie ; ouvrage public neuf, conforme aux prescriptions du SAGe une fois autorisé.',
    C: 'Tranchées peu profondes (pas de blindage) ; indépendant de la cote du collecteur public tant que la boîte EP est accessible.',
  },
  risques: {
    A: 'Existence, position, état et cotes du branchement NON démontrés ; peut être incompatible (trop haut, unitaire, dégradé).',
    B: 'Gravitaire impossible si le fil d\'eau du collecteur est plus haut que la cote d\'arrivée requise ; tranchée profonde près de la limite.',
    C: 'Dépend d\'une pompe (panne, coupure électrique) ; acceptation du relevage par le SAGe à obtenir.',
  },
  autorisations: {
    A: ['Admission des eaux de drainage au réseau EP (SAGe, art. 31)', 'Constat / validation du branchement existant par le SAGe', 'DT-DICT'],
    B: ['Admission des eaux de drainage au réseau EP (SAGe, art. 31)', 'Création du branchement par le SAGe (devis, délais)', 'Permission de voirie RD56 (Département, ≥ 75 jours)', 'DT-DICT'],
    C: ['Admission des eaux de drainage au réseau EP (SAGe, art. 31)', 'Acceptation d\'un relevage par le SAGe', 'Création du branchement / boîte EP par le SAGe', 'Permission de voirie RD56 (Département, ≥ 75 jours)', 'DT-DICT'],
  },
};

function plansVariante(V) {
  const d = etat.donnees.documents;
  if (!d) return null;
  const tous = ['plans', 'etudes', 'sources', 'sig', 'maquette'].flatMap((k) => d[k] || []);
  return tous.filter((x) => `${x.titre} ${x.fichier}`.includes(`P03_${V}`));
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
  return { v, L, ouvrages, profMax, ctl, nom, refoul, aVerif,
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

  el.innerHTML = `
  <div class="alerte">Aucune variante n'est <b>autorisée</b> ni « conforme » : comparaison d'avant-projet sous hypothèses. Cote du collecteur public <b>inconnue</b>.</div>
  <div class="tableau-defilant"><table class="tableau comparateur">
    <thead><tr><th>Critère</th>${Vs.map((V) => `<th class="${V === etat.variante ? 'courante' : ''}">Variante ${V}
      <button class="btn btn-mini" data-choisir="${V}" ${V === etat.variante ? 'disabled' : ''}>${V === etat.variante ? 'courante' : 'choisir'}</button></th>`).join('')}</tr></thead>
    <tbody>
      <tr><th>Principe</th>${col((V) => esc(PRINCIPES[V]))}</tr>
      <tr><th>Drain perforé</th>${col((V, c) => `${nf(c.L.drain_perfore, 1)} m`)}</tr>
      <tr><th>Collecteur privé</th>${col((V, c) => `${nf(c.L.collecteur_prive, 1)} m`)}</tr>
      <tr><th>Refoulement</th>${col((V, c) => `${nf(c.L.refoulement, 1)} m`)}</tr>
      <tr><th>Branchement public</th>${col((V, c) => `${nf(c.L.branchement_public, 1)} m ${badgeStatut(c.v.troncons.find((t) => t.type === 'branchement_public')?.statut)}`)}</tr>
      <tr><th>Ouvrages</th>${col((V, c) => `<b>${c.ouvrages.length}</b><br><span class="note">${c.ouvrages.map((n) => esc(n.cle)).join(', ')}</span>`)}</tr>
      <tr><th>Profondeur max de tranchée</th>${col((V, c) => `${nf(c.profMax, 2)} m au fil d'eau (+${nf(lit, 2)} m lit de pose)${c.profMax + lit > 1.3 ? '<br><span class="ko">&gt; 1,30 m : blindage</span>' : ''}`)}</tr>
      <tr><th>Fil d'eau d'arrivée requis</th>${col((V, c) => `<b>${nf(c.v.faisabilite.cote_arrivee_branchement, 2)} m NGF</b><br><span class="note">${esc(c.v.faisabilite.niveau_raccordement_minimal_requis)}</span>`)}</tr>
      <tr><th>Faisabilité réelle</th>${col((V, c) => badgeFaisabilite(c.v.faisabilite.reelle.statut))}</tr>
      <tr><th>Faisabilité simulée</th>${col((V, c) => `${badgeFaisabilite(c.v.faisabilite.simulation.statut)} marge ${nf(c.v.faisabilite.simulation.marge, 3)} m<br><span class="note">${esc(c.v.faisabilite.simulation.avertissement)}</span>`)}</tr>
      <tr><th>Énergie / pompe</th>${col((V, c) => (c.refoul
        ? `Pompe de relevage, HMT ≈ ${nf(P.hauteur_manometrique_relevage?.valeur, 1)} m (${esc(P.hauteur_manometrique_relevage?.statut)}), puisard ${nf(P.volume_puisard_relevage?.valeur, 1)} m³ ; alimentation électrique + alarme`
        : 'Aucune — écoulement gravitaire'))}</tr>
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
          : `<a href="${esc(d.fichier)}" target="_blank" rel="noopener">${esc(d.titre)}</a>`)).join('<br>') : `<span class="note">Aucun plan « P03_${V} » dans documents.json pour l'instant.</span>`;
      })}</tr>
    </tbody></table></div>

  <article class="carte-info choix-motive">
    <h2>Choix motivé conditionnel</h2>
    <ol>
      <li><b>Étape 1 (commune, à faire d'abord)</b> : mesures de surface — reprofilage du terrain en pente ≥ 3 % vers l'extérieur sur 2 m
        (≈ ${nf(m.zone_reprofilage_m2, 0)} m²) et reprise des gouttières vers un exutoire EP distinct. Observer l'effet avant de drainer.</li>
      <li><b>Si un drain reste nécessaire</b>, faire relever le fil d'eau du collecteur EP de l'avenue au droit du n°91 :
        <ul>
          <li>fil d'eau public <b>mesuré ≤ ${nf(coteB, 2)} m NGF</b> (cote d'arrivée requise, avec marge ≥ ${nf(P.incertitude_mnt?.valeur, 2)} m) → <b>variante B</b> (gravitaire, branchement neuf par le SAGe) ;</li>
          <li>sinon (collecteur trop haut, ou marge insuffisante) → <b>variante C</b> (relevage) ;</li>
          <li><b>variante A</b> seulement si un branchement EP existant est <b>trouvé</b>, relevé et jugé compatible (cotes, état, séparatif) par le SAGe.</li>
        </ul></li>
      <li>Dans tous les cas : accord écrit du SAGe (admission des eaux de drainage), étude G12/G5 pour les tranchées proches des fondations
        (argiles B2, sous-sol de profondeur inconnue), DT-DICT.</li>
    </ol>
    <p class="note">Aucune variante n'est retenue ni autorisée à ce stade (${esc(m.revision)}).</p>
  </article>`;
  el.querySelectorAll('[data-choisir]').forEach((b) => b.addEventListener('click', () => choisirVariante(b.dataset.choisir)));
}

export { LIB_TYPE };

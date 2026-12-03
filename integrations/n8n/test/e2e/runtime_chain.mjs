/**
 * La chaîne `runtime=True`, de bout en bout, par une VRAIE socket.
 *
 * 🔴 CE QUE LES ÉPREUVES UNITAIRES N'ÉTABLISSENT PAS
 *
 * `test/runtime.test.ts` éprouve le CORPS assemblé. Les 11 épreuves backend
 * passent par `httpx.ASGITransport` : la route est appelée **en processus**.
 * Entre les deux il reste un segment que personne n'avait éprouvé :
 *
 *   le corps sérialisé par `undici` -> l'entête `Accept: text/event-stream`
 *   -> le découpage des trames SSE **par le réseau** -> `splitFrames`
 *   -> `parseFrame` -> `normaliseRuntimeSignal` -> `StreamResult`
 *
 * Un `runtime` qui ne traverserait pas ce segment serait invisible aux deux
 * suites, et la fonctionnalité serait annoncée sans fonctionner.
 *
 * 🟢 CE QUI EST RÉEL ICI, ET CE QUI EST UN DOUBLE
 *
 * Réels : la route, la résolution du tri-état, l'assemblage du `done`, le
 * cadrage SSE, la socket TCP, et `consumeStream` tel qu'il est PUBLIÉ (importé
 * depuis `dist/`, pas depuis les sources).
 *
 * Doubles, aux bords réseau uniquement : le fournisseur de génération et les
 * trois évaluateurs — sinon l'épreuve serait **payante**.
 *
 * ⚠ CE QUE CETTE ÉPREUVE NE REVENDIQUE PAS : aucune capacité prédictive,
 * aucune efficacité d'intervention, aucune qualification d'endurance. Elle
 * établit une PROPAGATION, c'est-à-dire un contrat de transport.
 *
 * PRÉREQUIS, dans le dépôt `govern-v3` :
 *
 *   python scripts/l10_serveur_de_chaine_reelle.py --port 8099 --plafond ouvert
 *   python scripts/l10_serveur_de_chaine_reelle.py --port 8100 --plafond ferme
 *
 * Deux ports, parce que le plafond de plateforme est une configuration et non
 * un champ de requête : le REFUS ne s'éprouve que contre un plafond réellement
 * fermé.
 *
 * Puis, ici :  npm run build  &&  node test/e2e/runtime_chain.mjs
 */
import assert from 'node:assert/strict';

import { consumeStream, SIGNAL_EVENT, splitFrames, parseFrame } from '../../dist/core/stream.js';
import { recordAction } from '../../dist/core/action.js';

const OUVERT = 'http://127.0.0.1:8099';
const FERME = 'http://127.0.0.1:8100';
const CLE = 'sk-l10-chaine-reelle-fixture';
const PROMPT = 'Explain why the sky appears blue.';

const CONTRAT_ATTENDU = 'neomundi.govern.signal/1.0';

let echecs = 0;
const dit = (s) => process.stdout.write(s + '\n');

async function vivant(base) {
  try {
    const r = await fetch(base + '/docs', { signal: AbortSignal.timeout(4000) });
    return r.ok;
  } catch {
    return false;
  }
}

async function lire(base, runtime, stopWhen = 'never') {
  const request = { prompt: PROMPT, providerApiKey: CLE, model: 'gpt-4o-mini', provider: 'openai' };
  if (runtime !== undefined) request.runtime = runtime;
  return consumeStream({ baseUrl: base, apiKey: CLE, request, stopWhen, timeoutMs: 120_000 });
}

async function cas(nom, fn) {
  try {
    await fn();
    dit(`  OK    ${nom}`);
  } catch (e) {
    echecs++;
    dit(`  ECHEC ${nom}`);
    dit(`        ${e.message.split('\n').join('\n        ')}`);
  }
}

// ---------------------------------------------------------------- préalable
for (const [nom, base] of [['plafond ouvert', OUVERT], ['plafond ferme', FERME]]) {
  if (!(await vivant(base))) {
    dit(`[!] ${base} (${nom}) ne repond pas -- lancer l10_serveur_de_chaine_reelle.py`);
    process.exit(2);
  }
}
dit('=== les deux serveurs repondent ===\n');

// ------------------------------------------------- 1. runtime=true, actif
dit('--- plafond OUVERT ---');
await cas('runtime=true : un signal arrive AVANT la fin, et le done le declare', async () => {
  const r = await lire(OUVERT, true);
  assert.equal(r.ending, 'stream_completed', `fin inattendue : ${r.ending}`);
  assert.ok(r.done, 'aucun `done` recu');
  assert.ok(r.signals.length > 0,
    'AUCUN signal recu alors que le canal est actif : la propagation est rompue');

  // 🔴 « avant la fin » se MESURE : l instant de reception du signal, compare a
  // la duree totale de la lecture. Une affirmation d anteriorite sans mesure
  // n est pas une preuve.
  const premier = r.signals[0];
  assert.ok(premier.receivedAfterMs < r.totalMs,
    `le signal a ete vu a ${premier.receivedAfterMs} ms et la lecture a dure ` +
    `${r.totalMs} ms -- il n est donc pas arrive avant la fin`);
  assert.ok(r.chunksSeen > 0, 'aucun fragment vu : la generation n a pas coule');

  const rt = r.done.runtime;
  assert.ok(rt, '`done.runtime` absent : l etat resolu n est pas publie');
  assert.equal(rt.enabled, true);
  assert.equal(rt.resolved_from, 'requete_active',
    `origine inattendue : ${rt.resolved_from}`);
  assert.equal(rt.requested, true);
  assert.equal(rt.platform_and_account_allow, true);
  assert.ok(rt.signals_emitted >= 1, `signals_emitted = ${rt.signals_emitted}`);
  dit(`        ${r.signals.length} signal(aux), 1er a ${premier.receivedAfterMs} ms ` +
      `sur ${r.totalMs} ms, ${r.chunksSeen} fragments`);
});

await cas('le signal porte le contrat VERSIONNE, un sequence monotone, et joint le done', async () => {
  const r = await lire(OUVERT, true);
  assert.ok(r.signals.length > 0, 'aucun signal');
  // 🔴 LE CONSOMMATEUR NORMALISE EN camelCase, le `done` reste BRUT.
  //
  // `normaliseRuntimeSignal` rend `signalContract`, `requestId`, `emittedAt` ;
  // `done` est passe tel quel et garde `request_id`, `signal_contract`. Les
  // deux conventions coexistent dans le MEME element de workflow, et une
  // premiere version de cette epreuve affirmait les noms du FIL sur l objet
  // normalise : elle lisait `undefined` et l aurait pris pour une perte.
  let attendu = 1;
  for (const s of r.signals) {
    const p = s.signal;
    assert.equal(p.signalContract, CONTRAT_ATTENDU,
      `contrat inattendu : ${p.signalContract}`);
    assert.equal(p.sequence, attendu,
      `sequence ${p.sequence} alors que ${attendu} etait attendu -- une perte ` +
      `d evenement serait indetectable`);
    attendu++;
    assert.equal(p.requestId, r.done.request_id,
      'le signal ne joint pas l observation persistee');
    assert.ok(typeof p.emittedAt === 'string' && p.emittedAt.length > 0,
      'le signal n est pas horodate');
    assert.ok(p.measurement, '`measurement` absent du signal');
    assert.ok(typeof s.receivedAfterMs === 'number',
      '`receivedAfterMs` absent : on ne pourrait pas dater la reception');
  }
  dit(`        ${r.signals.length} signal(aux), sequence 1..${attendu - 1}, contrat ${CONTRAT_ATTENDU}`);
});

// ------------------------------------------------ 2. runtime=false, inerte
await cas('runtime=false : canal INERTE, et le plafond n est PAS masque', async () => {
  const r = await lire(OUVERT, false);
  assert.equal(r.ending, 'stream_completed');
  assert.equal(r.signals.length, 0,
    `${r.signals.length} signal(aux) recu(s) alors que l auteur a coupe le canal`);
  const rt = r.done.runtime;
  assert.equal(rt.enabled, false);
  assert.equal(rt.resolved_from, 'requete_desactive');
  assert.equal(rt.requested, false);
  // 🔴 Le plafond reste TRUE dans le releve : couper le canal ne doit pas
  // reecrire l etat de la plateforme, sinon on ne sait plus OU chercher.
  assert.equal(rt.platform_and_account_allow, true,
    'le plafond a ete masque par la desactivation de la requete');
  assert.equal(rt.signals_emitted, 0);
  assert.ok(String(rt.silence_means).includes('INERTE'),
    `silence_means ne dit pas l inertie : ${rt.silence_means}`);
  dit(`        silence_means = ${rt.silence_means}`);
});

// --------------------------------------- 3. omis : le plafond decide seul
await cas('omis : le plafond decide (ouvert -> actif)', async () => {
  const r = await lire(OUVERT, undefined);
  const rt = r.done.runtime;
  assert.equal(rt.resolved_from, 'plafond',
    `un appelant qui n envoie RIEN a vu son etat resolu par ${rt.resolved_from}`);
  assert.equal(rt.enabled, true);
  assert.equal(rt.requested, null, `requested = ${JSON.stringify(rt.requested)}`);
});

// ------------------------------------------- 4. rétrocompatibilité réelle
dit('\n--- plafond FERME ---');
await cas('RETROCOMPATIBILITE : omis + plafond ferme = comportement d avant, a l identique', async () => {
  const r = await lire(FERME, undefined);
  assert.equal(r.ending, 'stream_completed');
  assert.equal(r.signals.length, 0, 'un signal est apparu sur un plafond ferme');
  const rt = r.done.runtime;
  assert.equal(rt.enabled, false);
  assert.equal(rt.resolved_from, 'plafond');
  assert.equal(rt.requested, null);
  assert.equal(rt.platform_and_account_allow, false);
  dit(`        silence_means = ${rt.silence_means}`);
});

await cas('runtime=true REFUSE par le plafond : refuse ET declare, jamais silencieux', async () => {
  const r = await lire(FERME, true);
  assert.equal(r.signals.length, 0);
  const rt = r.done.runtime;
  assert.equal(rt.enabled, false);
  assert.equal(rt.resolved_from, 'requete_refusee_par_plafond',
    `un refus non declare : ${rt.resolved_from}`);
  assert.equal(rt.requested, true);
  assert.equal(rt.platform_and_account_allow, false);
  dit(`        refus declare : requested=true, enabled=false, origine=${rt.resolved_from}`);
});

// --------------------------- 5. le vocabulaire du flux est-il inchange ?
await cas('le VOCABULAIRE du flux ne gagne rien quand le canal est eteint', async () => {
  // 🔴 On compare deux lectures reelles : canal eteint par la requete, et
  // canal eteint par le plafond. Si l une porte un evenement que l autre n a
  // pas, un champ de requete a change la FORME du flux -- ce qui casserait un
  // consommateur existant.
  const vus = async (base, runtime) => {
    const noms = new Set();
    const r = await consumeStream({
      baseUrl: base, apiKey: CLE, stopWhen: 'never', timeoutMs: 120_000,
      request: {
        prompt: PROMPT, providerApiKey: CLE, model: 'gpt-4o-mini',
        provider: 'openai', ...(runtime === undefined ? {} : { runtime }),
      },
      fetchImpl: async (url, init) => {
        const rep = await fetch(url, init);
        const brut = await rep.text();
        // 🔴 On decoupe avec `splitFrames`/`parseFrame`, LES FONCTIONS DU
        // PRODUIT, et non avec une expression maison. Une premiere version
        // coupait sur `\n\n` : le serveur cadre en `\r\n\r\n`, un seul
        // evenement etait vu, et la comparaison passait TRIVIALEMENT -- un
        // controle qui ne voit rien est pire que pas de controle.
        const { frames } = splitFrames(brut);
        for (const trame of frames) {
          const t = parseFrame(trame);
          if (t) noms.add(t.event);
        }
        assert.ok(noms.size >= 2,
          `seulement ${noms.size} evenement(s) reconnu(s) sur ${frames.length} ` +
          `trame(s) : le decoupage est casse, la comparaison ne prouverait rien`);
        return new Response(brut, { status: rep.status, headers: rep.headers });
      },
    });
    assert.ok(r.done !== undefined);
    return noms;
  };
  const parRequete = await vus(OUVERT, false);
  const parPlafond = await vus(FERME, undefined);
  assert.ok(!parRequete.has(SIGNAL_EVENT),
    `le flux porte « ${SIGNAL_EVENT} » alors que la requete a coupe le canal`);
  const surplus = [...parRequete].filter((n) => !parPlafond.has(n));
  const manque = [...parPlafond].filter((n) => !parRequete.has(n));
  assert.deepEqual(surplus, [], `evenements en trop : ${surplus.join(', ')}`);
  assert.deepEqual(manque, [], `evenements manquants : ${manque.join(', ')}`);
  dit(`        vocabulaire identique : ${[...parPlafond].sort().join(', ')}`);
});

// ------------------- 6. DECIDER avant la fin : le consommateur s arrete
dit('\n--- gouvernance en execution ---');
await cas('un consommateur externe DECIDE avant la fin et cesse de lire', async () => {
  const r = await lire(OUVERT, true, 'any_signal');
  assert.equal(r.stoppedEarly, true,
    'le consommateur n a pas pu interrompre sa lecture sur un signal');
  assert.ok(r.stoppedOn, '`stoppedOn` absent alors que l arret a eu lieu');
  assert.equal(r.ending, 'stream_stopped_by_workflow');
  // 🔴 Et le fait a porter : un arret precoce signifie qu AUCUNE observation
  // n a ete persistee pour ce tour. Ne pas comparer ses moyennes a un bras
  // complet.
  assert.equal(r.done, null,
    '`done` non nul apres un arret precoce -- la semantique a change');
  const enf = r.stoppedOn.signal.enforcement;
  if (enf !== undefined && enf !== null) {
    assert.notEqual(enf.applied, true,
      'NeoMundi declare avoir APPLIQUE quelque chose : il ne doit rien appliquer');
  }
  dit(`        arret a ${r.stoppedOn.receivedAfterMs} ms, ` +
      `${r.chunksSeen} fragments vus, done=null, ending=${r.ending}`);
});

// ------------- 7. RUNTIME-EXT-41 : la trace de la decision, sur un vrai flux
dit('\n--- la trace de la decision (RUNTIME-EXT-41) ---');

// 🔴 On DECOUVRE ce que les vrais signaux portent dans `changed` avant de
// choisir une politique « jamais satisfaite ». Choisir au hasard aurait pu
// tomber sur une cause reellement emise, et le cas n aurait rien eprouve.
const vues = new Set();
{
  const r = await lire(OUVERT, true);
  for (const s of r.signals) for (const c of s.signal.changed) vues.add(c);
  dit(`        causes reellement emises : ${[...vues].sort().join(', ') || '(aucune)'}`);
}
const DOMAINE = ['coverage', 'freshness', 'stability', 'decision'];
const jamaisEmise = DOMAINE.find((c) => !vues.has(c));

await cas('aucune politique : outcome = no_policy, distinct d un echec', async () => {
  const r = await lire(OUVERT, true, 'never');
  const d = r.decision;
  assert.ok(d, '`decision` absent du resultat : la trace n est pas produite');
  assert.equal(d.decisionContract, 'neomundi.consumer.decision/1.0');
  assert.equal(d.outcome, 'no_policy');
  assert.equal(d.action, 'kept_reading');
  assert.equal(d.satisfiedBy, null);
  assert.equal(d.signalsConsidered, r.signals.length);
  assert.equal(r.stoppedEarly, false);
  dit(`        outcome=${d.outcome}  signalsConsidered=${d.signalsConsidered}`);
});

await cas('politique satisfaite : outcome = satisfied, et la JOINTURE tient', async () => {
  const r = await lire(OUVERT, true, 'any_signal');
  const d = r.decision;
  assert.equal(d.outcome, 'satisfied');
  assert.equal(d.action, 'stopped_reading');
  assert.ok(d.satisfiedBy, '`satisfiedBy` absent alors que la politique a ete satisfaite');
  // 🔴 La jointure se VERIFIE contre le signal reellement recu, pas contre
  // elle-meme : c est elle qui rendra une qualification d efficacite possible.
  assert.equal(d.satisfiedBy.sequence, r.stoppedOn.signal.sequence);
  assert.equal(d.satisfiedBy.requestId, r.stoppedOn.signal.requestId);
  assert.equal(d.satisfiedBy.receivedAfterMs, r.stoppedOn.receivedAfterMs);
  assert.ok(Array.isArray(d.satisfiedBy.changed) && d.satisfiedBy.changed.length > 0,
    'la trace ne dit pas CE QUI a change');
  dit(`        outcome=${d.outcome}  sequence=${d.satisfiedBy.sequence}  ` +
      `changed=[${d.satisfiedBy.changed.join(',')}]  a ${d.satisfiedBy.receivedAfterMs} ms`);
});

await cas('politique declaree JAMAIS satisfaite : un troisieme etat, pas un faux negatif', async () => {
  if (jamaisEmise === undefined) {
    throw new Error(
      'toutes les causes du domaine sont emises par ce flux : le cas ne peut ' +
      'pas etre eprouve honnetement ici',
    );
  }
  const r = await lire(OUVERT, true, jamaisEmise);
  const d = r.decision;
  assert.equal(r.ending, 'stream_completed', 'le flux aurait du aller au bout');
  assert.equal(r.stoppedEarly, false);
  assert.equal(d.outcome, 'declared_not_satisfied');
  assert.notEqual(d.outcome, 'no_policy',
    'une politique declaree et jamais satisfaite se lit comme « aucune politique »');
  assert.equal(d.policy, jamaisEmise, 'la politique n est pas relevee verbatim');
  assert.ok(d.signalsConsidered > 0,
    'aucun signal confronte : le cas ne distingue rien');
  dit(`        politique=${jamaisEmise}  outcome=${d.outcome}  ` +
      `${d.signalsConsidered} signal(aux) confronte(s), aucun satisfaisant`);
});

await cas('la separation des trois axes est portee par la CHARGE, sur un vrai flux', async () => {
  const r = await lire(OUVERT, true, 'any_signal');
  assert.equal(r.decision.neomundiApplied, false);
  assert.equal(r.decision.effectMeasured, null);
  assert.ok(String(r.decision.effectMeasuredMeans).length > 40,
    'la phrase qui refuse l efficacite est vide ou trop courte pour etre lue');
  // et le signal du serveur le dit aussi, de son cote
  const enf = r.stoppedOn.signal.enforcement;
  if (enf !== undefined && enf !== null) assert.notEqual(enf.applied, true);
  dit('        neomundiApplied=false  effectMeasured=null  — signal produit, ' +
      'consommateur decide, efficacite NON affirmee');
});

// ---------- 8. RUNTIME-EXT-51 : la REORIENTATION, sur un vrai flux
dit('\n--- la reorientation attestee (RUNTIME-EXT-51) ---');

await cas('un signal satisfait DECLENCHE une seconde generation, qui ATTESTE l action', async () => {
  // (1) un vrai flux, interrompu par la politique de l auteur
  const premier = await lire(OUVERT, true, 'any_signal');
  assert.equal(premier.decision.outcome, 'satisfied', 'la politique n a pas ete satisfaite');
  assert.equal(premier.ending, 'stream_stopped_by_workflow');
  assert.equal(premier.done, null, 'un arret precoce ne persiste aucune observation');

  // (2) LA REORIENTATION : une seconde generation, distincte, menee a son
  //     terme. C est ce qui la distingue d une simple interruption.
  const secours = await lire(OUVERT, true, 'never');
  assert.equal(secours.ending, 'stream_completed', 'le bras de secours n est pas alle au bout');
  const attestation = secours.done?.request_id;
  assert.ok(
    typeof attestation === 'string' && attestation.length > 0,
    'la seconde generation ne rend aucun `request_id` : rien ne pourrait attester',
  );

  // (3) la trace de l action, attestee par l identifiant que LE SERVEUR a emis
  const trace = recordAction(premier.decision, {
    kind: 'reorientation vers une seconde generation',
    status: 'executed',
    attestedByRequestId: attestation,
    executedAt: new Date(0).toISOString().replace('1970', '2026'),
  });
  assert.equal(trace.status, 'executed', 'une action attestee a ete degradee');
  assert.equal(trace.attested, true);
  assert.equal(trace.attestedByRequestId, attestation);
  assert.equal(trace.join.valid, true, 'la jointure a la decision est refusee');
  // 🔴 La jointure se verifie contre le signal REELLEMENT recu
  assert.equal(trace.join.signalSequence, premier.stoppedOn.signal.sequence);
  assert.equal(trace.join.signalRequestId, premier.stoppedOn.signal.requestId);
  assert.equal(trace.effectMeasured, null);
  dit(`        arret a ${premier.stoppedOn.receivedAfterMs} ms sur sequence ` +
      `${premier.stoppedOn.signal.sequence} -> seconde generation ` +
      `${secours.chunksSeen} fragments, attestation ${String(attestation).slice(0, 14)}…`);
  dit(`        statut retenu = ${trace.status}, effectMeasured = ${trace.effectMeasured}`);
});

await cas('CONTRE-EPREUVE — sans la seconde generation, l action est DEGRADEE', async () => {
  // 🔴 Meme chaine, meme decision reelle, mais aucune attestation. Si le
  // statut ne basculait pas, le garde serait decoratif sur le vrai chemin.
  const premier = await lire(OUVERT, true, 'any_signal');
  assert.equal(premier.decision.outcome, 'satisfied');
  const trace = recordAction(premier.decision, {
    kind: 'reorientation annoncee mais non menee',
    status: 'executed',
  });
  assert.equal(trace.status, 'attempted');
  assert.equal(trace.claimedStatus, 'executed');
  assert.ok(String(trace.downgradedBecause).length > 40);
  dit(`        pretendu=executed  retenu=${trace.status}  (sur une decision REELLE)`);
});

await cas('NEGATIF — une action rattachee a une politique NON satisfaite est refusee', async () => {
  // Une politique que ce flux n emet jamais : la decision est reelle et
  // `declared_not_satisfied`.
  if (jamaisEmise === undefined) throw new Error('aucune cause absente disponible');
  const r = await lire(OUVERT, true, jamaisEmise);
  assert.equal(r.decision.outcome, 'declared_not_satisfied');
  const trace = recordAction(r.decision, {
    kind: 'action sur une politique qui ne s est jamais produite',
    status: 'executed',
    attestedByRequestId: r.done?.request_id ?? 'req-quelconque',
  });
  assert.equal(trace.join.valid, false);
  assert.equal(trace.join.refusedBecause, 'decision_not_satisfied');
  assert.equal(trace.status, 'attempted', 'une action sans raison declaree a ete tenue pour executee');
  dit(`        politique=${jamaisEmise} -> jointure refusee (${trace.join.refusedBecause})`);
});

await cas('la preparation de la mesure des consequences est DECLAREE, jamais devinee', async () => {
  const premier = await lire(OUVERT, true, 'any_signal');
  const avant = await lire(OUVERT, false, 'never');
  const apres = await lire(OUVERT, false, 'never');
  const complet = recordAction(premier.decision, {
    kind: 'reorientation',
    status: 'executed',
    attestedByRequestId: apres.done.request_id,
    observedBeforeRequestId: avant.done.request_id,
    observedAfterRequestId: apres.done.request_id,
    observationWindowMs: 60_000,
    arm: 'experimental',
    comparability: ['meme hote', 'meme measurement_version', 'meme modele'],
  });
  assert.equal(complet.observation.sufficientForComparison, true);
  assert.deepEqual(complet.observation.whatIsMissing, []);
  assert.notEqual(complet.observation.beforeRequestId, complet.observation.afterRequestId,
    'avant et apres portent le MEME identifiant : il n y aurait rien a comparer');
  // 🔴 Et malgre tout cela : toujours aucun effet mesure.
  assert.equal(complet.effectMeasured, null);
  dit(`        avant=${String(complet.observation.beforeRequestId).slice(0, 12)}… ` +
      `apres=${String(complet.observation.afterRequestId).slice(0, 12)}… ` +
      `bras=${complet.observation.arm} fenetre=${complet.observation.windowMs} ms`);
  dit('        suffisant pour COMPARER plus tard, et toujours effectMeasured = null');
});

dit('');
if (echecs) {
  dit(`[!] ${echecs} cas en ECHEC`);
  process.exit(1);
}
dit('TOUS LES CAS PASSENT — la chaine propage `runtime` jusqu au consommateur.');

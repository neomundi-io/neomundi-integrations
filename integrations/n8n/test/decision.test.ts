/**
 * `RUNTIME-EXT-41` — la trace de la décision du consommateur.
 *
 * 🔴 L'AMBIGUÏTÉ QUE CE LOT FERME
 *
 * `stoppedEarly` est un booléen, et son `false` recouvrait **deux situations
 * opposées** :
 *
 *   - l'auteur n'a déclaré **aucune** politique — le `false` ne dit rien du flux ;
 *   - l'auteur a déclaré une politique et **rien** ne l'a satisfaite — le `false`
 *     dit alors quelque chose de fort sur le flux.
 *
 * C'est la même famille d'ambiguïté que « zéro signal » côté serveur, fermée
 * par `done.runtime.silence_means`. Côté consommateur elle restait ouverte, et
 * aucun `Switch` n8n ne pouvait router sur trois issues.
 *
 * 🟢 CE QUI N'EST PAS CONSTRUIT ICI
 *
 * Aucun moteur de décision. `satisfiesStop` décidait déjà et n'a pas bougé :
 * `recordDecision` **relève** ce qui a été décidé. Deux moteurs auraient créé
 * deux vérités sur le même fait.
 *
 * ⚠ Ces épreuves n'ouvrent aucune socket et ne facturent rien : elles éprouvent
 * l'enregistrement, qui est la seule chose que ce lot ajoute.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  DECIDED_NOT_SATISFIED,
  DECIDED_NO_POLICY,
  DECIDED_SATISFIED,
  DECISION_CONTRACT,
  DECISION_OUTCOMES,
  STOP_NEVER,
  STOP_ON_ANY_SIGNAL,
  STOP_ON_STABILITY,
  recordDecision,
  satisfiesStop,
} from '../src/core/stream';
import type { ReceivedSignal } from '../src/core/stream';
import type { RuntimeSignal } from '../src/core/outcome';

/** Un signal minimal, dont seuls les champs lus par la trace sont posés. */
function unSignal(opts: {
  changed?: string[];
  sequence?: number | null;
  requestId?: string | null;
  atToken?: number | null;
  recu?: number;
}): ReceivedSignal {
  const signal = {
    signalContract: 'neomundi.govern.signal/1.0',
    requestId: opts.requestId ?? 'req-41',
    sequence: opts.sequence ?? 1,
    emittedAt: '2026-12-03T20:00:00Z',
    atToken: opts.atToken ?? 120,
    atTokenUnit: 'fragments',
    measurementVersion: '3.5.0',
    measurement: {},
    governance: { decision: 'ALLOW', decisionIsProvisional: true },
    advisory: null,
    enforcement: { applied: false },
    changed: opts.changed ?? ['stability'],
  } as unknown as RuntimeSignal;
  return { signal, receivedAfterMs: opts.recu ?? 66 };
}

test('aucune politique declaree : outcome = no_policy, et ce n est PAS un echec', () => {
  const d = recordDecision(STOP_NEVER, [unSignal({}), unSignal({ sequence: 2 })], null);
  assert.equal(d.outcome, DECIDED_NO_POLICY);
  assert.equal(d.action, 'kept_reading');
  assert.equal(d.satisfiedBy, null);
  assert.equal(d.signalsConsidered, 2);
  assert.equal(
    d.policy,
    STOP_NEVER,
    'la politique declaree doit etre relevee verbatim, meme quand c est `never`',
  );
});

test('politique declaree jamais satisfaite : outcome DISTINCT de no_policy', () => {
  const d = recordDecision(STOP_ON_STABILITY, [unSignal({ changed: ['coverage'] })], null);
  assert.equal(d.outcome, DECIDED_NOT_SATISFIED);
  assert.notEqual(
    d.outcome,
    DECIDED_NO_POLICY,
    'une politique declaree et jamais satisfaite se lirait comme « aucune ' +
      'politique » : c est exactement l ambiguite que ce lot ferme',
  );
  assert.equal(d.action, 'kept_reading');
  assert.equal(d.satisfiedBy, null);
});

test('politique satisfaite : outcome = satisfied, et les clefs de JOINTURE sont la', () => {
  const sig = unSignal({ changed: ['stability', 'coverage'], sequence: 3, requestId: 'req-xyz', atToken: 240, recu: 15 });
  const d = recordDecision(STOP_ON_STABILITY, [unSignal({}), unSignal({ sequence: 2 }), sig], sig);
  assert.equal(d.outcome, DECIDED_SATISFIED);
  assert.equal(d.action, 'stopped_reading');
  assert.ok(d.satisfiedBy, '`satisfiedBy` absent alors que la politique a ete satisfaite');
  // 🟢 Ces deux clefs sont ce qui rendra une qualification d efficacite
  // possible plus tard : sans elles, une decision ne se rejoint a aucune
  // observation persistee.
  assert.equal(d.satisfiedBy.sequence, 3);
  assert.equal(d.satisfiedBy.requestId, 'req-xyz');
  assert.equal(d.satisfiedBy.atToken, 240);
  assert.equal(d.satisfiedBy.receivedAfterMs, 15);
  assert.deepEqual(d.satisfiedBy.changed, ['stability', 'coverage']);
  assert.equal(d.signalsConsidered, 3);
});

test('la separation est STRUCTURELLE, pas seulement documentee', () => {
  for (const d of [
    recordDecision(STOP_NEVER, [], null),
    recordDecision(STOP_ON_ANY_SIGNAL, [unSignal({})], unSignal({})),
  ]) {
    assert.equal(
      d.neomundiApplied,
      false,
      'NeoMundi declarerait avoir APPLIQUE quelque chose : il ne doit rien appliquer',
    );
    assert.equal(
      d.effectMeasured,
      null,
      'un effet non nul serait une efficacite affirmee sans mesure',
    );
    assert.match(d.neomundiAppliedMeans, /measures and emits/i);
    assert.match(d.effectMeasuredMeans, /Measuring its effect/);
  }
});

test('le contrat de la trace est VERSIONNE et distinct de celui du signal', () => {
  const d = recordDecision(STOP_NEVER, [], null);
  assert.equal(d.decisionContract, 'neomundi.consumer.decision/1.0');
  assert.notEqual(
    d.decisionContract,
    'neomundi.govern.signal/1.0',
    'les deux axes partagent une version : l un ne pourrait plus evoluer sans ' +
      'casser les lecteurs de l autre',
  );
});

test('les trois issues sont un domaine FERME, et chacune est atteignable', () => {
  assert.equal(DECISION_OUTCOMES.length, 3);
  const atteintes = new Set([
    recordDecision(STOP_NEVER, [], null).outcome,
    recordDecision(STOP_ON_STABILITY, [unSignal({ changed: ['coverage'] })], null).outcome,
    recordDecision(STOP_ON_ANY_SIGNAL, [unSignal({})], unSignal({})).outcome,
  ]);
  assert.equal(atteintes.size, 3, `seulement ${atteintes.size} issue(s) atteinte(s)`);
  for (const o of DECISION_OUTCOMES) {
    assert.ok(atteintes.has(o), `l issue « ${o} » n est atteignable par aucun cas`);
  }
});

test('la trace ne CONTREDIT jamais le moteur qui a decide', () => {
  // 🔴 Le garde qui compte : `recordDecision` releve, il ne re-decide pas. Si
  // un jour il re-implementait la regle, les deux pourraient diverger entre
  // elles sans que rien ne le signale.
  const cas: Array<[string, string[]]> = [
    [STOP_ON_STABILITY, ['stability']],
    [STOP_ON_STABILITY, ['coverage']],
    [STOP_ON_ANY_SIGNAL, ['freshness']],
    [STOP_ON_ANY_SIGNAL, []],
    [STOP_NEVER, ['stability']],
  ];
  for (const [politique, changed] of cas) {
    const sig = unSignal({ changed });
    const moteur = satisfiesStop(sig.signal, politique as never);
    const trace = recordDecision(politique as never, [sig], moteur ? sig : null);
    assert.equal(
      trace.outcome === DECIDED_SATISFIED,
      moteur,
      `« ${politique} » sur changed=[${changed.join(',')}] : le moteur dit ` +
        `${moteur} et la trace dit ${trace.outcome}`,
    );
    assert.equal(trace.action === 'stopped_reading', moteur);
  }
});

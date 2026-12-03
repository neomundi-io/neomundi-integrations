/**
 * `RUNTIME-EXT-51` — l'action du consommateur, et ce qu'elle refuse de croire.
 *
 * 🔴 LES TROIS RÈGLES QUE CES ÉPREUVES TIENNENT
 *
 *   1. Une action **déclarée** n'est pas une action **exécutée**.
 *   2. Une action **exécutée** n'est pas une amélioration **démontrée**.
 *   3. Une variation **mesurée** n'est pas une relation **causale**.
 *
 * Les contrôles négatifs sont ici aussi nombreux que les positifs, et chacun
 * est doublé d'une **contre-épreuve** qui vérifie qu'il mord : on change le
 * seul élément censé le déclencher, et le verdict doit basculer. Un contrôle
 * négatif qui passerait quoi qu'il arrive ne contrôle rien.
 *
 * ⚠ Aucune socket, aucune facture : ce module éprouve l'enregistrement.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  ACTION_ATTEMPTED,
  ACTION_EXECUTED,
  ACTION_FAILED,
  ACTION_REFUSED,
  ACTION_REQUESTED,
  ACTION_STATUSES,
  ACTION_CONTRACT,
  recordAction,
  validateJoin,
} from '../src/core/action';
import {
  DECIDED_NOT_SATISFIED,
  DECIDED_NO_POLICY,
  DECIDED_SATISFIED,
  STOP_NEVER,
  STOP_ON_ANY_SIGNAL,
  STOP_ON_STABILITY,
  recordDecision,
} from '../src/core/stream';
import type { ReceivedSignal } from '../src/core/stream';
import type { RuntimeSignal } from '../src/core/outcome';

const ATTESTATION = 'req-observation-de-suite-7f3a';

function unSignal(changed: string[] = ['stability'], sequence = 1): ReceivedSignal {
  const signal = {
    signalContract: 'neomundi.govern.signal/1.0',
    requestId: 'req-origine-1a2b',
    sequence,
    emittedAt: '2026-12-03T21:30:00Z',
    atToken: 120,
    atTokenUnit: 'fragments',
    measurementVersion: '3.5.0',
    measurement: {},
    governance: { decision: 'ALLOW', decisionIsProvisional: true },
    advisory: null,
    enforcement: { applied: false },
    changed,
  } as unknown as RuntimeSignal;
  return { signal, receivedAfterMs: 8 };
}

/** Les trois décisions possibles, construites par le VRAI chemin. */
const SANS_POLITIQUE = recordDecision(STOP_NEVER, [unSignal()], null);
const NON_SATISFAITE = recordDecision(STOP_ON_STABILITY, [unSignal(['coverage'])], null);
const SATISFAITE = (() => {
  const s = unSignal(['stability'], 2);
  return recordDecision(STOP_ON_STABILITY, [unSignal(['coverage']), s], s);
})();

// =====================================================================
//  1-2. Les deux decisions sur lesquelles on NE PEUT PAS agir
// =====================================================================

test('NEGATIF — aucune politique declaree : la jointure est REFUSEE', () => {
  assert.equal(SANS_POLITIQUE.outcome, DECIDED_NO_POLICY);
  const j = validateJoin(SANS_POLITIQUE);
  assert.equal(j.valid, false);
  assert.equal(j.refusedBecause, 'decision_not_satisfied');
});

test('NEGATIF — politique declaree non satisfaite : la jointure est REFUSEE', () => {
  assert.equal(NON_SATISFAITE.outcome, DECIDED_NOT_SATISFIED);
  const j = validateJoin(NON_SATISFAITE);
  assert.equal(j.valid, false);
  assert.equal(j.refusedBecause, 'decision_not_satisfied');
});

test('CONTRE-EPREUVE — le controle de jointure MORD : seule une decision satisfaite passe', () => {
  // 🔴 Sans ce cas, les deux precedents passeraient meme si `validateJoin`
  // rendait toujours `false`.
  assert.equal(SATISFAITE.outcome, DECIDED_SATISFIED);
  const j = validateJoin(SATISFAITE);
  assert.equal(j.valid, true, 'une decision SATISFAITE est refusee : le garde est trop large');
  assert.equal(j.refusedBecause, null);
});

// =====================================================================
//  3. Le cas positif : satisfaite, executee, attestee
// =====================================================================

test('POSITIF — satisfaite + attestee : le statut `executed` est RETENU', () => {
  const a = recordAction(SATISFAITE, {
    kind: 'reorientation vers le modele de secours',
    status: ACTION_EXECUTED,
    attestedByRequestId: ATTESTATION,
    executedAt: '2026-12-03T21:30:02Z',
  });
  assert.equal(a.actionContract, ACTION_CONTRACT);
  assert.equal(a.status, ACTION_EXECUTED);
  assert.equal(a.claimedStatus, null, 'un statut retenu ne doit pas porter de degradation');
  assert.equal(a.downgradedBecause, null);
  assert.equal(a.attested, true);
  assert.equal(a.attestedByRequestId, ATTESTATION);
  // la jointure porte les clefs du signal d origine
  assert.equal(a.join.valid, true);
  assert.equal(a.join.signalSequence, 2);
  assert.equal(a.join.signalRequestId, 'req-origine-1a2b');
  assert.equal(a.join.decisionOutcome, 'satisfied');
});

// =====================================================================
//  4-5. Les echecs, et la DEGRADATION d un statut pretendu
// =====================================================================

test('NEGATIF — action echouee : `failed` est conserve, et rien ne le promeut', () => {
  const a = recordAction(SATISFAITE, {
    kind: 'appel du service de secours',
    status: ACTION_FAILED,
    detail: 'HTTP 503 depuis le service cible',
  });
  assert.equal(a.status, ACTION_FAILED);
  assert.equal(a.attested, false);
  assert.equal(a.detail, 'HTTP 503 depuis le service cible');
  assert.notEqual(a.status, ACTION_EXECUTED);
});

test('NEGATIF — `executed` SANS attestation est DEGRADE en `attempted`', () => {
  const a = recordAction(SATISFAITE, {
    kind: 'reorientation',
    status: ACTION_EXECUTED,
    // 🔴 pas d attestation : c est tout le sujet
  });
  assert.equal(a.status, ACTION_ATTEMPTED, 'une action non attestee a ete tenue pour executee');
  assert.equal(a.claimedStatus, ACTION_EXECUTED, 'le statut PRETENDU doit rester lisible');
  assert.match(String(a.downgradedBecause), /declaree n est pas une action executee/);
  assert.equal(a.attested, false);
  assert.equal(a.attestedByRequestId, null);
});

test('CONTRE-EPREUVE — la degradation MORD sur l attestation SEULE', () => {
  // 🔴 Le meme appel, au seul champ d attestation pres. Si le verdict ne
  // basculait pas, la degradation serait decorative.
  const base = { kind: 'reorientation', status: ACTION_EXECUTED } as const;
  const sans = recordAction(SATISFAITE, base);
  const avec = recordAction(SATISFAITE, { ...base, attestedByRequestId: ATTESTATION });
  assert.equal(sans.status, ACTION_ATTEMPTED);
  assert.equal(avec.status, ACTION_EXECUTED);
  assert.notEqual(sans.status, avec.status, 'l attestation ne change RIEN : le garde est inerte');
});

test('NEGATIF — une attestation VIDE ou blanche ne vaut pas attestation', () => {
  for (const vide of ['', '   ', null, undefined]) {
    const a = recordAction(SATISFAITE, {
      kind: 'reorientation',
      status: ACTION_EXECUTED,
      attestedByRequestId: vide as string | null | undefined,
    });
    assert.equal(a.attested, false, `« ${JSON.stringify(vide)} » a ete pris pour une attestation`);
    assert.equal(a.status, ACTION_ATTEMPTED);
  }
});

test('`requested` et `refused` ne sont jamais degrades : ils ne pretendent rien', () => {
  for (const s of [ACTION_REQUESTED, ACTION_REFUSED] as const) {
    const a = recordAction(SATISFAITE, { kind: 'validation humaine', status: s });
    assert.equal(a.status, s);
    assert.equal(a.claimedStatus, null);
    assert.equal(a.downgradedBecause, null);
  }
});

// =====================================================================
//  6. La trace ORPHELINE
// =====================================================================

test('NEGATIF — trace orpheline : aucune decision du tout', () => {
  const a = recordAction(null, {
    kind: 'reorientation',
    status: ACTION_EXECUTED,
    attestedByRequestId: ATTESTATION,
  });
  assert.equal(a.join.valid, false);
  assert.equal(a.join.refusedBecause, 'no_decision');
  // 🔴 Attestee MAIS orpheline : on ne saurait pas de quelle decision elle
  // decoule, donc elle n est pas tenue pour executee.
  assert.equal(a.status, ACTION_ATTEMPTED);
  assert.match(String(a.downgradedBecause), /jointure a la decision est refusee/);
});

test('NEGATIF — un contrat de decision INCONNU est refuse, pas devine', () => {
  const faux = { ...SATISFAITE, decisionContract: 'quelque.autre.contrat/9.9' } as never;
  const j = validateJoin(faux);
  assert.equal(j.valid, false);
  assert.equal(j.refusedBecause, 'decision_contract_unknown');
});

test('NEGATIF — une decision satisfaite SANS clef de jointure est orpheline', () => {
  const sansClef = { ...SATISFAITE, satisfiedBy: null } as never;
  const j = validateJoin(sansClef);
  assert.equal(j.valid, false);
  assert.equal(j.refusedBecause, 'decision_has_no_join_key');
});

// =====================================================================
//  7. Duplication et nouvelle tentative -- selon la garantie REELLE
// =====================================================================

test('duplication : l enregistrement est une FONCTION PURE, et ne pretend aucune deduplication', () => {
  // 🔴 LA GARANTIE REELLE, ET SEULEMENT ELLE.
  //
  // Le serveur insere avec `ON CONFLICT (request_id) DO NOTHING` : c est LUI
  // qui est idempotent sur l observation. Ce module, lui, ne deduplique RIEN
  // et ne doit pas faire croire le contraire. Deux enregistrements identiques
  // sont donc identiques -- et c est tout ce qui est promis.
  const appel = {
    kind: 'reorientation',
    status: ACTION_EXECUTED,
    attestedByRequestId: ATTESTATION,
    executedAt: '2026-12-03T21:30:02Z',
  } as const;
  const a = recordAction(SATISFAITE, appel);
  const b = recordAction(SATISFAITE, appel);
  assert.deepEqual(a, b, 'deux appels identiques rendent des enregistrements differents');
  // ⚠ Et une NOUVELLE TENTATIVE porte une autre attestation : les deux
  // enregistrements se distinguent par elle, jamais par un compteur interne.
  const retente = recordAction(SATISFAITE, { ...appel, attestedByRequestId: 'req-seconde-tentative' });
  assert.notEqual(retente.attestedByRequestId, a.attestedByRequestId);
  assert.equal(retente.status, ACTION_EXECUTED);
});

// =====================================================================
//  8. Affirmer une efficacite sans observation suffisante
// =====================================================================

test('NEGATIF — pretendre un effet sans observation : REFUSE, et ce qui manque est NOMME', () => {
  const a = recordAction(SATISFAITE, {
    kind: 'reorientation',
    status: ACTION_EXECUTED,
    attestedByRequestId: ATTESTATION,
  });
  assert.equal(a.effectMeasured, null, 'un effet non nul serait une efficacite affirmee');
  assert.equal(a.observation.sufficientForComparison, false);
  // 🔴 Et chaque manque est nomme : une insuffisance muette se lirait comme
  // une suffisance.
  for (const attendu of [
    'observedBeforeRequestId',
    'observedAfterRequestId',
    'observationWindowMs',
    'arm',
    'comparability',
  ]) {
    assert.ok(
      a.observation.whatIsMissing.includes(attendu),
      `« ${attendu} » manque mais n est pas nomme`,
    );
  }
});

test('POSITIF — tout declare : la comparaison devient POSSIBLE, et toujours pas mesuree', () => {
  const a = recordAction(SATISFAITE, {
    kind: 'reorientation vers le modele de secours',
    status: ACTION_EXECUTED,
    attestedByRequestId: ATTESTATION,
    executedAt: '2026-12-03T21:30:02Z',
    observedBeforeRequestId: 'req-avant-0001',
    observedAfterRequestId: 'req-apres-0002',
    observationWindowMs: 60_000,
    arm: 'experimental',
    comparability: ['meme panel gele', 'meme fournisseur', 'meme measurement_version'],
  });
  assert.equal(a.observation.sufficientForComparison, true);
  assert.deepEqual(a.observation.whatIsMissing, []);
  assert.equal(a.observation.arm, 'experimental');
  assert.equal(a.observation.windowMs, 60_000);
  // 🔴 ET POURTANT : toujours aucun effet mesure. Avoir de quoi comparer
  // n est pas avoir compare.
  assert.equal(a.effectMeasured, null);
  assert.match(a.effectMeasuredMeans, /FAIT.*PRODUIT|causale/s);
});

test('CONTRE-EPREUVE — la suffisance MORD sur chaque champ, un a la fois', () => {
  // 🔴 On retire UN seul champ a la fois depuis un appel complet. Chacun doit
  // suffire a rendre la comparaison insuffisante -- sinon le controle
  // laisserait passer une observation trouee.
  const complet = {
    kind: 'r',
    status: ACTION_EXECUTED,
    attestedByRequestId: ATTESTATION,
    observedBeforeRequestId: 'req-a',
    observedAfterRequestId: 'req-b',
    observationWindowMs: 1000,
    arm: 'control' as const,
    comparability: ['meme panel'],
  };
  assert.equal(recordAction(SATISFAITE, complet).observation.sufficientForComparison, true);
  const retraits: Array<[string, Record<string, unknown>]> = [
    ['observedBeforeRequestId', { observedBeforeRequestId: null }],
    ['observedAfterRequestId', { observedAfterRequestId: '  ' }],
    ['observationWindowMs', { observationWindowMs: 0 }],
    ['arm', { arm: 'unassigned' }],
    ['comparability', { comparability: [] }],
    ['status executed', { attestedByRequestId: null }],
  ];
  for (const [nom, retrait] of retraits) {
    const a = recordAction(SATISFAITE, { ...complet, ...retrait } as never);
    assert.equal(
      a.observation.sufficientForComparison,
      false,
      `retirer « ${nom} » laisse la comparaison declaree suffisante`,
    );
  }
});

// =====================================================================
//  Le domaine ferme
// =====================================================================

test('les cinq statuts sont un domaine FERME, et chacun est atteignable', () => {
  assert.equal(ACTION_STATUSES.length, 5);
  const atteints = new Set(
    ACTION_STATUSES.map(
      (s) =>
        recordAction(SATISFAITE, {
          kind: 'k',
          status: s,
          // attestation fournie pour que `executed` ne soit pas degrade
          attestedByRequestId: s === ACTION_EXECUTED ? ATTESTATION : null,
        }).status,
    ),
  );
  assert.equal(atteints.size, 5, `seulement ${atteints.size} statut(s) atteint(s)`);
  for (const s of ACTION_STATUSES) assert.ok(atteints.has(s), `« ${s} » inatteignable`);
});

test('le contrat d action est VERSIONNE et distinct des deux autres', () => {
  const a = recordAction(SATISFAITE, { kind: 'k', status: ACTION_REQUESTED });
  assert.equal(a.actionContract, 'neomundi.consumer.action/1.0');
  for (const autre of ['neomundi.govern.signal/1.0', 'neomundi.consumer.decision/1.0']) {
    assert.notEqual(a.actionContract, autre, `le contrat d action se confond avec ${autre}`);
  }
});

test('la decision construite par le VRAI chemin est celle qui est jointe', () => {
  // ⚠ Les trois decisions de ce module ne sont pas des litteraux : elles
  // sortent de `recordDecision`, donc du chemin que le produit emprunte.
  const s = unSignal(['stability'], 3);
  const d = recordDecision(STOP_ON_ANY_SIGNAL, [s], s);
  const a = recordAction(d, {
    kind: 'k',
    status: ACTION_EXECUTED,
    attestedByRequestId: ATTESTATION,
  });
  assert.equal(a.join.valid, true);
  assert.equal(a.join.signalSequence, 3);
  assert.equal(a.join.decisionContract, d.decisionContract);
});

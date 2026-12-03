/**
 * `RUNTIME-EXT-51` — l'opération « Record Consumer Action » du nœud.
 *
 * ⚠ **VÉRIFIÉE PAR LA CI, PAS SUR CE POSTE.** Le nœud importe
 * `NodeConnectionTypes` depuis `n8n-workflow` — un import de **valeur**, donc
 * présent à l'exécution — et l'installation locale de ce paquet pair est
 * incomplète (son `package.json` et son point d'entrée manquent). Forger un
 * `package.json` pour une dépendance mutilée aurait produit un vert contre une
 * dépendance infirme : un faux vert, pire que pas d'épreuve.
 *
 * La CI installe proprement (`npm install` puis `npm test`), et `n8n · Node 24`
 * passe sur ubuntu, macOS et Windows. C'est là que ce module est éprouvé.
 *
 * 🟢 La RÈGLE, elle, est éprouvée localement : elle vit dans
 * `src/core/action.ts` et `test/action.test.ts` la couvre par 19 cas. Ce module
 * n'éprouve que le CÂBLAGE du nœud — la lecture des paramètres, la décision
 * prise sur l'élément entrant, et la remontée au premier niveau.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';

import { NeoMundi } from '../src/nodes/NeoMundi/NeoMundi.node';
import { STOP_ON_STABILITY, recordDecision } from '../src/core/stream';
import type { ReceivedSignal } from '../src/core/stream';
import type { RuntimeSignal } from '../src/core/outcome';

const ATTESTATION = 'req-observation-de-suite-7f3a';

function unSignal(changed: string[], sequence: number): ReceivedSignal {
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

const SATISFAITE = (() => {
  const s = unSignal(['stability'], 2);
  return recordDecision(STOP_ON_STABILITY, [unSignal(['coverage'], 1), s], s);
})();

/**
 * Un `IExecuteFunctions` minimal.
 *
 * 🔴 Il ne porte AUCUN transport : si l'opération ouvrait une socket ou
 * demandait une credential, ce double le ferait échouer. C'est ainsi que
 * « aucune socket, aucune facture » est éprouvé plutôt qu'affirmé.
 */
function unContexte(params: Record<string, unknown>, entrant: Record<string, unknown>) {
  return {
    getInputData: () => [{ json: entrant }],
    getNodeParameter: (nom: string, _i: number, defaut?: unknown) =>
      nom in params ? params[nom] : defaut,
    continueOnFail: () => false,
    getCredentials: async () => {
      throw new Error('aucune credential ne doit etre demandee par cette operation');
    },
    helpers: {
      httpRequest: async () => {
        throw new Error('aucune requete HTTP ne doit partir de cette operation');
      },
    },
  } as never;
}

async function lancer(params: Record<string, unknown>, entrant: Record<string, unknown>) {
  const ctx = unContexte({ operation: 'recordAction', ...params }, entrant);
  const out = await (NeoMundi.prototype as unknown as {
    execute: (this: unknown) => Promise<Array<Array<{ json: Record<string, unknown> }>>>;
  }).execute.call(ctx);
  return out[0][0].json;
}

test('CABLAGE — satisfaite + attestee : `executed` retenu, et remonte au premier niveau', async () => {
  const j = await lancer(
    {
      actionKind: 'reorientation vers le modele de secours',
      actionStatus: 'executed',
      attestedByRequestId: ATTESTATION,
    },
    { decision: SATISFAITE },
  );
  assert.equal(j.status, 'recorded');
  assert.equal(j.actionStatus, 'executed');
  assert.equal(j.actionAttested, true);
  assert.equal(j.joinValid, true);
  const a = j.action as Record<string, unknown>;
  assert.equal(a.actionContract, 'neomundi.consumer.action/1.0');
  assert.equal(a.effectMeasured, null);
});

test('CABLAGE — `executed` sans attestation est degrade, et le nœud le remonte', async () => {
  const j = await lancer(
    { actionKind: 'reorientation', actionStatus: 'executed' },
    { decision: SATISFAITE },
  );
  assert.equal(j.actionStatus, 'attempted');
  assert.equal(j.actionAttested, false);
});

test('CABLAGE — aucune decision sur l element entrant : jointure REFUSEE, pas devinee', async () => {
  const j = await lancer(
    { actionKind: 'reorientation', actionStatus: 'executed', attestedByRequestId: ATTESTATION },
    {},
  );
  assert.equal(j.joinValid, false);
  const a = j.action as { join: { refusedBecause: string } };
  assert.equal(a.join.refusedBecause, 'no_decision');
  assert.equal(j.actionStatus, 'attempted');
});

test('CABLAGE — une action SANS NOM est refusee explicitement', async () => {
  const j = await lancer({ actionKind: '   ', actionStatus: 'executed' }, { decision: SATISFAITE });
  assert.equal(j.status, 'refused');
  assert.match(String(j.detail), /needs a name/);
  assert.equal(j.action, undefined, 'un refus ne doit pas porter de trace');
});

test('CABLAGE — la comparabilite est lue LIGNE PAR LIGNE, pas sur un separateur invente', async () => {
  const j = await lancer(
    {
      actionKind: 'r',
      actionStatus: 'executed',
      attestedByRequestId: ATTESTATION,
      actionObservation: {
        observedBeforeRequestId: 'req-a',
        observedAfterRequestId: 'req-b',
        observationWindowMs: 60000,
        arm: 'experimental',
        // ⚠ Une condition qui CONTIENT une virgule : un decoupage sur la
        // virgule la couperait en deux conditions fausses.
        comparability: 'meme panel gele, version 3.5.0\nmeme fournisseur',
      },
    },
    { decision: SATISFAITE },
  );
  const a = j.action as { observation: { comparability: string[]; sufficientForComparison: boolean } };
  assert.deepEqual(a.observation.comparability, ['meme panel gele, version 3.5.0', 'meme fournisseur']);
  assert.equal(a.observation.sufficientForComparison, true);
});

test('CABLAGE — une fenetre d observation nulle ou negative ne compte pas', async () => {
  for (const w of [0, -1, 'douze']) {
    const j = await lancer(
      {
        actionKind: 'r',
        actionStatus: 'executed',
        attestedByRequestId: ATTESTATION,
        actionObservation: { observationWindowMs: w },
      },
      { decision: SATISFAITE },
    );
    const a = j.action as { observation: { windowMs: number | null; whatIsMissing: string[] } };
    assert.equal(a.observation.windowMs, null, `« ${w} » a ete pris pour une fenetre`);
    assert.ok(a.observation.whatIsMissing.includes('observationWindowMs'));
  }
});

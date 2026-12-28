/**
 * Le nœud lit le flux — et ce que cela permet, et ce que cela ne permet pas.
 *
 * 🔴 CE QUE LA MESURE DU 2026-12-03 A ETABLI, ET QUI DICTE CES CAS
 *
 * Trois chemins natifs de n8n 3.4.1, lus sur la source livree, trois
 * bloqueurs independants : `SseTrigger` est un declencheur en GET sans corps
 * qui n ecoute que `onmessage` ; `HTTP Request` n offre aucun format de flux ;
 * et les globales du nœud `Code` ne contiennent ni `fetch`, ni `EventSource`,
 * ni `http`.
 *
 * D ou ce module : le nœud lit le flux lui-meme. Et d ou la limite que ces cas
 * epinglent aussi -- un nœud n8n rend ses elements A LA FIN, donc une
 * bifurcation DANS LE GRAPHE avant la fin de la generation reste impossible.
 * Ce qui est possible est une bifurcation dans le chemin d execution du
 * CONSOMMATEUR, et les deux ne se confondent pas.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  buildStreamBody,
  consumeStream,
  parseFrame,
  satisfiesStop,
  splitFrames,
  StreamError,
  STREAM_PATH,
  SIGNAL_EVENT,
  STOP_NEVER,
  STOP_ON_ANY_SIGNAL,
  STOP_ON_FRESHNESS,
  STOP_ON_STABILITY,
  ENDED_COMPLETED,
  ENDED_STOPPED_BY_WORKFLOW,
  ENDED_WITHOUT_DONE,
  type StreamFetchLike,
  normaliseRuntimeSignal,
} from '../src/core/stream';
import type { RuntimeSignal } from '../src/core/outcome';

const CLE = 'sk-fixture-provider-key';

function signal(sequence: number, changed: string[], extra: object = {}) {
  return {
    signal_contract: 'neomundi.govern.signal/1.0',
    request_id: 'req-stream-0001',
    sequence,
    emitted_at: `2026-12-03T00:00:0${sequence}+00:00`,
    at_token: sequence * 20,
    at_token_unit: 'fragments',
    measurement_version: '3.8.0',
    measurement: { status: 'partial', stability_score: 0.9387, signals_stale: [] },
    governance: { decision: 'ALLOW', decision_is_provisional: true },
    advisory: null,
    enforcement: { applied: false, by: null },
    changed,
    ...extra,
  };
}

/** Un flux SSE, decoupe en morceaux arbitraires pour eprouver le tampon. */
function fluxFactice(trames: string[], morceaux = 1): StreamFetchLike {
  const texte = trames.join('');
  const taille = Math.max(1, Math.ceil(texte.length / morceaux));
  const parts: Uint8Array[] = [];
  const enc = new TextEncoder();
  for (let i = 0; i < texte.length; i += taille) {
    parts.push(enc.encode(texte.slice(i, i + taille)));
  }
  let annule = false;
  return async () => ({
    ok: true,
    status: 200,
    text: async () => texte,
    body: {
      getReader() {
        let i = 0;
        return {
          async read() {
            if (annule || i >= parts.length) return { done: true };
            return { done: false, value: parts[i++] };
          },
          async cancel() {
            annule = true;
          },
        };
      },
    },
  });
}

function trame(nom: string, charge: unknown): string {
  return `event: ${nom}\ndata: ${JSON.stringify(charge)}\n\n`;
}

const DEMANDE = {
  baseUrl: 'https://api.invalid',
  apiKey: 'nm_fixture',
  request: { prompt: 'Pourquoi le ciel est bleu ?', providerApiKey: CLE },
};

// ======================================================================
// 1. LE CORPS
// ======================================================================

test('le corps omet ce qui est inconnu, et ne defaute rien', () => {
  const body = buildStreamBody({ prompt: 'q', providerApiKey: CLE });
  assert.deepEqual(body, { prompt: 'q', provider_api_key: CLE });
  for (const absent of ['model', 'provider', 'system_prompt', 'max_tokens',
                        'temperature', 'metadata']) {
    assert.ok(!(absent in body), `${absent} ne doit pas etre defaute ici`);
  }
});

test('le corps porte le contexte de mesure, donc le bras experimental', () => {
  const body = buildStreamBody({
    prompt: 'q', providerApiKey: CLE,
    metadata: { measurement_context_id: 'bras-b' },
  });
  assert.deepEqual(body.metadata, { measurement_context_id: 'bras-b' });
});

test('un prompt vide ou une cle trop courte sont refuses AVANT tout appel', () => {
  assert.throws(() => buildStreamBody({ prompt: '', providerApiKey: CLE }), /prompt/);
  assert.throws(() => buildStreamBody({ prompt: 'q', providerApiKey: 'court' }),
                /providerApiKey/);
});

// ======================================================================
// 2. L ANALYSE DES TRAMES
// ======================================================================

test('une trame coupee par une frontiere de lecture n est pas analysee a moitie', () => {
  const { frames, rest } = splitFrames('event: a\ndata: 1\n\nevent: b\ndata:');
  assert.equal(frames.length, 1);
  assert.equal(rest, 'event: b\ndata:');
});

test('les fins de ligne CRLF sont acceptees', () => {
  const { frames } = splitFrames('event: a\r\ndata: 1\r\n\r\n');
  assert.equal(frames.length, 1);
  assert.deepEqual(parseFrame(frames[0]), { event: 'a', data: 1 });
});

test('une trame sans nom d evenement est un `message`, par defaut SSE', () => {
  assert.deepEqual(parseFrame('data: {"a":1}'), { event: 'message', data: { a: 1 } });
});

test('🔴 une trame illisible est SIGNALEE, pas avalee', () => {
  // Un flux corrompu ne doit pas ressembler a un flux sans signal.
  const p = parseFrame('event: x\ndata: {pas du json');
  assert.equal(p?.event, 'x');
  assert.ok((p?.data as Record<string, unknown>).__unparsable);
});

// ======================================================================
// 3. LA LECTURE DU FLUX
// ======================================================================

test('les signaux sont recus dans l ordre, et le `done` termine', async () => {
  const r = await consumeStream({
    ...DEMANDE,
    fetchImpl: fluxFactice([
      trame('provider_info', { provider: 'openai' }),
      trame('chunk', { content: 'Le ' }),
      trame(SIGNAL_EVENT, signal(1, ['first'])),
      trame('chunk', { content: 'ciel ' }),
      trame(SIGNAL_EVENT, signal(2, ['coverage', 'stability'])),
      trame('done', { request_id: 'req-stream-0001', decision: 'ALLOW' }),
    ]),
    clock: (() => { let t = 0; return () => (t += 10); })(),
  });
  assert.equal(r.ending, ENDED_COMPLETED);
  assert.equal(r.signals.length, 2);
  assert.deepEqual(r.signals.map((s) => s.signal.sequence), [1, 2]);
  assert.equal(r.chunksSeen, 2);
  assert.equal(r.done?.request_id, 'req-stream-0001');
  assert.equal(r.stoppedEarly, false);
  assert.equal(r.stoppedOn, null);
});

test('🔴 le signal est recu AVANT la fin : la preuve est le compte de fragments', async () => {
  // Au moment ou le premier signal arrive, des fragments restent a venir. C est
  // exactement ce que « intra-generation » veut dire du point de vue du
  // consommateur.
  const trames = [
    trame('chunk', { content: 'a' }),
    trame(SIGNAL_EVENT, signal(1, ['first'])),
    ...Array.from({ length: 5 }, () => trame('chunk', { content: 'b' })),
    trame('done', { request_id: 'r' }),
  ];
  const r = await consumeStream({ ...DEMANDE, fetchImpl: fluxFactice(trames) });
  assert.equal(r.signals.length, 1);
  // Le signal porte le jeton 20 ; le flux a vu six fragments en tout.
  assert.equal(r.signals[0].signal.sequence, 1);
  assert.equal(r.chunksSeen, 6);
});

test('le tampon survit a un decoupage arbitraire des lectures', async () => {
  const trames = [
    trame(SIGNAL_EVENT, signal(1, ['first'])),
    trame(SIGNAL_EVENT, signal(2, ['freshness'])),
    trame('done', { request_id: 'r' }),
  ];
  for (const morceaux of [1, 3, 7, 50, 500]) {
    const r = await consumeStream({
      ...DEMANDE, fetchImpl: fluxFactice(trames, morceaux),
    });
    assert.equal(r.signals.length, 2, `decoupage en ${morceaux} morceaux`);
    assert.equal(r.ending, ENDED_COMPLETED, `decoupage en ${morceaux}`);
  }
});

test('un flux qui s arrete sans `done` est NOMME, pas confondu avec un succes', async () => {
  const r = await consumeStream({
    ...DEMANDE,
    fetchImpl: fluxFactice([trame(SIGNAL_EVENT, signal(1, ['first']))]),
  });
  assert.equal(r.ending, ENDED_WITHOUT_DONE);
  assert.equal(r.done, null);
});

test('un hote incapable de servir un flux est refuse en le DISANT', async () => {
  const sansCorps: StreamFetchLike = async () => ({
    ok: true, status: 200, text: async () => '', body: null,
  });
  await assert.rejects(
    () => consumeStream({ ...DEMANDE, fetchImpl: sansCorps }),
    /cannot stream/,
  );
});

test('une erreur HTTP n echoue JAMAIS la cle du fournisseur', async () => {
  const errone: StreamFetchLike = async () => ({
    ok: false, status: 402,
    text: async () => '{"detail":"quota exhausted"}',
    body: null,
  });
  await assert.rejects(
    () => consumeStream({ ...DEMANDE, fetchImpl: errone }),
    (e: unknown) => {
      assert.ok(e instanceof StreamError);
      assert.equal(e.httpStatus, 402);
      assert.ok(!e.message.includes(CLE), 'la cle du fournisseur a fui');
      return true;
    },
  );
});

test('la route employee est celle du flux gouverne, et la cle voyage en en-tete', async () => {
  let vuUrl = ''; let vuInit: Record<string, unknown> = {};
  const espion: StreamFetchLike = async (url, init) => {
    vuUrl = url; vuInit = init;
    return { ok: true, status: 200, text: async () => '',
             body: { getReader: () => ({ read: async () => ({ done: true }),
                                         cancel: async () => {} }) } };
  };
  await consumeStream({ ...DEMANDE, fetchImpl: espion });
  assert.equal(vuUrl, `https://api.invalid${STREAM_PATH}`);
  const h = vuInit.headers as Record<string, string>;
  assert.equal(h['X-API-Key'], 'nm_fixture');
  assert.equal(h.Accept, 'text/event-stream');
  assert.ok(!vuUrl.includes('nm_fixture'), 'la cle NeoMundi ne doit pas etre dans l URL');
  // 🔴 Et un `AbortSignal`, pas une paire de timers -- le scanner
  // communautaire interdit `setTimeout` et `clearTimeout`.
  assert.ok(vuInit.signal, 'aucun AbortSignal transmis');
});

// ======================================================================
// 4. LA BIFURCATION DU CONSOMMATEUR
// ======================================================================

test('`never` est le defaut : rien ne s arrete si l auteur ne l a pas demande', async () => {
  const trames = [
    trame(SIGNAL_EVENT, signal(1, ['first'])),
    trame(SIGNAL_EVENT, signal(2, ['freshness'])),
    trame('done', { request_id: 'r' }),
  ];
  const r = await consumeStream({ ...DEMANDE, fetchImpl: fluxFactice(trames) });
  assert.equal(r.stoppedEarly, false);
  assert.equal(r.ending, ENDED_COMPLETED);
});

test('🔴 la condition DECLAREE par l auteur fait cesser la lecture', async () => {
  const trames = [
    trame('chunk', { content: 'a' }),
    trame(SIGNAL_EVENT, signal(1, ['first'])),
    trame('chunk', { content: 'b' }),
    trame(SIGNAL_EVENT, signal(2, ['freshness'])),
    ...Array.from({ length: 10 }, () => trame('chunk', { content: 'c' })),
    trame('done', { request_id: 'r' }),
  ];
  const r = await consumeStream({
    ...DEMANDE, stopWhen: STOP_ON_FRESHNESS, fetchImpl: fluxFactice(trames),
  });
  assert.equal(r.stoppedEarly, true);
  assert.equal(r.ending, ENDED_STOPPED_BY_WORKFLOW);
  assert.equal(r.stoppedOn?.signal.sequence, 2);
  // 🔴 ET LE COUT, EPINGLE : la generation est abandonnee, donc il n y a PAS
  // de `done` et AUCUNE observation ne sera persistee pour ce tour. Un bras
  // qui s arrete ainsi produit des tours SANS mesure de cloture.
  assert.equal(r.done, null, 'un arret precoce ne peut pas avoir de `done`');
  assert.equal(r.chunksSeen, 2, 'la lecture a cesse, les fragments suivants non vus');
});

test('une condition qui ne se produit pas laisse le flux aller au bout', async () => {
  const trames = [
    trame(SIGNAL_EVENT, signal(1, ['first'])),
    trame(SIGNAL_EVENT, signal(2, ['coverage'])),
    trame('done', { request_id: 'r' }),
  ];
  const r = await consumeStream({
    ...DEMANDE, stopWhen: STOP_ON_STABILITY, fetchImpl: fluxFactice(trames),
  });
  assert.equal(r.stoppedEarly, false);
  assert.equal(r.ending, ENDED_COMPLETED);
});

test('🔴 la condition se lit sur `changed`, JAMAIS sur `decision`', () => {
  // Mesure du 2026-12-02 : `decision` vaut `ALLOW` sur toutes les fenetres des
  // quatre scenarios, derive reelle comprise. Une condition posee sur lui ne
  // se produirait jamais.
  // 🟢 Et on passe par le normaliseur REEL plutot que par une conversion :
  // la condition est ainsi eprouvee sur ce qu un vrai flux produit.
  const s: RuntimeSignal = normaliseRuntimeSignal(
    signal(1, ['freshness'], {
      governance: { decision: 'FLAG', decision_is_provisional: true },
    }),
  );
  assert.equal(satisfiesStop(s, STOP_ON_FRESHNESS), true);
  assert.equal(satisfiesStop(s, STOP_ON_STABILITY), false);
  assert.equal(satisfiesStop(s, STOP_ON_ANY_SIGNAL), true);
  assert.equal(satisfiesStop(s, STOP_NEVER), false);
});

test('un signal sans `changed` ne satisfait aucune condition', () => {
  const s = normaliseRuntimeSignal({ sequence: 1 });
  for (const c of [STOP_ON_FRESHNESS, STOP_ON_STABILITY, STOP_ON_ANY_SIGNAL]) {
    assert.equal(satisfiesStop(s, c), false);
  }
});

// ======================================================================
// 5. CE QUE LE RESULTAT DIT DE QUI A AGI
// ======================================================================

test('🔴 le signal du serveur garde `enforcement.applied: false`, meme apres un arret', async () => {
  // Les deux faits sont distincts et portes par deux champs distincts :
  // NeoMundi n a rien applique (c est vrai), et le WORKFLOW a agi (c est vrai
  // aussi). Ecraser le premier avec le second serait faire dire au serveur ce
  // que le client a fait.
  const trames = [
    trame(SIGNAL_EVENT, signal(1, ['freshness'])),
    trame('done', { request_id: 'r' }),
  ];
  const r = await consumeStream({
    ...DEMANDE, stopWhen: STOP_ON_ANY_SIGNAL, fetchImpl: fluxFactice(trames),
  });
  assert.equal(r.stoppedEarly, true);
  const e = (r.stoppedOn!.signal as unknown as { enforcement: { applied: boolean; by: unknown } })
    .enforcement;
  assert.equal(e.applied, false);
  assert.equal(e.by, null);
});

test('la latence de RECEPTION est mesuree, et distincte de l horodatage d emission', async () => {
  const trames = [
    trame(SIGNAL_EVENT, signal(1, ['first'])),
    trame('done', { request_id: 'r' }),
  ];
  const r = await consumeStream({
    ...DEMANDE,
    fetchImpl: fluxFactice(trames),
    clock: (() => { let t = 1000; return () => (t += 25); })(),
  });
  assert.ok(r.signals[0].receivedAfterMs > 0);
  // 🔴 Les deux quantites coexistent et ne se confondent pas : l une est du
  // serveur, l autre du consommateur, et leur ecart est le transport.
  assert.ok(typeof r.signals[0].signal.emittedAt === 'string'
            || r.signals[0].signal.emittedAt === undefined);
  assert.ok(r.totalMs >= r.signals[0].receivedAfterMs);
});

// ======================================================================
// Le normaliseur : ce qu'il refuse de laisser passer
// ======================================================================

test('🔴 un agregat retenu reste `null` et ne devient JAMAIS 0', () => {
  // La conversion lache de JavaScript ferait `0` d un `null`, soit la valeur
  // la plus FAVORABLE de l echelle : une panne d evaluateur se lirait comme
  // une qualite mesuree au pire. Le meme garde que `submit.ts`, et c est tout
  // l objet de `shape.ts`.
  const s = normaliseRuntimeSignal(
    signal(1, [], { measurement: { status: 'partial', stability_score: null } }),
  );
  assert.equal(s.measurement.stabilityScore, null);
  assert.notEqual(s.measurement.stabilityScore, 0);
  // Et un zero REEL reste un zero : le garde distingue les deux.
  const z = normaliseRuntimeSignal(
    signal(2, [], { measurement: { status: 'partial', stability_score: 0 } }),
  );
  assert.equal(z.measurement.stabilityScore, 0);
});

test("🔴 un `enforcement.applied: true` du reseau n'atteint PAS le workflow", () => {
  // La propriete la plus importante de ce fichier. Meme si un serveur futur,
  // altere ou usurpe pretendait avoir applique une action, ce nœud ne le
  // transmet pas : l autorite sur l action appartient au consommateur, et
  // aucune charge reseau ne doit pouvoir la lui retirer.
  const hostile = normaliseRuntimeSignal(
    signal(1, ['freshness'], {
      enforcement: { applied: true, by: 'neomundi-server' },
      advisory: { recommendation: 'stop the generation now' },
    }),
  );
  assert.equal(hostile.enforcement.applied, false);
  assert.equal(hostile.enforcement.by, null);
  // 🔴 Et aucune recommandation ne traverse non plus : `advisory` est `null`
  // par type, parce que cette route n en publie aucune. Un bloc arrive par le
  // reseau ne doit pas se mettre a en publier une.
  assert.equal(hostile.advisory, null);
});

test('une charge entierement vide produit des `null`, pas une exception', () => {
  // Un flux corrompu doit se lire, pas faire tomber le nœud : le workflow doit
  // pouvoir CONSTATER qu il n a rien recu d exploitable.
  const s = normaliseRuntimeSignal({});
  assert.equal(s.requestId, null);
  assert.equal(s.sequence, null);
  assert.equal(s.measurement.status, null);
  assert.equal(s.measurement.signalsStale, null);
  assert.equal(s.governance.decision, null);
  assert.equal(s.changed, null);
  assert.deepEqual(normaliseRuntimeSignal({ changed: [] }).changed, []);
  assert.equal(s.enforcement.applied, false);
});

test('une liste partiellement convertible est refusee EN ENTIER', () => {
  // Nettoyer en silence publierait, sous le meme nom, une liste qui n est pas
  // celle que le serveur a servie.
  const s = normaliseRuntimeSignal(
    signal(1, [], {
      measurement: { status: 'partial', signals_stale: ['coherence', 42] },
    }),
  );
  assert.equal(s.measurement.signalsStale, null);
});

test('un `sequence` non entier ou negatif est refuse', () => {
  // Le compteur sert a detecter une perte ou un desordre. Une valeur qui n est
  // pas un rang ne peut pas servir a cela, et vaut donc mieux `null`.
  for (const mauvais of [-1, 1.5, '3', null]) {
    const s = normaliseRuntimeSignal({ sequence: mauvais });
    assert.equal(s.sequence, null, `sequence=${String(mauvais)}`);
  }
  assert.equal(normaliseRuntimeSignal({ sequence: 0 }).sequence, 0);
});

test('🔴 `changed` arrive du serveur et n est pas reinvente', () => {
  // Le vocabulaire de la bifurcation est celui du serveur. Un troisieme
  // vocabulaire, apres celui du serveur et celui de la librairie, serait la
  // pire option -- et un nom inconnu doit traverser tel quel plutot que d etre
  // filtre, sinon une cause nouvelle du serveur deviendrait invisible.
  const s = normaliseRuntimeSignal(signal(1, ['freshness', 'cause_future']));
  assert.deepEqual(s.changed, ['freshness', 'cause_future']);
  assert.equal(satisfiesStop(s, STOP_ON_FRESHNESS), true);
  assert.equal(satisfiesStop(s, STOP_ON_ANY_SIGNAL), true);
});

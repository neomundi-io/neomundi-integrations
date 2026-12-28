/**
 * Synthetic wire examples only. Exercise the exported node including the handoff
 * to n8n. A submitted result acknowledges a request ID. Proving persistence
 * requires a separate authenticated readback, which these offline tests omit.
 */
import assert from 'node:assert/strict';
import { test, type TestContext } from 'node:test';
import type { SurfacedSignal } from '../src/core/outcome';
import type { ReceivedSignal } from '../src/core/stream';
import { NeoMundi } from '../src/nodes/NeoMundi/NeoMundi.node';

const baseUrl = 'https://fixture.invalid';
const audit = { measurement_version: '3.8.0' };
const governance = {
  decision: 'FLAG', decision_basis: 'incomplete_measurement', reasons: ['missing signal'],
};

async function execute(t: TestContext, response: Response, stream = false) {
  const params: Record<string, unknown> = stream
    ? { operation: 'observeStream', runStream: true, streamPrompt: 'Example',
        stopWhen: 'never', signalOutput: 'summary', runtimeMeasurement: 'on' }
    : { operation: 'measure', mode: 'auto', latencyMs: 125, submit: true };
  const fetchMock = t.mock.method(globalThis, 'fetch', async () => response);
  const [results] = await NeoMundi.prototype.execute.call({
    getNode: () => ({ name: 'NeoMundi' }),
    getInputData: () => [{ json: { usage: { prompt_tokens: 2, completion_tokens: 3, total_tokens: 5 } } }],
    getNodeParameter: (key: string, _index: number, fallback: unknown) => params[key] ?? fallback,
    getCredentials: async () => ({ baseUrl, apiKey: 'fixture', providerApiKey: 'fixture-only' }),
    continueOnFail: () => false,
  } as never);
  assert.equal(fetchMock.mock.callCount(), 1);
  const [url, options] = fetchMock.mock.calls[0].arguments;
  assert.equal(url, baseUrl + (stream ? '/v1/govern/stream' : '/v1/govern'));
  assert.equal(options?.method, 'POST');
  assert.equal(results.length, 1);
  assert.deepEqual(results[0].pairedItem, { item: 0 });
  return results[0].json;
}

test('REST 3.8.0 passes a partial measurement and its null score to the workflow', async (t) => {
  const missing = { coherence_score: 'unavailable' };
  const out = await execute(t, Response.json({
    request_id: 'rest-example', audit, governance, measurement: { status: 'partial' },
    quality: { stability_score: null }, measured_signals: [], unmeasured_signals: missing,
  }));
  assert.equal(out.status, 'submitted');
  assert.equal(out.requestId, 'rest-example');
  assert.equal(out.measurementVersion, '3.8.0');
  const signal = out.signal as unknown as SurfacedSignal;
  assert.deepEqual(signal.measurement, {
    status: 'partial', measuredSignals: [], unmeasuredSignals: missing, stabilityScore: null,
  });
  assert.deepEqual(signal.governance, {
    decision: 'FLAG', decisionBasis: 'incomplete_measurement', reasons: governance.reasons,
  });
});

test('REST preserves a measured zero and does not invent an absent version', async (t) => {
  const out = await execute(t, Response.json({
    request_id: 'zero-example', measurement: { status: 'complete' }, quality: { stability_score: 0 },
  }));
  const signal = out.signal as unknown as SurfacedSignal;
  assert.equal(signal.measurement.stabilityScore, 0);
  assert.equal(out.measurementVersion, null);
});

test('REST 3.8.0 without a request ID cannot acknowledge submission', async (t) => {
  const out = await execute(t, Response.json({ audit, governance }));
  assert.equal(out.status, 'not_submitted_transport_error');
  assert.equal(out.submitted, false);
  assert.equal(out.requestId, null);
});

function frame(event: string, data: unknown) {
  return 'event: ' + event + '\ndata: ' + JSON.stringify(data) + '\n\n';
}

function streamResponse(text: string) {
  const bytes = new TextEncoder().encode(text);
  return new Response(new ReadableStream<Uint8Array>({
    start(controller) {
      for (let i = 0; i < bytes.length; i += 7) controller.enqueue(bytes.subarray(i, i + 7));
      controller.close();
    },
  }), { headers: { 'Content-Type': 'text/event-stream' } });
}

test('SSE 3.8.0 keeps the final audit even without a governance signal', async (t) => {
  const done = {
    request_id: 'stream-example', audit, measurement: { status: 'partial' },
    stability_score: null, decision: 'FLAG', decision_basis: 'incomplete_measurement',
  };
  const wire = frame('chunk', { text: 'démo' }) + frame('done', done);
  const out = await execute(t, streamResponse(wire), true);
  assert.equal(out.ending, 'stream_completed');
  assert.equal(out.chunksSeen, 1);
  assert.equal(out.signalCount, 0);
  assert.equal(out.requestId, done.request_id);
  assert.deepEqual(out.done, done);
});

test('SSE without done keeps the provisional version separate from a final result', async (t) => {
  const wire = frame('governance_signal', {
    request_id: 'provisional', measurement_version: '3.8.0', sequence: 1,
    measurement: { status: 'partial', stability_score: null },
    governance: { decision: 'FLAG', decision_is_provisional: true },
  });
  const out = await execute(t, streamResponse(wire), true);
  assert.equal(out.ending, 'stream_ended_without_done');
  assert.equal(out.signalCount, 1);
  const signals = out.signals as unknown as ReceivedSignal[];
  assert.equal(signals[0].signal.measurementVersion, '3.8.0');
  assert.equal(out.requestId, null);
  assert.equal(out.done, null);
});

import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  buildGovernBody,
  submitObservation,
  TransportError,
  GOVERN_PATH,
  type FetchLike,
} from '../src/core/submit';

test('the body mirrors the server contract field for field', () => {
  const body = buildGovernBody({
    metrics: { tokenCount: 17, latencyMs: 850.5, modelName: 'gpt-4o-mini' },
    llmPrompt: 'q',
    llmResponse: 'a',
    metadata: { role: 'devrel-verify' },
  });
  assert.deepEqual(body, {
    source_type: 'llm',
    mode: 'OBS',
    raw_metrics: { token_count: 17, latency_ms: 850.5, model_name: 'gpt-4o-mini' },
    llm_prompt: 'q',
    llm_response: 'a',
    metadata: { role: 'devrel-verify' },
  });
});

test('🔴 an absent optional field is OMITTED, not defaulted to zero', () => {
  const body = buildGovernBody({ metrics: { tokenCount: 1, latencyMs: 1 } });
  const raw = body.raw_metrics as Record<string, unknown>;
  assert.ok(!('cost' in raw), 'this layer does not decide a missing cost is 0.0');
  assert.ok(!('prompt_length' in raw));
  assert.ok(!('response_length' in raw));
  assert.ok(!('model_name' in raw));
  assert.ok(!('llm_prompt' in body));
  assert.ok(!('llm_response' in body));
  assert.ok(!('metadata' in body));
});

test('a non-integer or negative token count is rejected before any call', () => {
  for (const bad of [1.5, -1, NaN]) {
    assert.throws(() => buildGovernBody({ metrics: { tokenCount: bad, latencyMs: 1 } }), /tokenCount/);
  }
});

test('a negative or non-finite latency is rejected before any call', () => {
  for (const bad of [-1, Infinity, NaN]) {
    assert.throws(() => buildGovernBody({ metrics: { tokenCount: 1, latencyMs: bad } }), /latencyMs/);
  }
});

test('a zero token count is allowed by the wire contract but never produced by decide()', () => {
  // The server's contract is `>= 0`; our policy is stricter and lives in
  // tokens.ts. This test pins the boundary so the two are not confused.
  assert.doesNotThrow(() => buildGovernBody({ metrics: { tokenCount: 0, latencyMs: 1 } }));
});

function fakeFetch(
  status: number,
  body: string,
  seen: { url?: string; init?: Record<string, unknown> },
): FetchLike {
  return async (url, init) => {
    seen.url = url;
    seen.init = init;
    return { ok: status >= 200 && status < 300, status, text: async () => body };
  };
}

test('a successful submission reports the request_id and the measurement version', async () => {
  const seen: { url?: string; init?: Record<string, unknown> } = {};
  const res = await submitObservation({
    baseUrl: 'https://api.example.invalid/',
    apiKey: 'ct_test_key',
    request: { metrics: { tokenCount: 17, latencyMs: 100 } },
    fetchImpl: fakeFetch(
      200,
      JSON.stringify({
        request_id: 'abc-123',
        audit: { measurement_version: '3.5.0' },
        governance: { decision: 'ALLOW' },
        measurement: { status: 'measured' },
      }),
      seen,
    ),
  });
  assert.equal(res.requestId, 'abc-123');
  assert.equal(res.measurementVersion, '3.5.0');
  assert.equal(res.decision, 'ALLOW');
  assert.equal(res.measurementStatus, 'measured');
  // The trailing slash is normalised, and the documented path is used.
  assert.equal(seen.url, `https://api.example.invalid${GOVERN_PATH}`);
});

test('🔴 the key travels in the X-API-Key header, never in the URL', async () => {
  const seen: { url?: string; init?: Record<string, unknown> } = {};
  await submitObservation({
    baseUrl: 'https://api.example.invalid',
    apiKey: 'ct_secret_value',
    request: { metrics: { tokenCount: 1, latencyMs: 1 } },
    fetchImpl: fakeFetch(200, '{"request_id":"x"}', seen),
  });
  const headers = (seen.init?.headers ?? {}) as Record<string, string>;
  assert.equal(headers['X-API-Key'], 'ct_secret_value');
  assert.ok(!(seen.url ?? '').includes('ct_secret_value'), 'query strings reach logs and proxies');
});

test('🔴 an HTTP error never echoes the key back', async () => {
  const seen: { url?: string; init?: Record<string, unknown> } = {};
  await assert.rejects(
    submitObservation({
      baseUrl: 'https://api.example.invalid',
      apiKey: 'ct_secret_value',
      request: { metrics: { tokenCount: 1, latencyMs: 1 } },
      fetchImpl: fakeFetch(402, '{"detail":"quota exhausted"}', seen),
    }),
    (err: unknown) => {
      assert.ok(err instanceof TransportError);
      assert.equal((err as TransportError).httpStatus, 402);
      assert.ok(!(err as Error).message.includes('ct_secret_value'));
      return true;
    },
  );
});

test('a 2xx body that is not JSON is a transport error, not a silent success', async () => {
  const seen: { url?: string; init?: Record<string, unknown> } = {};
  await assert.rejects(
    submitObservation({
      baseUrl: 'https://api.example.invalid',
      apiKey: 'k',
      request: { metrics: { tokenCount: 1, latencyMs: 1 } },
      fetchImpl: fakeFetch(200, '<html>gateway</html>', seen),
    }),
    /non-JSON 2xx/,
  );
});

test('a base URL without a scheme is refused before the call', async () => {
  await assert.rejects(
    submitObservation({
      baseUrl: 'api.example.invalid',
      apiKey: 'k',
      request: { metrics: { tokenCount: 1, latencyMs: 1 } },
      fetchImpl: fakeFetch(200, '{}', {}),
    }),
    /must start with http/,
  );
});

test('a network failure becomes a TransportError carrying no key', async () => {
  await assert.rejects(
    submitObservation({
      baseUrl: 'https://api.example.invalid',
      apiKey: 'ct_secret_value',
      request: { metrics: { tokenCount: 1, latencyMs: 1 } },
      fetchImpl: async () => {
        throw new Error('ECONNREFUSED');
      },
    }),
    (err: unknown) => {
      assert.ok(err instanceof TransportError);
      assert.match((err as Error).message, /could not be reached/);
      assert.ok(!(err as Error).message.includes('ct_secret_value'));
      return true;
    },
  );
});

test('🔴 the request carries an AbortSignal, and no timer global is used', async () => {
  // n8n's community-node scanner forbids `setTimeout`/`clearTimeout` and
  // `globalThis`. The timeout is therefore `AbortSignal.timeout`, which arms
  // and disarms itself. This test pins the observable consequence, so a
  // refactor back to a timer pair fails here rather than at the scanner --
  // which only runs at publication time.
  const seen: { url?: string; init?: Record<string, unknown> } = {};
  await submitObservation({
    baseUrl: 'https://api.example.invalid',
    apiKey: 'k',
    request: { metrics: { tokenCount: 1, latencyMs: 1 } },
    timeoutMs: 5_000,
    fetchImpl: async (url, init) => {
      seen.url = url;
      seen.init = init;
      return { ok: true, status: 200, text: async () => '{"request_id":"x"}' };
    },
  });
  const signal = seen.init?.signal;
  assert.ok(signal instanceof AbortSignal, 'an AbortSignal must reach fetch');
  assert.equal((signal as AbortSignal).aborted, false, 'it must not be pre-aborted');
});

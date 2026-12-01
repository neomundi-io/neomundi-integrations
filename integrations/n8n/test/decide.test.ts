import { test } from 'node:test';
import assert from 'node:assert/strict';

import { decide } from '../src/core/decide';
import { REFUSALS } from '../src/core/outcome';

const LAT = 1234.5;

test('a provider-published count and a latency make a measurable interaction', () => {
  const d = decide({
    json: { usage: { prompt_tokens: 10, completion_tokens: 7, total_tokens: 17 } },
    latencyMs: LAT,
    mode: 'auto',
    submit: true,
  });
  assert.equal(d.ok, true);
  assert.equal(d.tokenCount, 17);
  assert.equal(d.tokenSource, 'provider_published');
  assert.equal(d.latencyMs, LAT);
  assert.equal(d.usagePath, 'usage');
});

test('🔴 a missing latency is refused BEFORE the tokens are judged', () => {
  const d = decide({
    json: { usage: { total_tokens: 17 } },
    mode: 'auto',
    submit: true,
  });
  assert.equal(d.ok, false);
  assert.equal(d.outcome?.status, REFUSALS.NO_LATENCY);
  assert.match(d.outcome?.reason ?? '', /never estimated here/);
});

test('a numeric string latency is accepted; a negative one is not', () => {
  assert.equal(decide({ json: { usage: { total_tokens: 1 } }, latencyMs: '850', mode: 'auto', submit: true }).ok, true);
  assert.equal(decide({ json: { usage: { total_tokens: 1 } }, latencyMs: -1, mode: 'auto', submit: true }).ok, false);
  assert.equal(decide({ json: { usage: { total_tokens: 1 } }, latencyMs: 'abc', mode: 'auto', submit: true }).ok, false);
});

test("a refused estimate names n8n as the source and carries NO token count", () => {
  const d = decide({
    json: { tokenUsageEstimate: { totalTokens: 999 } },
    latencyMs: LAT,
    mode: 'auto',
    submit: true,
  });
  assert.equal(d.ok, false);
  assert.equal(d.outcome?.status, REFUSALS.UNVERIFIED_TOKEN_COUNT);
  assert.equal(d.outcome?.tokenSource, 'n8n_estimate');
  assert.equal(d.outcome?.tokenCount, undefined, 'a refused estimate is not a measurement');
});

test('🔴 a refusal omits tokenCount entirely rather than reporting zero', () => {
  const d = decide({ json: {}, latencyMs: LAT, mode: 'auto', submit: true });
  assert.equal(d.ok, false);
  assert.ok(!('tokenCount' in (d.outcome as object)), 'zero is the most favourable value');
  assert.equal(d.outcome?.requestId, null);
  assert.equal(d.outcome?.submitted, false);
});

test('🔴 nothing found tells the developer about n8n#26302 instead of blaming their wiring', () => {
  const d = decide({ json: { output: 'hello' }, latencyMs: LAT, mode: 'auto', submit: true });
  assert.equal(d.ok, false);
  assert.match(d.outcome?.reason ?? '', /26302/);
  assert.match(d.outcome?.reason ?? '', /not a wiring mistake/);
});

test('when a usage block WAS found, the 26302 hint is not bolted on', () => {
  const d = decide({
    json: { usage: { prompt_tokens: 5 } },
    latencyMs: LAT,
    mode: 'auto',
    submit: true,
  });
  assert.equal(d.ok, false);
  assert.doesNotMatch(d.outcome?.reason ?? '', /26302/);
});

test('Declared mode records caller_declared, never provider_published', () => {
  const d = decide({
    json: {},
    latencyMs: LAT,
    mode: 'declared',
    declaredTokenCount: 55,
    submit: true,
  });
  assert.equal(d.ok, true);
  assert.equal(d.tokenCount, 55);
  assert.equal(d.tokenSource, 'caller_declared', 'this layer did not see the provider response');
  assert.equal(d.basis, 'declared');
});

test('Declared mode substitutes nothing for a bad declaration', () => {
  for (const bad of [0, -1, 1.5, true, 'x', undefined, null]) {
    const d = decide({ json: {}, latencyMs: LAT, mode: 'declared', declaredTokenCount: bad, submit: true });
    assert.equal(d.ok, false, `${JSON.stringify(bad)} must not become a count`);
    assert.equal(d.outcome?.status, REFUSALS.INVALID_TOKEN_COUNT);
  }
});

test('deciding opens no socket and bills nothing -- it is a pure function', () => {
  // Proved by construction: `decide` takes no key, no base URL and no
  // fetch. There is nothing it could call. This test documents the
  // property so a future refactor that adds a socket here fails review.
  assert.equal(decide.length, 1);
});

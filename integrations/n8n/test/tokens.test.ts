/**
 * The token-count policy, proved without n8n, without a key, without a
 * socket. `n8n` is NOT imported by this suite: the shapes it writes are
 * injected as plain objects, so the policy is provable without the host.
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  providerTokenCount,
  positiveInt,
  TOKENS_PROVIDER_TOTAL,
  TOKENS_PROVIDER_SUM,
} from '../src/core/tokens';
import { REFUSALS } from '../src/core/outcome';

test('the provider total is used literally', () => {
  const r = providerTokenCount({ promptTokens: 10, completionTokens: 7, totalTokens: 17 }, null);
  assert.equal(r.ok, true);
  if (!r.ok) return;
  assert.equal(r.tokenCount, 17);
  assert.equal(r.basis, TOKENS_PROVIDER_TOTAL);
  assert.equal(r.tokenSource, 'provider_published');
});

test('with no total, the two published halves are summed -- and nothing else is', () => {
  const r = providerTokenCount({ promptTokens: 10, completionTokens: 7 }, null);
  assert.equal(r.ok, true);
  if (!r.ok) return;
  assert.equal(r.tokenCount, 17);
  assert.equal(r.basis, TOKENS_PROVIDER_SUM);
});

test("n8n's ESTIMATE is refused, under litellm-neomundi's existing name", () => {
  const r = providerTokenCount(null, { promptTokens: 10, completionTokens: 7, totalTokens: 17 });
  assert.equal(r.ok, false);
  if (r.ok) return;
  assert.equal(r.status, REFUSALS.UNVERIFIED_TOKEN_COUNT);
  assert.match(r.reason, /estimate is never submitted/);
});

test('a refused estimate does not leak its number into the result', () => {
  const r = providerTokenCount(null, { totalTokens: 999 });
  assert.equal(r.ok, false);
  assert.equal((r as unknown as { tokenCount?: number }).tokenCount, undefined);
});

test('no usage of any kind is a different refusal from a refused estimate', () => {
  const r = providerTokenCount(null, null);
  assert.equal(r.ok, false);
  if (r.ok) return;
  assert.equal(r.status, REFUSALS.NO_TOKEN_COUNT);
});

test('🔴 n8n#43273: completionTokens 0 is refused EVEN WITH a positive total', () => {
  // This is the Bedrock signature: n8n records a real `tokenUsage` whose
  // completion is 0, and the total beside it is prompt-only. Read
  // total-first it would submit a well-formed UNDERSTATEMENT.
  const r = providerTokenCount({ promptTokens: 120, completionTokens: 0, totalTokens: 120 }, null);
  assert.equal(r.ok, false);
  if (r.ok) return;
  assert.equal(r.status, REFUSALS.INVALID_TOKEN_COUNT);
  assert.match(r.reason, /43273/);
});

test('a prompt-only usage block reconstitutes nothing', () => {
  const r = providerTokenCount({ promptTokens: 120 }, null);
  assert.equal(r.ok, false);
  if (r.ok) return;
  assert.equal(r.status, REFUSALS.INVALID_TOKEN_COUNT);
  assert.match(r.reason, /nothing is reconstituted/);
});

test('an empty usage object is not a measurement of zero', () => {
  const r = providerTokenCount({}, null);
  assert.equal(r.ok, false);
});

test('positiveInt refuses booleans, floats, negatives, zero and strings', () => {
  assert.equal(positiveInt(true), null, 'true is not 1');
  assert.equal(positiveInt(false), null);
  assert.equal(positiveInt(1.5), null);
  assert.equal(positiveInt(-3), null);
  assert.equal(positiveInt(0), null, 'zero is the most favourable value');
  assert.equal(positiveInt('17'), null, 'a string is not a count');
  assert.equal(positiveInt(NaN), null);
  assert.equal(positiveInt(Infinity), null);
  assert.equal(positiveInt(17), 17);
});

test('a total that is not a positive integer falls through to the halves', () => {
  const r = providerTokenCount({ promptTokens: 4, completionTokens: 6, totalTokens: 0 }, null);
  assert.equal(r.ok, true);
  if (!r.ok) return;
  assert.equal(r.tokenCount, 10);
  assert.equal(r.basis, TOKENS_PROVIDER_SUM);
});

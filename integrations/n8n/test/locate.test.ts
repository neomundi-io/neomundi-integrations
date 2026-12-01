import { test } from 'node:test';
import assert from 'node:assert/strict';

import { locateUsage, normaliseUsage } from '../src/core/locate';

test("the provider's snake_case usage body is normalised, not recomputed", () => {
  const u = normaliseUsage({ prompt_tokens: 11, completion_tokens: 5, total_tokens: 16 });
  assert.deepEqual(u, { promptTokens: 11, completionTokens: 5, totalTokens: 16 });
});

test('an absent key stays absent through normalisation', () => {
  const u = normaliseUsage({ prompt_tokens: 11 });
  assert.deepEqual(u, { promptTokens: 11 });
  assert.ok(!('completionTokens' in (u as object)));
});

test('a usage block of no known keys is not a usage block', () => {
  assert.equal(normaliseUsage({ foo: 1 }), null);
  assert.equal(normaliseUsage(null), null);
  assert.equal(normaliseUsage('17'), null);
  assert.equal(normaliseUsage([1, 2]), null);
});

test("the provider's own body wins over n8n's recording of it", () => {
  const found = locateUsage({
    usage: { total_tokens: 100 },
    response: { tokenUsage: { totalTokens: 200 } },
  });
  assert.equal(found.path, 'usage');
  assert.deepEqual(found.usage, { totalTokens: 100 });
});

test("the Chat Model sub-node shape response.tokenUsage is found", () => {
  const found = locateUsage({ response: { tokenUsage: { totalTokens: 42 } } });
  assert.equal(found.path, 'response.tokenUsage');
  assert.deepEqual(found.usage, { totalTokens: 42 });
});

test("a chain's top-level tokenUsage is found", () => {
  const found = locateUsage({ tokenUsage: { totalTokens: 42 } });
  assert.equal(found.path, 'tokenUsage');
});

test('an estimate is reported as an estimate, never as a usage block', () => {
  const found = locateUsage({ tokenUsageEstimate: { totalTokens: 42 } });
  assert.equal(found.path, 'tokenUsageEstimate');
  assert.equal(found.usage, null);
  assert.deepEqual(found.estimate, { totalTokens: 42 });
});

test('a real tokenUsage beats an estimate sitting beside it', () => {
  const found = locateUsage({
    tokenUsage: { totalTokens: 7 },
    tokenUsageEstimate: { totalTokens: 999 },
  });
  assert.equal(found.path, 'tokenUsage');
  assert.equal(found.estimate, null);
});

test('🔴 the search is SHALLOW: a totalTokens buried elsewhere is NOT harvested', () => {
  // A recursive hunt would find this and submit it. That is how a
  // measurement stops meaning anything.
  const found = locateUsage({
    data: { nested: { deep: { tokenUsage: { totalTokens: 500 } } } },
    items: [{ tokenUsage: { totalTokens: 600 } }],
  });
  assert.equal(found.path, null);
  assert.equal(found.usage, null);
});

test('a non-object item yields nothing rather than throwing', () => {
  assert.equal(locateUsage(null).path, null);
  assert.equal(locateUsage('x').path, null);
  assert.equal(locateUsage(42).path, null);
  assert.equal(locateUsage([]).path, null);
});

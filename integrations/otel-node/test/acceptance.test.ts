/**
 * CONTRIBUTING.md acceptance criteria 3, 5 and 8, against the same real
 * Vercel AI SDK `generateText()` call as `vercel-ai-sdk.test.ts`:
 *
 *   3. no exception from the integration ever reaches the host -- four
 *      distinct API failures;
 *   5. sampling at zero opens no socket and bills nothing;
 *   8. no key appears in any outcome or error message.
 *
 * Offline: `globalThis.fetch` is replaced by a stub in every test.
 */

import { test } from 'node:test';
import assert from 'node:assert/strict';

import { NodeTracerProvider } from '@opentelemetry/sdk-trace-node';
import { AsyncLocalStorageContextManager } from '@opentelemetry/context-async-hooks';
import { context } from '@opentelemetry/api';
import { OpenTelemetry } from '@ai-sdk/otel';
import { generateText, registerTelemetry } from 'ai';
import { MockLanguageModelV4 } from 'ai/test';
import type { LanguageModelV4GenerateResult } from '@ai-sdk/provider';

import { NeoMundiSpanProcessor, type NeoMundiSpanProcessorOptions } from '../src/processor';
import { REFUSALS, SKIPPED_SAMPLING } from '../src/outcome';

// Once per process -- see the note in vercel-ai-sdk.test.ts.
context.setGlobalContextManager(new AsyncLocalStorageContextManager().enable());

const KEY = 'ct_test_secret_must_not_leak';

function processorFor(options: NeoMundiSpanProcessorOptions): NeoMundiSpanProcessor {
  const processor = new NeoMundiSpanProcessor(options);
  const provider = new NodeTracerProvider({ spanProcessors: [processor] });
  processor.tracerProvider = provider;
  registerTelemetry(new OpenTelemetry({ tracer: provider.getTracer('ai') }));
  return processor;
}

const model = new MockLanguageModelV4({
  doGenerate: async (): Promise<LanguageModelV4GenerateResult> => ({
    finishReason: { unified: 'stop', raw: undefined },
    usage: {
      inputTokens: { total: 12, noCache: 12, cacheRead: undefined, cacheWrite: undefined },
      outputTokens: { total: 2, text: 2, reasoning: undefined },
    },
    content: [{ type: 'text', text: 'Paris.' }],
    warnings: [],
  }),
});

async function runWithFetch(fetchStub: typeof fetch, options: Partial<NeoMundiSpanProcessorOptions> = {}) {
  let calls = 0;
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async (...args: Parameters<typeof fetch>) => {
    calls += 1;
    return fetchStub(...args);
  }) as typeof fetch;
  try {
    const processor = processorFor({ submit: true, apiKey: KEY, baseUrl: 'https://example.invalid', ...options });
    let text = '';
    await processor.interaction(async (interaction) => {
      const result = await generateText({ model, prompt: 'Capital of France, one word.' });
      text = result.text;
      interaction.declare({ tokenCount: result.usage.totalTokens ?? undefined });
    });
    return { outcome: processor.lastOutcome!, calls, text };
  } finally {
    globalThis.fetch = originalFetch;
  }
}

const FAILURES: Array<[string, typeof fetch]> = [
  ['network unreachable', async () => { throw new TypeError('fetch failed'); }],
  ['HTTP 500', async () => new Response('boom', { status: 500 })],
  ['HTTP 401', async () => new Response('{"detail":"invalid key"}', { status: 401 })],
  ['non-JSON 2xx body', async () => new Response('<html>proxy</html>', { status: 200 })],
];

for (const [name, stub] of FAILURES) {
  test(`criterion 3 -- ${name}: the host call completes, the outcome says why, no key leaks`, async () => {
    const { outcome, calls, text } = await runWithFetch(stub);
    assert.equal(text, 'Paris.', 'the host application got its answer');
    assert.equal(calls, 1);
    assert.equal(outcome.status, REFUSALS.TRANSPORT_ERROR);
    assert.equal(outcome.requestId, null);
    assert.ok(!JSON.stringify(outcome).includes(KEY), 'criterion 8: the key is not in the outcome');
  });
}

test('criterion 5 -- sampleRate 0 opens no socket and bills nothing', async () => {
  const { outcome, calls, text } = await runWithFetch(
    async () => { throw new Error('must not be called'); },
    { sampleRate: 0 },
  );
  assert.equal(text, 'Paris.');
  assert.equal(calls, 0, 'no request was made');
  assert.equal(outcome.status, SKIPPED_SAMPLING);
});

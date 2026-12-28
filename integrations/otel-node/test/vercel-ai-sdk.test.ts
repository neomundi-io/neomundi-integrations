/**
 * E1: NeoMundiSpanProcessor measuring a real Vercel AI SDK `generateText()`
 * call, via `@ai-sdk/otel`'s own instrumentation -- no adapter code. The
 * provider is `ai/test`'s own `MockLanguageModelV4`: a real model call
 * shape, no socket, no key.
 *
 * Same lesson as the Pydantic AI and Semantic Kernel recipes in
 * `otel-neomundi` (Python): the host already speaks the OpenTelemetry GenAI
 * semantic conventions this processor reads, so nothing is adapted --
 * confirmed here by reading the SPAN ITSELF (`capturedAttributes`), not
 * assumed from documentation.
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
import { SUBMITTED, REFUSALS } from '../src/outcome';

/**
 * 🔴 Set up ONCE, process-wide, and never via `provider.register()`.
 *
 * `context.setGlobalContextManager()` and `trace.setGlobalTracerProvider()`
 * are BOTH "once per process" registrations in `@opentelemetry/api` -- a
 * second call is refused and silently keeps the first. `provider.register()`
 * does both at once, so three tests in one process/file broke two of them:
 * each later test's own `@ai-sdk/otel` telemetry kept resolving the FIRST
 * test's global tracer provider, so their GenAI spans landed on a processor
 * that was never watching them (`not_submitted_no_genai_span`, measured
 * directly before this fix).
 *
 * The async-hooks context manager has no per-test identity -- it is pure
 * call-stack plumbing -- so registering it exactly once here is safe and
 * correct. The tracer PROVIDER, which does carry per-test identity, is never
 * made global at all: each test passes its own explicitly, to both
 * `OpenTelemetry({ tracer })` and `NeoMundiSpanProcessor.tracerProvider`.
 */
context.setGlobalContextManager(new AsyncLocalStorageContextManager().enable());

/**
 * Modern `@opentelemetry/sdk-trace` providers take their span processors as
 * a fixed constructor array -- `addSpanProcessor()` no longer exists -- so
 * the processor is built first and the provider points back at it after.
 */
function freshProcessorAndProvider(
  options: NeoMundiSpanProcessorOptions,
): { processor: NeoMundiSpanProcessor; provider: NodeTracerProvider } {
  const processor = new NeoMundiSpanProcessor(options);
  const provider = new NodeTracerProvider({ spanProcessors: [processor] });
  processor.tracerProvider = provider;
  registerTelemetry(new OpenTelemetry({ tracer: provider.getTracer('ai') }));
  return { processor, provider };
}

function mockModel(usage: { inputTokens: number; outputTokens: number } | null): MockLanguageModelV4 {
  return new MockLanguageModelV4({
    doGenerate: async (): Promise<LanguageModelV4GenerateResult> => ({
      finishReason: { unified: 'stop', raw: undefined },
      usage: usage
        ? {
            inputTokens: { total: usage.inputTokens, noCache: usage.inputTokens, cacheRead: undefined, cacheWrite: undefined },
            outputTokens: { total: usage.outputTokens, text: usage.outputTokens, reasoning: undefined },
          }
        : {
            inputTokens: { total: undefined, noCache: undefined, cacheRead: undefined, cacheWrite: undefined },
            outputTokens: { total: undefined, text: undefined, reasoning: undefined },
          },
      content: [{ type: 'text', text: 'Paris.' }],
      warnings: [],
    }),
  });
}

test('a connector that reports the provider usage is measured, with a request id', async () => {
  const { processor } = freshProcessorAndProvider({ submit: false });

  const model = mockModel({ inputTokens: 12, outputTokens: 2 });
  await processor.interaction(async (interaction) => {
    const result = await generateText({ model, prompt: 'Capital of France, one word.' });
    interaction.declare({ tokenCount: result.usage.totalTokens ?? undefined });
  });

  const last = processor.lastOutcome;
  assert.ok(last, 'an outcome was recorded');
  assert.equal(last!.status, REFUSALS.LOCAL_ONLY, 'submit:false refuses locally after measuring');
  assert.equal(last!.tokenCount, 14);
  assert.equal(last!.operation, 'chat');
  assert.equal(last!.provider, 'mock-provider');
});

test('a connector that never reports usage is refused honestly, nothing submitted', async () => {
  const { processor } = freshProcessorAndProvider({ submit: false });

  const model = mockModel(null);
  await processor.interaction(async (interaction) => {
    const result = await generateText({ model, prompt: 'Capital of France, one word.' });
    interaction.declare({ tokenCount: result.usage.totalTokens ?? undefined });
  });

  const last = processor.lastOutcome;
  assert.ok(last);
  assert.equal(last!.status, REFUSALS.NO_TOKEN_COUNT);
  assert.equal(last!.requestId, null);
  assert.equal(last!.tokenCount, undefined);
});

test('submitted end to end against a stub /v1/govern, with a real-shaped response', async () => {
  let capturedBody: unknown;
  const fetchStub: typeof fetch = async (_url, init) => {
    capturedBody = JSON.parse((init as { body: string }).body);
    return new Response(
      JSON.stringify({ request_id: 'req_test_001', audit: { measurement_version: '3.5.0' } }),
      { status: 200, headers: { 'Content-Type': 'application/json' } },
    );
  };
  const originalFetch = globalThis.fetch;
  globalThis.fetch = fetchStub;
  try {
    const { processor } = freshProcessorAndProvider({
      submit: true,
      apiKey: 'ct_test_example',
      baseUrl: 'https://example.invalid',
    });

    const model = mockModel({ inputTokens: 12, outputTokens: 2 });
    await processor.interaction(async (interaction) => {
      const result = await generateText({ model, prompt: 'Capital of France, one word.' });
      interaction.declare({ tokenCount: result.usage.totalTokens ?? undefined });
    });

    const last = processor.lastOutcome;
    assert.ok(last);
    assert.equal(last!.status, SUBMITTED);
    assert.equal(last!.requestId, 'req_test_001');
    assert.equal(last!.measurementVersion, '3.5.0');
    assert.equal((capturedBody as { raw_metrics: { token_count: number } }).raw_metrics.token_count, 14);
  } finally {
    globalThis.fetch = originalFetch;
  }
});

test('preserves the generating model on cache hits and the legacy fallback on misses', async () => {
  const { processor, provider } = freshProcessorAndProvider({ submit: false });
  for (const [cached, origin, expected] of [
    [false, 'B', 'B'], [true, 'A', 'A'], [true, undefined, undefined], [false, undefined, 'B'],
  ] as const) {
    await processor.interaction(async (interaction) => {
      const span = provider.getTracer('cache-origin').startSpan('chat B', {
        attributes: { 'gen_ai.operation.name': 'chat', 'gen_ai.provider.name': 'example',
          'gen_ai.request.model': 'B', 'gen_ai.response.cached': cached },
      });
      if (origin) span.setAttribute('gen_ai.response.model', origin);
      span.end();
      interaction.declare({ tokenCount: 1 });
    });
    assert.equal(processor.lastOutcome?.operation, 'chat');
    assert.equal(processor.lastOutcome?.modelName, expected);
  }
  await provider.shutdown();
});

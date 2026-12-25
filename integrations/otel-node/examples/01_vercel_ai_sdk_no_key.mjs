// Five minutes, no key, no socket, no cost.
//
// A real Vercel AI SDK `generateText()` call, traced by the SDK's own
// `@ai-sdk/otel` instrumentation, measured by NeoMundiSpanProcessor with
// `submit: false`. The model is `ai/test`'s MockLanguageModelV4 so the
// example runs offline; swap in any provider model and nothing else changes.
//
//   npm install && npm run build
//   node examples/01_vercel_ai_sdk_no_key.mjs
//
// Expected output (documented in README.md):
//
//   answer: Paris.
//   provider usage: 14 tokens
//   neomundi outcome: not_submitted_local_only (operation=chat, provider=mock-provider, tokens=14)
//   no-usage call: not_submitted_no_token_count

import { NodeTracerProvider } from '@opentelemetry/sdk-trace-node';
import { AsyncLocalStorageContextManager } from '@opentelemetry/context-async-hooks';
import { context } from '@opentelemetry/api';
import { OpenTelemetry } from '@ai-sdk/otel';
import { generateText, registerTelemetry } from 'ai';
import { MockLanguageModelV4 } from 'ai/test';

import { NeoMundiSpanProcessor } from '../dist/index.js';

// 1. Your OpenTelemetry setup, with the processor added to it.
context.setGlobalContextManager(new AsyncLocalStorageContextManager().enable());
const neomundi = new NeoMundiSpanProcessor({ submit: false }); // no key needed
const provider = new NodeTracerProvider({ spanProcessors: [neomundi] });
neomundi.tracerProvider = provider;

// 2. Vercel AI SDK's own telemetry, pointed at that provider.
registerTelemetry(new OpenTelemetry({ tracer: provider.getTracer('ai') }));

function model(withUsage) {
  return new MockLanguageModelV4({
    doGenerate: async () => ({
      finishReason: { unified: 'stop', raw: undefined },
      usage: {
        inputTokens: { total: withUsage ? 12 : undefined, noCache: undefined, cacheRead: undefined, cacheWrite: undefined },
        outputTokens: { total: withUsage ? 2 : undefined, text: undefined, reasoning: undefined },
      },
      content: [{ type: 'text', text: 'Paris.' }],
      warnings: [],
    }),
  });
}

// 3. Delimit the interaction and declare the count the provider published.
await neomundi.interaction(async (interaction) => {
  const result = await generateText({ model: model(true), prompt: 'Capital of France, one word.' });
  console.log(`answer: ${result.text}`);
  console.log(`provider usage: ${result.usage.totalTokens} tokens`);
  interaction.declare({ tokenCount: result.usage.totalTokens ?? undefined });
});
const o = neomundi.lastOutcome;
console.log(`neomundi outcome: ${o.status} (operation=${o.operation}, provider=${o.provider}, tokens=${o.tokenCount})`);

// 4. A provider that publishes no usage is refused by name -- never estimated.
await neomundi.interaction(async (interaction) => {
  const result = await generateText({ model: model(false), prompt: 'Capital of France, one word.' });
  interaction.declare({ tokenCount: result.usage.totalTokens ?? undefined });
});
console.log(`no-usage call: ${neomundi.lastOutcome.status}`);

await provider.shutdown();

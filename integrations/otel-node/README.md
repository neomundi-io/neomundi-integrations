# otel-node-neomundi — Vercel AI SDK

[Français](README_FR.md) · [Limitations](LIMITATIONS.md) · [Value](VALUE.md) · [Changelog](CHANGELOG.md)

Measure a model call a **Node.js** application already traces with
OpenTelemetry, with the NeoMundi measurement API. Verified first against
**Vercel AI SDK**, whose own `@ai-sdk/otel` instrumentation emits the
OpenTelemetry GenAI spans this processor reads — no adapter code.

This is the Node port of [`otel-neomundi`](../otel/) (Python): same refusal
vocabulary, same deterministic sampling, same `/v1/govern` wire contract.

> **Evidence level E2** — 3 real observations submitted on 2026-12-26, **3/3
> re-read as persisted** under `measurement_version` 3.8.0, 0.09 CHF. Three
> real `generateText()` calls against a local Ollama, traced by `@ai-sdk/otel`
> and measured by **this package's compiled processor** — not by the Python
> SDK, which would have proven the wrong thing. Proof:
> [`evidence/e2_qualification_20261226T230047Z.json`](evidence/e2_qualification_20261226T230047Z.json).
> Plus 8 offline tests, green on Linux, macOS and Windows.
> **Not published on npm**: build it from source.

## Five minutes, no key, no cost

```bash
cd integrations/otel-node
npm install
npm run example
```

The example ([`examples/01_vercel_ai_sdk_no_key.mjs`](examples/01_vercel_ai_sdk_no_key.mjs))
makes a real `generateText()` call against `ai/test`'s `MockLanguageModelV4`,
with `submit: false`. Expected output:

```
answer: Paris.
provider usage: 14 tokens
neomundi outcome: not_submitted_local_only (operation=chat, provider=mock-provider, tokens=14)
no-usage call: not_submitted_no_token_count
```

The first call was fully measurable and stopped only because submission is
off. The second provider published no usage, and was refused by name rather
than estimated.

## Wiring it into your application

```ts
import { NodeTracerProvider } from '@opentelemetry/sdk-trace-node';
import { OpenTelemetry } from '@ai-sdk/otel';
import { generateText, registerTelemetry } from 'ai';
import { NeoMundiSpanProcessor } from 'otel-node-neomundi';

const neomundi = new NeoMundiSpanProcessor({ submit: false }); // no key, no socket
const provider = new NodeTracerProvider({ spanProcessors: [neomundi] });
neomundi.tracerProvider = provider;
registerTelemetry(new OpenTelemetry({ tracer: provider.getTracer('ai') }));

await neomundi.interaction(async (interaction) => {
  const result = await generateText({ model, prompt });
  interaction.declare({ tokenCount: result.usage.totalTokens });
});
console.log(neomundi.lastOutcome);
```

Two details of the current OpenTelemetry JS SDK (2.x) matter here:

- span processors are passed to the provider's constructor
  (`addSpanProcessor()` no longer exists), so build the processor first and
  point it at the provider afterwards;
- the global context manager and tracer provider can be registered **once
  per process**; a context manager (for example
  `AsyncLocalStorageContextManager`) must be active for `interaction()` to
  see the spans of the call.

## What gets measured, and what is refused

An interaction is measured only when the application delimits it with
`interaction()` **and declares** the token count the provider published. A
span's own count is never turned into a measurement by itself. Every run
yields an explicit outcome (`processor.lastOutcome`, or `onOutcome`):

| status | meaning |
|---|---|
| `submitted` | sent to `/v1/govern`; `requestId` is your correlation key |
| `skipped_sampling` | excluded by `sampleRate`; no socket |
| `not_submitted_local_only` | `submit: false`; everything checked locally |
| `not_submitted_no_token_count` | the provider published no usage |
| `not_submitted_ambiguous_spans` | several measurable GenAI spans in one interaction |
| `not_submitted_application_error` | the model call or your code failed |
| `not_submitted_transport_error` | the API was unreachable or refused |

No exception from the processor ever reaches your application; an exception
from **your** code inside `interaction()` is re-thrown unchanged.

## Cost

🔴 **Every submitted observation is a billed measurement.** There is no
trace-only route on the NeoMundi API.

- `sampleRate` (0.0–1.0, default 1.0) is deterministic in the trace id, so a
  sampled trace is reproducible.
- `submit: false` needs no key and opens no socket.
- With `submit: true`, pass `apiKey` and `baseUrl`. Read the key from the
  environment; it travels in a header and never appears in an outcome.

## Tests

```bash
npm test     # 8 offline tests + the example; no key, no network
```

See [LIMITATIONS.md](LIMITATIONS.md) before relying on it.

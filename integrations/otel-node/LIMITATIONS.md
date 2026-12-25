# Limitations — otel-node-neomundi

What this package does **not** do, measured rather than assumed (2026-12-25).

1. **E1 only.** Every test runs offline against `ai/test`'s
   `MockLanguageModelV4` and a stubbed `/v1/govern`. No observation has been
   submitted to production through this package, so the measurement version
   it produces has not been verified.
2. **Not on npm.** `published_on: none`. Install from source
   (`npm install && npm run build` in this directory).
3. **The caller declares the count.** The processor never reads
   `gen_ai.usage.*` from a span and submits it by itself: the application
   must call `interaction.declare({ tokenCount })` with the count the
   provider published. A provider that publishes none is refused.
4. **One measurable call per interaction.** Several measurable GenAI spans
   ending inside one `interaction()` are refused as
   `not_submitted_ambiguous_spans`. A multi-step `generateText()` (tools,
   `maxSteps`) is therefore expected to be refused; this case is **not yet
   tested**. Delimit one model call per interaction.
5. **`streamText()` is not tested.** Only `generateText()` was exercised.
6. **Context propagation is the application's job.** Without an active
   context manager, `interaction()` cannot see the spans of the call and
   reports `not_submitted_no_genai_span`.
7. **Tested on Node 24 in CI (Linux, macOS, Windows), Node 22 locally**, with
   `ai` 7.1.18, `@ai-sdk/otel` 1.0.x and `@opentelemetry/sdk-trace-*` 2.12.x.
   OpenTelemetry JS 1.x providers (with `addSpanProcessor()`) are allowed by
   the peer range but not tested.
8. **No server signal is surfaced.** The outcome carries the `requestId` and
   `measurementVersion`, not `governance.decision`.

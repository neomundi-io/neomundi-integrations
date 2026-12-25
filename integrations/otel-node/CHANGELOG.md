# Changelog — otel-node-neomundi

All notable changes to this package are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the package
follows [Semantic Versioning](https://semver.org/), independently of every
other integration in this repository.

## [0.1.0] — unreleased

### Added

- `NeoMundiSpanProcessor` with `interaction()` / `declare()`: the Node port
  of `otel-neomundi` (Python), same closed refusal vocabulary, deterministic
  trace-id sampling, and the `/v1/govern` wire contract of
  `n8n-nodes-neomundi`.
- Measurable-first span selection, so Vercel AI SDK's `invoke_agent` wrapper
  span around the `chat` span is not mistaken for an ambiguity.
- Eight offline tests against a real Vercel AI SDK `generateText()` call
  (measured, refused without usage, submitted against a stub, four API
  failures, sampling at zero).
- `examples/01_vercel_ai_sdk_no_key.mjs`, run by `npm test`.

Not published on npm.

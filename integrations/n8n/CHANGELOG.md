# Changelog

All notable changes to `n8n-nodes-neomundi`.

## 0.1.0 — 2026-12-01

First version. **Not published to npm**: publication is an outward,
irreversible act and has not been authorised.

### Added

- The `NeoMundi` node, one operation: *Measure Model Interaction*. It reads
  the usage block an upstream node already carries and submits one
  observation per measurable model call.
- The `NeoMundiApi` credential. Its connection test runs against
  `GET /v1/reports/snapshot?limit=1`, a route that creates **no**
  observation and consumes no quota — a credential test that billed a
  measurement would be a defect.
- `Submit` is **off by default**: with it off the node needs no credential,
  opens no socket and bills nothing, while still reporting whether each
  call was measurable.
- `Declared` mode, for a workflow whose provider count sits somewhere the
  shallow search does not read. Recorded as `caller_declared`, never as
  `provider_published`.
- Zero run-time dependencies, by n8n's community-node verification rules.
  The documented `POST /v1/govern` contract is spoken directly.

### The refusal set

Reused verbatim from `otel-neomundi`, `litellm-neomundi` and
`agent-framework-neomundi`. **No new vocabulary was invented** — n8n's
estimate case is `not_submitted_unverified_token_count`, which
`litellm-neomundi` already uses for a count the provider did not publish.

### Verified

- n8n **2.50.5**, `@n8n/ai-utilities` 2.50.5, `n8n-workflow` 3.4.1, Node
  24.22.1.
- 41 offline tests; n8n is not imported by the suite.
- A probe reading n8n's **shipped source** confirmed 11 claims, including
  the discriminator `isUsageReported = tokenUsage.completionTokens > 0`
  and a second tracer that writes a hardcoded zero-filled estimate.
- A workflow executed end to end in a clean n8n against a local Ollama
  model: provider `total_tokens` 37, read as `provider_published`, not
  submitted because Submit was off.
- **E2**: 4 observations submitted through this connector's own transport,
  4 re-read as persisted, `measurement_version 3.5.0`, 0.12 CHF.

### Known limits at this version

- An AI Agent node's model call cannot be measured (n8n#26302, closed as
  not planned).
- Latency is a workflow-level bracket including n8n's overhead.
- n8n's credential plumbing is not exercised by the E2 proof.
- The four observations carry **no RGC contract** (`EVPACK-040`).

See [LIMITATIONS.md](LIMITATIONS.md).

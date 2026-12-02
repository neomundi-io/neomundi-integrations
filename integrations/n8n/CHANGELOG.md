# Changelog

All notable changes to `n8n-nodes-neomundi`.

## 0.1.0 — 2026-12-01

First version. 🔴 **Publication to npm is DEFERRED** — authorised on
2026-12-01, fully tooled, and deliberately not run: it needs an npm account,
a trusted-publisher registration, and a GitHub `npm` environment with a
**human** reviewer. The development work on this connector is **closed** at
this version; publication resumes from the runbook without reopening it.

Publication is gated behind `release-npm.yml`: manual dispatch from `main`, a reviewed tag,
a typed confirmation, an approval on the `npm` environment, and a
trusted-publisher registration on npm. 🔴 **Publication, submission for
verification, and n8n's approval are three separate milestones** — see
`LIMITATIONS.md §10`.

### Changed by n8n's own scanner, before publishing

`npx @n8n/scan-community-package .` refused three things, and all three were
fixed rather than argued with:

- **`globalThis` is forbidden.** The transport references `fetch` directly.
- **`setTimeout`/`clearTimeout` are forbidden**, with a pointer to `sleep` /
  `sleepWithAbort` from `n8n-workflow` — which this layer cannot import,
  because it must stay dependency-free and testable without the host. The
  timeout is now `AbortSignal.timeout`, which needs neither and leaks no
  timer handle. A 42nd test pins that an `AbortSignal` reaches `fetch`, so a
  refactor back to a timer pair fails in CI rather than at publication.
- **the licence must be MIT.** This directory is now MIT, and it is the only
  one in the repository that is; see `NOTICE`. An `author` with a name and
  an email was added, which the scanner also requires.

🟢 The scanner now reports *passed the security checks that run before
publishing*. ⚠ It says itself that provenance and attested-source checks run
**after** publication.

🔴 **The E2 proof was re-taken in full** on the corrected transport: the
first run attested code that no longer ships. 4 observations, 4 re-read as
persisted, another 0.12 CHF. The superseded proof is kept under
`evidence/` — evidence outlives the code it attests.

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
- 42 offline tests; n8n is not imported by the suite.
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

## Unreleased — L3, 2026-12-02

### The signal the node received and threw away is now returned

🔴 Measured on 2026-12-02 across all ten integrations of this library: **not
one of them handed the server's governance signal back to its host.** This
connector went furthest — `submitObservation` already PARSED
`governance.decision` and `measurement.status`, and `measureOne` dropped
both. A workflow therefore learned THAT something was measured and never WHAT
was measured, so it could not branch on anything.

⚠ A name collision probably fed the defect: the local `decision` variable is
the result of `decide()` — the *token-count* eligibility. The governance
decision is `res.signal.governance.decision`. Sixteen occurrences of
`decision` in the node file, and none of them was the right one.

**Added**

- `Outcome.signal` — additive, and absent on every refusal. Four levels under
  four names: `measurement`, `governance`, `advisory` (always `null` on this
  route, stated rather than omitted), `enforcement` (`applied` typed as the
  literal `false`, so a future change that tried to set it true would not
  compile), plus `measurementContext`.
- `Measurement Context ID` under *Additional Fields* — written into
  `metadata.measurement_context_id`, which the API already honours. 🔴 No new
  route, no new server field, and the author's other metadata keys survive
  untouched.
- `examples/02_two_arms_signal_feedback.json` — arm A observes, arm B routes
  on the signal. The `IF` node **is** the policy, and it lives on the client
  side.
- `signals_surfaced` in `INTEGRATION.yaml` — a library-wide declaration with
  a closed domain taken from `govern-rest-1.0`. n8n is the first of the ten to
  carry a non-empty value; the conformance checker now names who surfaces
  nothing, and blocks nobody for it.

**Changed**

- `FetchLike` gained an **optional** `headers`. The measurement context is
  not in the body: the API echoes it in `X-Measurement-Context`, and it
  **normalises** what it receives. Echoing the caller's own input back as the
  lane would be a name and its quantity divorcing, so the header is the only
  authority and an absence is reported as `source: 'unavailable'` — never
  substituted. Optional, so a test double written before this field keeps
  compiling and keeps meaning what it meant.

**Not changed**

🟢 No policy is imposed: no `shouldStop`, no threshold, no severity ranking.
A test pins the five slots and refuses any field named after an action.
🟢 Every pre-existing field keeps its name, type and meaning. 42 of 42
existing cases pass unchanged; the suite is now **56 of 56**.

**Residual limits** — `LIMITATIONS.md §13` and `§14`: the single
pass-through line inside `measureOne` is not driven by any test, and
comparing the two arms is work for the consuming system, not for NeoMundi.

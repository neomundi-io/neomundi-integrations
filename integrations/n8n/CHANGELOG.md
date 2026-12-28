# Changelog

All notable changes to `n8n-nodes-neomundi`.

## Unreleased

### Consolidation — this directory is a declared MIRROR

🔴 **The canonical source is `neomundi-io/n8n-nodes-neomundi`, not this
directory.** npm serves the published version from that repository, with a
SLSA provenance attestation naming it, and trusted publishing is registered
there.

Measured on 2026-12-28, and it is why the declaration became necessary: the
catalogue declared **0.1.0** while npm served **0.1.1** as `latest`, and two
test files of the canonical repository were absent here. A reader installed
one version and read the entry for another.

- `mirror_of` declared in `INTEGRATION.yaml`: the canonical repository, why it
  is canonical, the single path translation (`core/` -> `src/core/`) and the
  exact files compared.
- Version aligned on what npm serves: **0.1.1**.
- `test/node_measurement_380.test.ts` ported from the canonical repository,
  with its import paths adapted to this layout. **142 offline tests**, all
  green.
- 🔴 `test/layout.test.ts` is **deliberately not ported**: it asserts
  `repository.directory === undefined` and sources at the repository *root*.
  It would be false in a mirror, and porting it would have added a test that
  lies.
- 🔴 **This repository is no longer a publisher.** Two repositories were wired
  to publish the same npm name, which is exactly what produces a version
  drift. `release-npm.yml` now refuses, names the canonical publisher, and
  stays readable and reversible.
- 🟢 New control `tools/check_mirror.py`, wired into CI: it refuses a declared
  version that the index does not serve, and any compared file that has
  diverged. Both branches were exercised before wiring — the control refuses
  with exit code 1 on each, and accepts the aligned state.
- `LIMITATIONS.md` §20: the five things NeoMundi structurally refuses, with
  where each refusal is written, and what each means for an n8n workflow.
  🔴 Including: a signed receipt is not proof that the mission succeeded.


### Package and local trial

- Check the NeoMundi API credential with a read-only Govern request.
  The reports endpoint on the hosted platform requires a portal session.
- Ship the declared JavaScript entry, type declarations, node icon and limits.
- Allow local checks with no saved credential. A submission or generation
  still requires a credential before the first request.
- Exercise the installed tarball offline with synthetic usage, an estimate,
  an agent response missing usage and a simulated submission.
- Document installation, first use and the separate signed-contract step.

### Enterprise demo — one control, one dossier (2026-12-08, mission #289)

- `DEMO.md` / `DEMO_FR.md`: a five-minute demo of ONE control -- *did this
  token count come from the provider or from n8n's estimate?* -- executed in
  a self-hosted n8n 2.50.5 with a local model, synthetic data, no key, CHF 0.00.
- `examples/06_demo_entreprise_provenance_decompte.json` and the dossier
  `evidence/demo_entreprise_20261208/` (raw n8n execution, provenance,
  `verify_dossier.py`, `replay.sh` run verbatim).
- 🟢 A `tokenUsageEstimate` written by n8n itself (Ollama Chat Model
  sub-node): 32 / 35 / 33, refused as `not_submitted_unverified_token_count`.
  The E2 phase built that shape by hand (`qualify.mjs`); no earlier file in
  `evidence/` carries one captured from an n8n execution.
- ⚠ Install line fixed in both READMEs: `npm install <tgz>` FAILS in the
  official n8n 2.50.5 image (npm installs the `n8n-workflow` peer, gyp
  error); `--legacy-peer-deps --ignore-scripts` is what was executed.
- ⚠ Offline test count aligned on what `npm test` reports today: **137**
  (manifest and README_FR said 42, README said 95).
- ⚠ Found, not fixed: Ollama's native `/api/chat` publishes
  `prompt_eval_count` / `eval_count`; the node does not read those names and
  refuses with `not_submitted_no_token_count`. Safe, but a coverage gap.


### Added — `Observe Governed Generation`, experimental

A second operation that **runs** a generation through NeoMundi and reads its
intra-generation signals as they arrive, instead of measuring a call the
workflow already made. 🔴 It bills **twice** — your model provider for the
generation, NeoMundi for the measurement — so **Run Generation** is **off by
default**, and in that state no socket opens and nothing is billed.

- `src/core/stream.ts` — the stream consumer. Closed `stopWhen` domain
  (`never` · `coverage` · `freshness` · `stability` · `decision` ·
  `any_signal`), named endings, per-signal reception latency, injectable
  transport and clock seams.
- `src/core/shape.ts` — the reading guards, now **shared** with `submit.ts`
  so the same content defect is refused the same way on both routes. The field
  **maps** stay separate, on purpose: the server publishes two different
  layouts and a single mapper would have to guess which one it is reading.
- `RuntimeSignal` in `src/core/outcome.ts` — a type distinct from
  `SurfacedSignal`. The compiler refused the first version, which reused one
  type for both surfaces, and it was right: the closing aggregate and the
  provisional window value are **not the same scale**, and one type would have
  let a workflow compare them.
- An optional **Provider API Key** on the existing credential rather than a
  second credential type: an existing credential sees it empty, the `measure`
  operation never reads it, and a workflow from before is untouched.
- `examples/03_intra_generation_two_arms.json` — two reproducible arms,
  isolated by `measurementContextId`, with `run: false` so the whole wiring is
  verifiable before anything is paid.

### Added — guards

- `tools/check_conformance.py` now verifies each shipped workflow is actually
  **importable**: structure keys, **unique** node names, and every connection
  **resolved**. The previous check only verified a `.json` existed, so a
  workflow naming an absent node passed here and failed at import — the worst
  place to find a packaging defect, because it reads as a product defect.
- A node-level test file. The repo's convention is to test the pure core and
  keep the node thin, and it is a good convention — but this operation put
  decisions **in** the node (the switch, the out-of-domain refusal, the missing
  key, the output shape). `fetch` is replaced in that file so "no socket opens"
  is a counted fact rather than a sentence.

### Measured

Against the real `govern-v3` router served by uvicorn on a real socket, with
the node's real compiled consumer (2026-12-03):

| | |
| --- | --- |
| First signal | **16–21 ms** into the stream, with **62–77 ms** still to come |
| `any_signal` arm | closes at **20 of 241** fragments — 8 % of the generation |
| Buffering | **none** — a buffered host could not deliver before the end |
| `requestId` join | signal ≡ `done` on **every** complete turn |
| Signalling **off** | 0 signals, **same 241 fragments**, `done` 5/5, observation persisted 5/5 |
| `enforcement.applied` | `false` on every signal of every turn; `advisory` always `null` |

Full relevé: `evidence/l5_releve_20261203_reception_reelle.json`. Its bounds
are stated in LIMITATIONS §18 — the model provider and the evaluators are
deterministic doubles, and n8n itself is not in the loop.

🟢 **And n8n IS now in the loop.** Five tests in a real instance
(`docker.n8n.io/n8nio/n8n:latest`, package installed as a custom extension),
against real paid providers and the real local evaluators — including a real
`IF` node routing on a signal's own content. LIMITATIONS §20 carries the
table and its one caveat.

### Fixed

- 🔴 **`Observe Governed Generation` could not obtain its credential at all.**
  The operation shipped unusable in a real n8n instance: the credential was
  gated on `submit`, a parameter the new operation does not carry, so n8n
  refused it with `Credentials not found`. Declaring the credential twice does
  **not** fix it — n8n resolves the description with `.find()` on the name and
  never evaluates a second entry. One entry, gated on the operation, does.
  Measured in a real instance, not inferred; see LIMITATIONS §19.
- An `enforcement.applied: true` arriving **from the network** no longer
  reaches the workflow: the node rebuilds that block rather than copying it.
  Same for `advisory`. A future, altered or impersonated server cannot take
  the authority over action away from the consumer.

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

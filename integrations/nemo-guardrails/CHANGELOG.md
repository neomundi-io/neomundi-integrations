# Changelog — `nemoguardrails-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-26

First version. Not published to PyPI.

### Added

- `NeMoGuardrailsRecorder` — the attachment point. Reads the
  `GenerationLog` a guarded turn already produced and turns the
  application's own generation into at most one NeoMundi observation.
  `submit=False` by default: no key, no socket, no cost.
- `extract()` — a pure reader over `GenerationLog`, structural (by
  attribute) so it imports nothing from `nemoguardrails` and survives
  fields the host adds later.
- `GuardedInteraction` / `RailVerdict` / `Outcome` — read models that
  keep a *policy decision* and a *behavioural measurement* in separate
  objects.
- `RECOMMENDED_LOG_OPTIONS` — the two log sections the connector reads,
  and deliberately not the two it does not need.
- Five named refusals, each with its own test: a rail blocked the turn so
  nothing was generated; the provider reported no token count; the log
  was not requested; sampling excluded the turn; the API failed and the
  host was untouched.
- `docs/NATIVE_CAPABILITIES.md` — what NeMo Guardrails 0.25.0 exposes,
  established by execution against a real model.
- `docs/EXPERIMENT_PROTOCOL.md` — the pre-registered protocol for
  campaign `nemo-injection-4cond-v1`.
- `experiments/nemo-injection-4cond-v1/` — the frozen corpus, the runner
  and the raw hash-chained results.
- 49 offline tests, replaying three real captured logs, with a dedicated
  test asserting that no socket is ever opened and one that reads the
  syntax tree to assert the host is never imported.

### Verified

- `nemoguardrails` 0.25.0, under **both** engines: `IORails` (the 0.25
  default, via `Guardrails(...)`) and the deprecated `LLMRails`. Both
  return the same `GenerationResponse.log` shape.
- `llama3.2:3b` served by a local Ollama, 2026-12-26.
- `neomundi` SDK 2.3.1.

### Known limitations at this version

- Evidence level **E1**: no observation has ever been submitted. See
  `LIMITATIONS.md` §1 for the blocker, recorded rather than worked around.
- Tool rails, streaming and multi-turn state are out of scope
  (`LIMITATIONS.md` §8).

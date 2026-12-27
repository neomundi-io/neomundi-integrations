# Changelog — `nemoguardrails-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-26

First version. Not published to PyPI.

### Evidence raised to E2, same day

After a written GO unblocked the service-verification account: four real
guarded turns, three submitted and **3/3 re-read as persisted** under
`measurement_version` 3.8.0, 0.09 CHF. Proof:
`evidence/e2_qualification_20261226T225515Z.json`.

🟢 **The probe exercises both paths deliberately.** The fourth turn was
blocked by the rail and submitted **nothing**, returning
`blocked_by_rail_nothing_generated`. A connector whose defining behaviour
is "a blocked turn is refused, nothing invented" has to prove that against
the real API, not only offline. The record that submitted nothing is the
proof, not a gap in it.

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

- Evidence level **E2**, on four turns, one rails configuration and one
  model. Nothing is established about volume, concurrency or another
  rail; E3 would need an independent reproduction, and nobody has done
  one (`LIMITATIONS.md` §1).
- The 320-turn campaign was measured by the **local** engine and is a
  separate series from the E2 proof (`LIMITATIONS.md` §2).
- Tool rails, streaming and multi-turn state are out of scope
  (`LIMITATIONS.md` §8).

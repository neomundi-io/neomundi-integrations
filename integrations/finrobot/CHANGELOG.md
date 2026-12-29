# Changelog

All notable changes to `finrobot-neomundi`. SemVer, independent of every
other integration in this library.

## [0.1.0] - 2026-12-29

First release.

### Added

- `FinRobotRecorder` — owns the NeoMundi client, the deterministic
  sampling rule and the outcome log. `submit=False` needs no key, opens
  no socket and bills nothing.
- `MeasuredModel` — a `pydantic_ai.models.wrapper.WrapperModel` that
  measures each `request()` and passes `request_stream()` through
  unmeasured.
- `measured_settings(settings, recorder)` — binds the recorder to
  FinRobot V2 by wrapping `FinRobotSettings.create_model`, the single
  seam every V2 workflow passes through. FinRobot itself is not patched
  and not imported.
- `recorder.step(name)` — labels the model requests of a workflow step.
- Nine named outcomes, one per request, never silent.
- `qualify.py` — the E2 probe driven by `tools/qualify_e2.py`.
- `observation/` — the bounded narration-fidelity observation of
  `docs/EXPERIMENT_PROTOCOL.md`, its deterministic checker, its
  re-scorer, the retrieval diagnosis, and the reuse probe that tested
  `otel-neomundi` against FinRobot first.
- 78 offline tests (74 plus 4 that skip without a FinRobot V2 checkout).

### Evidence

- **E2 on 2026-12-29.** Three real model calls by the genuine upstream
  `run_qa` over a local Ollama, 3/3 re-read from the API as persisted,
  `measurement_version 3.8.0`, 0.09 CHF.
- Ten further observations across the two arms of the bounded
  observation, 10/10 re-read as persisted, 0.30 CHF.

### Measured, and recorded because it is easy to get wrong

- `ModelRequest.instructions` is a **field**, not a part: a reader that
  walked only `parts` would drop FinRobot's system prompt from the
  measured interaction. Fixed before the first real run.
- `RequestUsage.cost` exists on pydantic-ai 2.85.0 and is a **local
  price estimate**. `cost=None` is always submitted.
- pydantic-ai 2.85.0 performs a **daily version check over the network**
  on import; the suite disables it so it stays offline.
- On the OpenAI chat route, pydantic-ai rejects a `usage` block missing
  any of `prompt_tokens` / `completion_tokens` / `total_tokens` before
  this package sees it.
- `otel-neomundi`'s `pydantic-ai` compatibility returns
  `not_submitted_ambiguous_spans` on pydantic-ai 2.85.0, including on
  its own published recipe. Reported, not changed here.

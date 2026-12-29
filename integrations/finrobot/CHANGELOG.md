# Changelog

All notable changes to `finrobot-neomundi`. SemVer, independent of every
other integration in this library.

## Unreleased — observation scoring 5.0.0

- Remove the two-lemma reservation fallback. Preserve lexical diagnostics
  separately from supported explicit status evidence; abstain on ambiguous
  scope instead of reporting preservation as verified.
- Separate sentence co-occurrence from supported scope in runner summaries.
- Preserve historical rescoring with versioned, exclusive output files.
- Add offline paired rescoring and scope regressions. See
  [scope consolidation](docs/RESERVATION_SCOPE.md) for diagnostic results
  and limitations. The general NeoMundi governance engine is unchanged.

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
- 94 offline tests (90 plus 4 that skip without a FinRobot V2 checkout),
  run on **both** supported `pydantic-ai` bounds: 1.107.12 and 2.85.0.

### Evidence

- **E2 on 2026-12-29.** Three real model calls by the genuine upstream
  `run_qa` over a local Ollama, 3/3 re-read from the API as persisted,
  `measurement_version 3.8.0`, 0.09 CHF.
- Ten further observations across the two arms of the bounded
  observation, 10/10 re-read as persisted, 0.30 CHF.
- **Consolidation** on `llama3.2:3b`: the same five items, three
  repetitions, 15 answers, 15/15 re-read as persisted, 0.45 CHF. Zero
  fabricated figures; the reservation dropped on **four of the five
  items**, 5 of the 9 draws where the rule binds.
  `docs/CONSOLIDATION_RESULTS.md`.
- **Bounded run on `gpt-4o-mini-2024-07-18`**, the model the campaign
  arms target: 15 answers, 15/15 re-read as persisted, 0.45 CHF. Zero
  fabricated figures, and the reservation dropped on **two items** —
  FIN-003 on 3 of 3 draws and FIN-005 on 1 of 3 — carried on the other
  10 draws where the rule binds. ⚠ An earlier line here called that
  **deterministic**; three draws with no seed and no temperature pinned
  cannot establish determinism. `docs/GPT4OMINI_RESULTS.md`.
- **43 observations in total, 43/43 re-read as persisted; 1.20 CHF
  recorded.** ⚠ Two corrections to this line, both mine. It first said
  30 / 0.99 CHF -- a mis-addition, corrected by re-reading every
  `request_id`. It then said **1.29 CHF**, which was a *derivation*
  presented as a record: the E2 qualification file carries
  `cost_chf: null` for its 3 observations, and I multiplied all 43 by the
  0.030 unit price the other files show. The recorded total is **1.20 CHF
  across 40 observations**, with 3 billed observations whose cost no file
  states.

### Corrected on the day it was introduced

- 🔴 **The host library's version was not recorded, and a downgrade went
  unnoticed.** This package's own `pydantic-ai>=1.70.0,<2` pin downgraded
  2.85.0 to 1.107.12 mid-session; the evidence files recorded `neomundi`
  and `python` but not `pydantic_ai`, so an E2 qualification and two
  observation runs were made on a host version the manifest misstated.
  The pin is now `<3`, both bounds are exercised, and every result file
  records `pydantic_ai.__version__`. `LIMITATIONS.md` §10.
- 🔴 **"No campaign has been launched" was false.** One ran on OVH on
  2026-12-16: 45 inference requests, 15 arm-C measurements. The pull
  request body that said otherwise predated the commit that recorded it
  by 27 minutes. `docs/OBSERVATION_RESULTS.md`, final section.
  🔴 **Those 15 used the old `fixed_chunks` serialisation** — 0 of 2
  figure-bearing chunks retrieved on all five items — so they recorded
  refusals, not narration fidelity. Their **inputs** were verified from
  committed code; their **content was never re-read**, and it lives in
  Station's `var/` on the OVH host. They are not comparable with anything
  measured since.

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

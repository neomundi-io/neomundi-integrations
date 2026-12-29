<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# FinRobot × NeoMundi

> 🟢 **New here? Start with [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).**

**Measure every model call a FinRobot V2 financial workflow makes — the provider's own token count, the latency of that call, and the prompt FinRobot actually composed — by wrapping one object it already builds.**

**[Quickstart](#quickstart)** · **[What it refuses to do](#what-it-refuses-to-do)** · **[Why a package and not reuse](#why-a-package-and-not-reuse)** · **[Limitations](LIMITATIONS.md)** · **[Cost](#what-it-costs)**

</div>

---

> **Evidence level: E2 — measured against production.** Three real
> model calls made by the genuine upstream `run_qa` over a local Ollama
> on 2026-12-29, each observation re-read from the API as persisted,
> served `measurement_version 3.8.0`, 0.09 CHF, on **pydantic-ai
> 1.107.12** ([why that is stated, and was briefly stated wrong](LIMITATIONS.md#10-the-hosts-version-was-not-recorded-and-a-downgrade-went-unnoticed)).
> Two further phases were refused on real runs and billed nothing. See
> [LIMITATIONS §11](LIMITATIONS.md#11-evidence-level-e2--and-what-e2-does-not-say)
> for what E2 does **not** say.

## What this is

FinRobot V2 builds every workflow the same way:

```python
agent: Agent[None, str] = Agent(settings.create_model(), instructions=_QA_SYSTEM_PROMPT)
llm_result = await agent.run(prompt)
return llm_result.output  # <- a str. The usage is dropped here.
```

`settings.create_model()` is the single seam every V2 workflow passes
through, and the **last** place where the provider's `usage` is still in
scope. `measured_settings` wraps that one method; FinRobot is not
patched, not forked, and not imported by this package.

## What it is not

- **Not an accounting check.** It measures the interaction, not whether a narrated figure is the right figure ([LIMITATIONS §1](LIMITATIONS.md#1-it-does-not-check-that-a-narrated-figure-is-the-right-figure)).
- **Not a replacement for FinRobot's own audits.** V2 already ships deterministic computation, BM25 retrieval, six narrative audit operators and JSONL transcripts. All of them stay.
- **Not an instrumentation.** It installs no tracer and no exporter; pydantic-ai's own instrumentation is untouched.
- **Not a tracer, evaluator or truth checker.** Every submission is a billed measurement; NeoMundi verifies integrity and authenticity, not whether an answer was true.

## Install

⚠ **Not published.** The package is built and exercised from this
repository; there is no `pip install finrobot-neomundi` that would
work today, so this page does not print one you could copy.

From a clone: `pip install -e integrations/finrobot`.

Python ≥ 3.11. Depends on `pydantic-ai>=1.70.0,<3` and
`neomundi>=2.1.0,<3.0`.

🔴 **`finrobot` is deliberately NOT a dependency.** The name on PyPI is
V0, the AutoGen teaching package; V2 Desktop publishes no wheel
([LIMITATIONS §3](LIMITATIONS.md#3-finrobot-is-not-a-dependency-and-cannot-be)).
To run anything against the real host you need a checkout, plus
`aiosqlite` and `tzdata`.

## Quickstart

⚠ **A wiring sketch.** It assumes a FinRobot V2 checkout, a data layer
and a real key. **The block that runs on a bare install is just below.**

```python
from finrobot_neomundi import FinRobotRecorder, measured_settings
from finrobot.engine.analysis.qa import run_qa

recorder = FinRobotRecorder(api_key=..., base_url="https://api.neomundi.io", run_id="fin-001")

with recorder.step("qa:FIN-001"):
    answer = await run_qa(data_layer, measured_settings(settings, recorder), "FINCO", question)

print(recorder.last_outcome.status, recorder.last_outcome.request_id)
```

### Runnable with no key, no provider, no network, no FinRobot

🟢 **Needs only the package's own dependencies.** The provider is a
scripted OpenAI-compatible body over `httpx.MockTransport`.

```bash
python examples/01_five_minutes_no_key.py
```

It prints one measured call and one refusal, and bills nothing.

## What you get per call

One `Outcome` per model request, never silent:

| field | what it is |
|---|---|
| `status` | one of nine, listed in `finrobot_neomundi.OUTCOMES` |
| `token_count` | `input_tokens + output_tokens` **as the provider published them** |
| `token_source` | `pydantic_ai_request_usage` — never a local tokenizer |
| `latency_ms` | FinRobot's call to the provider, not the measurement |
| `model_requested` / `model_served` | what was asked for, and what the provider says served it |
| `step` / `sequence` / `run_id` | your correlation key: `(run_id, sequence) -> request_id` |
| `request_id` | set under `submitted` and nowhere else |
| `measurement_version` | and whether the SDK lists it as verified |

## What it refuses to do

- The provider published no usable count — **nothing is submitted and nothing is estimated**. A zero half is read as *absent*, never as a measured zero.
- The wrapped model fabricates its own replies (`TestModel`, `FunctionModel`) — its usage is computed in-process.
- The request is streamed — passed through untouched, never measured.
- FinRobot's own call failed — no complete interaction, and **the exception reaches your application unchanged**.
- The measurement API is unreachable — reported, and your run is untouched.
- Sampling excluded the call — no socket, no bill.
- pydantic-ai's locally computed `usage.cost` is **never** submitted.

## Why a package and not reuse

🔴 **Reuse was tried first, and the probe is in the repository.**
`observation/reuse_probe.py` drives the genuine upstream `run_qa`
through both candidates and writes
`evidence/reuse_probe_20261229T094339Z.json`:

| candidate | result on `run_qa` |
|---|---|
| `otel-neomundi` 0.2.0 + pydantic-ai's own instrumentation | `not_submitted_ambiguous_spans` |
| `finrobot-neomundi` | measured — 547 tokens, read from the provider body |

The structural reason is one line long: **`run_qa` returns a `str`**, so
the application has no `RunResult` and no `usage()` to declare — and the
OTel path requires the application to declare the count, by design. The
full analysis, including a side finding about the `otel` integration's
own pydantic-ai recipe on 2.85.0, is in
[LIMITATIONS §2](LIMITATIONS.md#2-reuse-was-tested-first-and-the-reason-it-failed-is-specific).

## What it costs

🔴 **Every submitted observation is a billed measurement. There is no
trace-only route on the NeoMundi API.**

| | |
|---|---|
| per observation | 0.030 CHF |
| one `run_qa` call | one observation |
| a multi-step pipeline | one per model call it makes |
| `submit=False` | 0.000 CHF, no key, no socket |
| `sample_rate=0.0` | 0.000 CHF, no socket |

`sample_rate` is **deterministic in `(run_id, sequence)`**, so a sampled
run replays identically instead of being a coin flip nobody can
reproduce. Full arithmetic in [VALUE.md](VALUE.md#the-arithmetic-stated-plainly).

## The bounded observation

`docs/EXPERIMENT_PROTOCOL.md` is a protocol written **before** the run:
five frozen questions on a synthetic financial note, scored on figures,
periods and reservations by a deterministic checker against an
independent reference, with the NeoMundi measurement recorded beside —
and explicitly **not** claimed to predict — the fidelity verdict.

**It ran, twice, and
[`docs/OBSERVATION_RESULTS.md`](docs/OBSERVATION_RESULTS.md) keeps both:**

* 🔴 **Arm 1 is a negative result, and it is kept as the control.** On the
  serialisation the prepared campaign uses, BM25 retrieved **0 of 2**
  figure-bearing chunks on every item. The model was never shown a
  number, and the fidelity question was **vacuous**.
* 🔴 **Arm 2 found the defect the experiment was built for.** With the
  same figures serialised as sentences: no fabricated figure in any
  answer, every period attribution correct — and **one answer of five
  quoted the 2025 figure, computed the growth correctly, and dropped the
  note's "provisional, unaudited" reservation**, with that caveat ranked
  **first** among the chunks it was shown. FinRobot's own
  `narrative_numeric_grounding` passes that answer: it is full of digits.
* ⚠ **The instrument was wrong four times before it was right**, each
  time counting numbers FinRobot itself injects into the prompt
  (citation markers, BM25 relevance scores). Every correction is in the
  source with its reason, locked by regression tests, and applied by
  re-scoring the **same stored answers** — no model re-run, nothing
  re-billed.

Reproduce it:

```bash
FINROBOT_DESKTOP=/path/to/FinRobot/finrobot_desktop \
  python observation/run_observation.py \
    --authorised-by "<who approved this>" --budget-chf 0.30 --dry-run
```

`--dry-run` drives the real model and the real workflow and submits
nothing.

## Tests

94 offline tests, no key, no socket, no cost — run on **both** supported `pydantic-ai` bounds, 1.107.12 and 2.85.0:

```bash
cd integrations/finrobot && pytest -q
```

Four of them exercise the genuine upstream `run_qa` and **skip** unless
`FINROBOT_DESKTOP` points at a V2 checkout — they say they skipped
rather than pass on a double.

## Documents

| | |
|---|---|
| [`LIMITATIONS.md`](LIMITATIONS.md) | twelve measured limits. 🔴 **§10 first**: the host's version was not recorded, and a downgrade went unnoticed |
| [`VALUE.md`](VALUE.md) | what FinRobot keeps, what this adds, and the cost arithmetic |
| [`docs/NATIVE_CAPABILITIES.md`](docs/NATIVE_CAPABILITIES.md) | what V2 already does, with source references |
| [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) | the bounded observation, written before the run |
| [`docs/CONSOLIDATION_RESULTS.md`](docs/CONSOLIDATION_RESULTS.md) | the same five items, three times: the fifteen answers |
| [`docs/GPT4OMINI_RESULTS.md`](docs/GPT4OMINI_RESULTS.md) | the same five items on `gpt-4o-mini`, three times: the reservation is dropped on **two items**, FIN-003 on every draw |
| [`docs/QUALIFICATION.md`](docs/QUALIFICATION.md) | 🟢 **the qualification dossier**: 19 acquis, each with protocol, evidence and limits, and the scope they do **not** cover |
| [`docs/TEST_BENCH.md`](docs/TEST_BENCH.md) | 🔁 **the permanent test bench**: four modes of reuse, what each isolates, and the rule that keeps a change of the instrument from reading as a change of the observed system |
| [`docs/READINESS_14J.md`](docs/READINESS_14J.md) | 🟠 **READY WITH RESERVATIONS** for a 14-day campaign: two blocking reserves named, with a workaround that needs no development |
| [`docs/CAMPAIGN_RESULTS_20261229_V5.md`](docs/CAMPAIGN_RESULTS_20261229_V5.md) | the bounded campaign under scoring 5.0.0: no answer earns `OK`, and VAR-C holds |
| [`docs/REPLICATION_PROTOCOL.md`](docs/REPLICATION_PROTOCOL.md) · [`docs/REPLICATION_RESULTS.md`](docs/REPLICATION_RESULTS.md) | 🔴 **the controlled replication**: documentary context byte-identical across variants, parameters pinned. The 2×2 survives on `gpt-4o-mini`; a pinned seed is shown **not** to be determinism |
| [`docs/VARIANTS_CAMPAIGN_RESULTS.md`](docs/VARIANTS_CAMPAIGN_RESULTS.md) | 🔴 **the campaign, executed**: 4 variants x 5 repetitions x 2 models, 40/40 persisted. Both single-factor hypotheses refuted; only the **conjunction** loses the reservation |
| [`docs/RESCORING_2026-12-29.md`](docs/RESCORING_2026-12-29.md) | 🔴 the eighth correction to the instrument, and the 40 stored answers re-scored under it — **no model call, nothing billed** |
| [`docs/STATION_LAUNCH_RECOMMENDATION.md`](docs/STATION_LAUNCH_RECOMMENDATION.md) | 🟢 **LANCER sous quatre conditions** — not the campaign as specified |
| [`evidence/`](evidence/) | the E2 proof, the reuse probe, the observation and consolidation results |

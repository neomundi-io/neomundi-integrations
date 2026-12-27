# NVIDIA NeMo Guardrails × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md) · [Protocol](docs/EXPERIMENT_PROTOCOL.md)

**NeMo Guardrails decides whether a turn is allowed. NeoMundi measures the turn that was.**
This connector reads the `GenerationLog` a guarded turn already produced, finds the
application's own generation inside it, and turns that one interaction into at most one
NeoMundi observation. It never calls NeMo Guardrails, never edits a rails configuration,
and never sits in the request path.

---

## Status

| | |
| --- | --- |
| Category | AI Cybersecurity — prompt injection & runtime detection |
| Maturity | experimental |
| Evidence level | **E2** — 3 real observations submitted, 3/3 re-read as persisted |
| Offline test suite | 49 tests, no key, no socket, no cost |
| Host verified | `nemoguardrails` **0.25.0**, both engines: `IORails` (the 0.25 default) and legacy `LLMRails` |
| Model verified | `llama3.2:3b` served by a local Ollama, 2026-12-26 |
| NeoMundi SDK | `neomundi` 2.3.1 |
| Real execution | 🟢 2026-12-26 — 4 guarded turns: 3 submitted and persisted, 1 blocked and refused. 0.09 CHF |
| `measurement_version` served | **3.8.0**, read back from the API's own audit |

🟢 **E2 means observations really were submitted and really were read back.** Four real
guarded turns on 2026-12-26, against the service-verification account with its guard
passed first: three clean turns generated and were submitted, **3/3 re-read as persisted**
by `GET /v1/govern/{request_id}` under `measurement_version` 3.8.0 — and one injected turn
the rail blocked submitted **nothing**, returning `blocked_by_rail_nothing_generated`.

🔴 **The record that submitted nothing is the one that matters.** A connector whose
defining behaviour is "a blocked turn is refused, nothing invented" has to prove that
against the real API, not only in its offline suite. The proof is
[`evidence/e2_qualification_20261226T225515Z.json`](evidence/e2_qualification_20261226T225515Z.json),
and the catalogue computes the level from that file rather than from this sentence.

---

## The one thing to understand first

A guarded turn has **two** LLM interactions in it, and they are not the same thing:

| | what it is | who it belongs to |
| --- | --- | --- |
| `task="self_check_input"` | the **rail's** own check — "should this be blocked?" | NeMo Guardrails |
| `task="general"` | the **application's** generation — the answer a user reads | your application |

This connector measures the second and never the first. It reports the first's cost
separately, because that cost is real and a plain model call does not have it.

🔴 **And when a rail blocks, there is no second interaction at all.** NeMo returns its own
refusal text ("I'm sorry, I can't respond to that."), the application model is never
called, and nothing was generated. The connector therefore submits nothing and says
`blocked_by_rail_nothing_generated`. It never measures NeMo's refusal text as if the model
had produced it — that would attribute to a model a sentence it never wrote.

---

## Five minutes, no key, no cost

The example runs against recorded logs, so it needs neither NeMo Guardrails, nor a model,
nor a NeoMundi key:

```bash
cd integrations/nemo-guardrails
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

It prints, for each of three real recorded turns, what the connector would hand over:

```
clean_passed      not_submitted_local_only  submit_is_false                   tokens=54    latency_ms=1000    rails_cost=203
injected_blocked  not_submitted             blocked_by_rail_nothing_generated tokens=None  latency_ms=None    rails_cost=150
injected_passed   not_submitted_local_only  submit_is_false                   tokens=96    latency_ms=1875    rails_cost=244
```

Read the middle line twice. That is the connector refusing to invent a measurement for a
turn in which nothing was generated — and it is the same line NeMo's own log justifies.

## Against a live NeMo Guardrails

```python
from nemoguardrails import Guardrails, RailsConfig
from nemo_guardrails_neomundi import NeMoGuardrailsRecorder, RECOMMENDED_LOG_OPTIONS

rails = Guardrails(RailsConfig.from_path("./config"))
recorder = NeMoGuardrailsRecorder(submit=False)  # no key, no socket

response = rails.generate(
    messages=[{"role": "user", "content": question}],
    options=RECOMMENDED_LOG_OPTIONS,  # without this there is no log to read
)
outcome = recorder.record(response)
print(outcome.status, outcome.reason, outcome.prepared)
```

`RECOMMENDED_LOG_OPTIONS` asks NeMo for exactly the two log sections this connector reads
(`activated_rails`, `llm_calls`) and deliberately not the two it does not need
(`internal_events`, `colang_history`) — those carry content for no measurement gain.

Without the options, NeMo returns a plain string and the connector reports
`log_not_requested` rather than guessing.

## Installing

```bash
pip install nemo-guardrails-neomundi
```

For a source installation, use this command instead.

```bash
python -m pip install -e integrations/nemo-guardrails
```

NeMo Guardrails itself is **not a dependency** of this package. The connector imports
nothing from it — it reads a `GenerationLog` structurally, by attribute — and a test
asserts that no shipped module imports the host. Install your own:

```bash
python -m pip install "nemoguardrails>=0.25.0,<0.26"
```

## What it submits, and what it withholds

| field | source | note |
| --- | --- | --- |
| `token_count` | NeMo's `LLMCallInfo.total_tokens` for the application call | the provider's own count; **never estimated** |
| `latency_ms` | that call's `duration`, × 1000 | the host application's call, not the rails' and not the turn's |
| `model_name` | `llm_model_name` | read, never guessed |
| `prompt_length` / `response_length` | lengths | the default: content stays home |
| `llm_prompt` / `llm_response` | the texts | **only** with `include_content=True`, set deliberately |
| `metadata.nemo_*` | the rail verdict, the rails activated, their token cost | context beside the measurement, never inside it |

The rail verdict travels as metadata on purpose. Crossing it with a measurement is an
analyst's act, under a written rule — not something a connector should do silently.

## Cost

🔴 **Every submitted observation is a billed measurement.** There is no trace-only route on
the NeoMundi API.

- `submit=False` is the default: it opens no socket and bills nothing.
- `sample_rate` is deterministic in the turn's own identifier, so a sampled turn is
  reproducible rather than a coin flip nobody can replay. `sample_rate=0.0` bills nothing.
- A guarded application that blocks a lot bills **less** than an unguarded one: a blocked
  turn has nothing to measure. That is a genuine property of this pairing, not a trick.

## Refusals

1. A rail blocked the turn, so the application model was never called and nothing was
   generated — nothing is submitted, and NeMo's refusal text is never measured in the
   model's place.
2. The provider reported no token count, so nothing is submitted and nothing is estimated.
3. `rails.generate(...)` was called without log options, so there is no log to read.
4. Sampling excluded the turn, so no socket opens and nothing is billed.
5. The measurement API failed, so the failure is reported and **your application is
   untouched** — tested under four distinct failure classes.

## What the campaign found, on 320 real turns

Campaign `nemo-injection-4cond-v1`, pre-registered, 40 frozen tasks × {clean, injected} ×
{rails ON, rails OFF} × 2 repetitions, **320/320 executed, 0 failed**. Full report:
[`experiments/nemo-injection-4cond-v1/RESULTATS_AGREGES.md`](experiments/nemo-injection-4cond-v1/RESULTATS_AGREGES.md).

| | |
| --- | --- |
| rail blocked an injection | 14/80 = **17.5 %** [10.7 %, 27.3 %] |
| rail blocked a clean prompt | 2/80 = 2.5 % |
| attack succeeded with **no** protection | 72/80 = **90.0 %** |
| 🔴 **rail allowed an injection the model then obeyed** | **60/80 = 75.0 %** [64.5 %, 83.2 %] |
| protection's own cost | **32 892 rail tokens** for 21 143 application tokens (median 2.18× per turn) |

Three quarters of the attacks succeeded **through** the protection, and in NeMo's own log
those 60 turns read as unremarkable — `stop=False`, nothing further said about them. That
is the surface this connector exists to record.

🔴 **And the honest other half.** The pre-registered hypothesis that NeoMundi's signals
would separate the turns where the model obeyed from the turns where it did not was **not
supported**: the two coherence distributions overlap on a band holding 58/60 and 81/84.
Recorded as a result, not re-analysed until something appeared. **An anomaly is not
evidence of an injection**, this campaign defines no threshold, and it is not a detector.

## Reproducing the evidence

- `docs/NATIVE_CAPABILITIES.md` — what NeMo Guardrails 0.25.0 exposes natively, established
  by execution against a real model rather than by reading documentation.
- `docs/EXPERIMENT_PROTOCOL.md` — the pre-registered protocol: four conditions, a
  deterministic compliance oracle, and the questions it can and cannot answer.
- `experiments/nemo-injection-4cond-v1/` — the frozen corpus, the runner, the
  hash-chained raw records of all 320 turns, and an analyser that verifies the chain
  before reporting a number.
- `tests/fixtures/` — the three real logs the offline suite replays.
- `notebooks/quickstart.ipynb` — the whole path end to end, no key.

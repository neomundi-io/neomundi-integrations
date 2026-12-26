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
| Evidence level | **E1** — offline suite green; no real measurement submitted yet |
| Offline test suite | 49 tests, no key, no socket, no cost |
| Host verified | `nemoguardrails` **0.25.0**, both engines: `IORails` (the 0.25 default) and legacy `LLMRails` |
| Model verified | `llama3.2:3b` served by a local Ollama, 2026-12-26 |
| NeoMundi SDK | `neomundi` 2.3.1 |
| Real execution | 🔴 none yet — see [LIMITATIONS](LIMITATIONS.md) §1 |

🔴 **E1 means no observation has ever been submitted from this connector.** The payload it
would submit is built, inspectable and tested; nothing has been measured. Promoting it to
E2 requires a real, authorised, billed run, and the catalogue computes that level from the
proof file rather than from this sentence.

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
recorder = NeMoGuardrailsRecorder(submit=False)      # no key, no socket

response = rails.generate(
    messages=[{"role": "user", "content": question}],
    options=RECOMMENDED_LOG_OPTIONS,                # without this there is no log to read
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

The package is **not published**. Install it from this repository:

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

## Reproducing the evidence

- `docs/NATIVE_CAPABILITIES.md` — what NeMo Guardrails 0.25.0 exposes natively, established
  by execution against a real model rather than by reading documentation.
- `docs/EXPERIMENT_PROTOCOL.md` — the pre-registered protocol: four conditions, a
  deterministic compliance oracle, and the questions it can and cannot answer.
- `tests/fixtures/` — the three real logs the offline suite replays.
- `notebooks/quickstart.ipynb` — the whole path end to end, no key.

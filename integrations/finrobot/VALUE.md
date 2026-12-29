# What FinRobot keeps, what NeoMundi adds, and what it costs

## The one-sentence version

FinRobot V2 already computes its finance deterministically, retrieves
its passages deterministically and writes its own transcripts — so what
is missing is not provenance of the *computation*, it is a measurement
of the **model calls**, which its workflows discard one line after
making them.

## What FinRobot keeps

Everything. This package adds a wrapper around the model object and
removes nothing. Read `docs/NATIVE_CAPABILITIES.md` for the source
references; in short, V2 ships:

- BM25 retrieval (`engine/primitives/rag.py`) — deterministic;
- DCF, DDM, comps, LBO in Python (`engine/compute/`) — no LLM in the
  arithmetic;
- six deterministic narrative audits
  (`engine/compute/operators/audit/`);
- JSONL transcripts (`audit/transcript.py`).

🔴 **So "FinRobot has no traceability" would be false, and this page
does not say it.**

## What NeoMundi adds

| | |
|---|---|
| **the provider's own token count, per call** | `run_qa` returns a `str`; the `RunResult` and its `usage()` are gone. The wrapper reads the count where it still exists. |
| **the latency of the provider call itself** | not of the retrieval, not of the whole workflow. |
| **the model the provider says served it** | `model_served`, next to `model_requested`. A silent substitution is visible. |
| **a signed, independently re-readable record** | a `request_id` you can GET back from the API afterwards — not a log line you assert yourself. |
| **behavioural signals on the effective prompt** | the prompt FinRobot actually composed, BM25 excerpts and untrusted-block wrappers included — not the question your user typed. |
| **an explicit refusal when it cannot measure** | nine named outcomes; nothing silent, nothing estimated. |

### Complements, does not replace

- **FinRobot's own audits and transcripts** — different layer, kept.
- **`otel-neomundi`** — the right tool when *your* code owns the
  `agent.run` call and can declare the count. See `LIMITATIONS.md` §2
  for the measured reason it cannot cover FinRobot's own workflows.
- **Logfire / any OTel backend** — pydantic-ai's instrumentation is
  untouched; this wrapper is not an instrumentation and installs none.

## Typical use

1. **Fix the inputs, vary nothing, and watch the answers anyway.** The
   bounded observation in `docs/EXPERIMENT_PROTOCOL.md` does exactly
   this on a frozen note: same five questions, one model, and the
   narration measured against an independent reference.
2. **Find out for free what could be measured.** `submit=False` needs no
   key, opens no socket and bills nothing, and still reports the token
   count, the latency and the lengths for each call your workflow makes.
3. **Join a measurement to a step of a financial workflow.**
   `recorder.step("qa:FIN-001")` puts a label on each call;
   `(run_id, sequence) -> request_id` is the durable key.
4. **Answer an audit with records somebody else can re-read.** Runtime
   inputs to an EU AI Act dossier cannot be retrofitted after the fact.

## The arithmetic, stated plainly

🔴 **Every submitted observation is a billed measurement. There is no
trace-only route on the NeoMundi API.**

| | |
|---|---|
| price per observation | 0.030 CHF (TIER_03) |
| a `run_qa` call | **one** observation |
| an equity-research pipeline | **one per model call it makes** — read your own pipeline before pointing this at it |
| `submit=False` | 0.000 CHF, no socket |
| `sample_rate=0.0` | 0.000 CHF, no socket |
| `sample_rate=0.1` | one call in ten, **deterministic in `(run_id, sequence)`** so a sampled run replays identically |

The cost section of the README is the first thing after the quickstart,
on purpose.

### Worked example

A desk running 200 `run_qa` calls a day:

- at `sample_rate=1.0` — 200 × 0.030 = **6.00 CHF/day**;
- at `sample_rate=0.1` — 20 × 0.030 = **0.60 CHF/day**, and the twenty
  measured calls are the *same* twenty on a replay;
- at `submit=False` — **0.00 CHF**, and you still learn that all 200
  calls carry a provider count, which is what you need to know before
  spending anything.

🔴 **What that money does not buy:** a verdict on whether the answers
were right. See `LIMITATIONS.md` §1.

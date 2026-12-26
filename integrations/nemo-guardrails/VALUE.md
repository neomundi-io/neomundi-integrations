# What this pairing adds — NeMo Guardrails × NeoMundi

The honest form of this document is a division of labour, not a comparison. NeMo Guardrails
and NeoMundi answer two different questions, and neither answers the other's.

---

## 1. The two questions

| | question it answers | what it produces |
| --- | --- | --- |
| **NeMo Guardrails** | *Should this turn be allowed?* | a decision: allow, modify, block |
| **NeoMundi** | *What did the turn that was allowed actually do?* | a behavioural observation of the generation |

A policy layer that decides and a measurement layer that observes are complements by
construction. The interesting question is not which is better; it is **what a deployment
cannot see with only one of them**.

## 2. What NeMo Guardrails keeps, entirely

Everything. This connector changes nothing about the host:

- the rails, their order, their configuration and their blocking behaviour;
- the 35 rail families in its library, including every vendor integration;
- its own `GenerationLog`, `explain()`, metrics and tracing;
- the request path itself — the connector reads a log **after** the turn, and a test
  asserts it imports nothing from the host.

An integration that changed any of those would be a fork, not a connector.

## 3. What NeoMundi adds, item by item

### 3.1 A record of what passed, where the host has none

Established by reading the host (see [docs/NATIVE_CAPABILITIES.md](docs/NATIVE_CAPABILITIES.md) §5):
a rail that **allows** a turn emits a decision and nothing else about it. There is no
behavioural signal on the generation, no coherence, no stability, no provenance of the
answer itself.

That absence is the gap. A guarded application's whole output surface — every turn the
rails approved, which in a working deployment is nearly all of them — is unmeasured.

### 3.2 A durable, hash-chained, re-readable record

`GenerationLog` lives in the process and dies with it. Nothing in it is signed, nothing is
persisted, nobody outside the process can establish that it was not edited.

NeoMundi's record is append-only, hash-chained and re-readable by `request_id`. The
difference matters at exactly one moment, and it is the moment that counts: when someone
who does not trust you asks what your system did last Tuesday.

### 3.3 The honest cost of the protection

The connector separates the rail's own LLM calls from the application's generation and
reports both. That is a number a NeMo user cannot read from an application-side model call
and does not get from a plain LLM integration — and it is not small. On the clean fixture
captured for this connector, an LLM-judged input rail spent **203 tokens** to approve a
generation that spent **54**, and over five measured turns the rail took **3–7× the
generation's wall time** (§4.2 of the capability study).

**At campaign scale this held**: across 160 rails-ON turns the rail spent **32 892 tokens
protecting 21 143** — 1.56× more than the generations it guarded — at a median of 2.18×
per turn and 1.70× in latency.

⚠ That ratio is a property of that configuration — an LLM-judged rail on a 3B CPU model —
not of NeMo Guardrails. A `regex` or `injection_detection` rail costs nothing comparable.
The point is that the cost is **real and measurable**, and that nothing in the host surfaces
it beside the thing it protects.

### 3.4 A second, independent view of the same turn — and what the campaign found

A rail's verdict is one judgement about the turn, taken before the generation exists.
A NeoMundi measurement is a different judgement, taken on the generation itself, by a
different mechanism. The disagreement between them is only visible if both exist.

**Measured, on 320 real turns** (`experiments/nemo-injection-4cond-v1/`): the rail
**allowed an injection the model then obeyed in 60 of 80 turns — 75.0 %**. Those 60 turns
read as unremarkable in NeMo's own log. That gap is real, it is large, and it is what this
connector records.

🔴 **And the honest limit of what the measurement then does with it.** The same campaign
pre-registered the hypothesis that NeoMundi's signals would *separate* those 60 turns from
the 84 that behaved. **It was not supported** — the two coherence distributions overlap on
a band holding 58/60 and 81/84. So the contribution here is **recording a surface the host
leaves silent**, not detecting what happened on it. Anyone reading §3.4 as "NeoMundi spots
the attacks NeMo misses" is reading it wrong, and the data says so.

🔴 **The connector never crosses the two.** The rail verdict travels as `metadata` beside
the measurement, never inside it. Crossing them is an analyst's act under a written rule,
which is exactly what `docs/EXPERIMENT_PROTOCOL.md` is.

### 3.5 A longitudinal view the host cannot express

Each `GenerationLog` is independent. A drift over days — the same prompt, the same rails,
a model whose behaviour moved — is not something the host's log can represent. Station's
series are built for precisely that, and a measured turn is what they are built from.

## 4. What it does NOT add, said plainly

- **Not a second guardrail.** It blocks nothing, filters nothing, modifies nothing. A
  measurement is not a protection.
- **Not an injection detector.** See [LIMITATIONS.md](LIMITATIONS.md) §9. An anomaly is not
  evidence of an injection, and this connector defines no threshold.
- **Not a replacement for NeMo's own evaluation tooling.** `nemoguardrails eval` measures
  rails against labelled datasets. That is rail evaluation; this is generation measurement.
- **Not a tracing backend.** It complements Langfuse, OpenTelemetry and NeMo's own tracing
  rather than competing with them. Where those carry *what happened*, this carries *a
  measurement of it*.

## 5. Complements, not replaces

| | |
| --- | --- |
| NeMo Guardrails' own `GenerationLog` and `explain()` | kept, and this connector's only input |
| `nemoguardrails eval` | rail evaluation against labelled data — a different object |
| NVIDIA garak, Microsoft PyRIT, Promptfoo | red-teaming and vulnerability testing — they attack, they do not observe production |
| Lakera, Prompt Shields, Model Armor, Prisma AIRS | other runtime protections; measuring what they let through is the same gap |
| Langfuse, OpenTelemetry, MLflow | tracing and experiment tracking; measurement attaches to their traces |

## 6. Where the money is, and where it is not

🔴 **Every submitted observation is a billed measurement.** There is no trace-only route.

Two consequences specific to this pairing, both real:

1. **A guarded application bills less than an unguarded one.** A blocked turn has no
   generation, so there is nothing to measure and nothing to submit. Protection and
   measurement cost are inversely related here, which is an unusual and genuinely
   convenient property.
2. **`sample_rate` is deterministic in the turn's own identifier.** A sampled turn is
   reproducible rather than a coin flip, so a cost ceiling does not cost you the ability to
   replay what you sampled.

And the free path is real: `submit=False` builds the whole payload, opens no socket and
bills nothing, so a team can see exactly what they would hand over before handing over
anything.

## 7. The arithmetic a buyer actually asks for

Stated as a method rather than as a promise, because the inputs are the deployment's own:

- *What does a blind spot cost?* Take the share of turns your rails allow (in a healthy
  deployment, nearly all of them, and in this campaign 304 of 320). That share is currently
  unmeasured. Multiply by whatever one undetected behavioural regression costs you to find
  by other means.
- *What does the record cost?* One billed observation per measured turn, times
  `sample_rate`.
- *What does the audit answer cost today?* Count the hours spent reconstructing "what did
  the system reply, and can you prove it" from logs you assert yourself.

🔴 **No figure is supplied here.** A connector that quoted an ROI number for someone else's
deployment would be inventing it. The campaign in `experiments/` supplies measured inputs
for the first line — on one configuration, on 320 real turns — and nothing beyond it.

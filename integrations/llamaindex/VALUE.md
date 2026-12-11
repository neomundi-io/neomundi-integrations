# Business value and ROI

## 1. Who this is for

A team that has put a LlamaIndex pipeline — a query engine over its own
documents, a chat engine, an agent — in front of users, and now has to answer
for its behaviour: to a customer, an auditor, or itself after a model update.

## 2. What the technology keeps, and what NeoMundi adds

**LlamaIndex keeps** ingestion, indexing, retrieval, synthesis, and whatever
observability handler is already attached to its dispatcher.

**NeoMundi adds** a signed, independently verifiable behavioural measurement
of each LLM call, with the retrieved nodes attached as context, from one line
of wiring.

**These are complements, not competitors.** Arize Phoenix, Langfuse or an
OpenTelemetry pipeline tell you what ran and how long it took; NeoMundi
measures how the model behaved, and signs it.

## 3. The situations where this pays for itself

### A. A silent behavioural regression

The provider swaps a model version behind the same name. Latency, cost and
error rate stay flat; answers drift. Measured signals over time show it.

### B. An audit, a procurement review, or an incident

"Show us how the assistant behaved on that day" is answered with records the
other party can verify, not with logs you assert yourself.

### C. Regulatory preparation 🟡

Runtime measurements are inputs to an EU AI Act technical dossier. They do not
make a system compliant; they are the part that cannot be produced afterwards.

## 4. Cost, honestly

| Item | Amount |
|---|---|
| Measurement, TIER_03 | 0.030 CHF per submitted observation |
| This package | free, Apache-2.0 |

**Sampling is the whole cost story.** 5,000 queries a day, one LLM call each,
at `sample_rate=0.1`: 500 measurements a day, 15 CHF a day, about 450 CHF a
month. At `1.0` it would be ten times that. Worth it where a behavioural
regression or an unanswerable audit costs more; not worth it for a prototype
— use it with no client, free, until then.

## 5. What would make this more valuable

- Real execution evidence (E2), so the persistence of a record made through
  LlamaIndex is proven, not inferred.
- Handing the server's signal back to the host (`decision`, `reasons`), which
  no integration of this library does yet for LlamaIndex.
- A listing in LlamaIndex's own integrations catalogue.

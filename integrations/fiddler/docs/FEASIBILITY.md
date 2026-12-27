# Feasibility study — Fiddler AI as a source of observations for NeoMundi

**Date of the audit:** 2026-12-28 · **Sources:** Fiddler's own published
documentation and OpenAPI documents, listed in §7 · **Verdict:** feasible by
contract, blocked on access for proof.

---

## 1. The hypothesis, and the answer

> *Can Fiddler constitute a source of observations for the NeoMundi
> instrument, without replacing or modifying the client's infrastructure?*

**Yes, by contract, and the route is narrower than it looks.** Fiddler exposes
a read API over the spans it stores — `POST /v3/spans/query` — that returns,
per span, the prompt, the completion, the token usage, the model, the host's
own duration, and the identifiers that place the span in its trace, session and
agent. That is exactly the input a NeoMundi observation needs, and reading it
requires no change to the observed application: no instrumentation added, no
span re-emitted, no agent redeployed, no SDK installed beside the host's.

**And the answer is bounded in three ways that matter:**

1. Only `llm` spans are measurable. In a realistic multi-agent trace that is a
   minority — 3 of 11 in the example built for this study.
2. The token count has a **weaker provenance** than `otel-neomundi` accepts,
   and that divergence had to be decided rather than glossed over (§4).
3. **No proof exists**, and cannot be obtained within this mission's
   constraints: Fiddler has no self-serve sign-up (§5).

---

## 2. What Fiddler exposes, audited endpoint by endpoint

Fiddler's agentic observability is built entirely on OpenTelemetry: traces are
ingested over OTLP at `POST /v1/traces`, organised as Projects → Applications,
and stored as a span hierarchy with parent-child relationships.

| surface | direction | usable as a source? |
| --- | --- | --- |
| `POST /v1/traces` — OTLP ingestion | in | **No.** This is the write path. It is the route `otel-neomundi` already uses, and it needs the application instrumented. |
| `POST /v3/spans/query` — search, filter, paginate spans | **out** | 🟢 **Yes — this is the one.** Returns the full flat span, content included. |
| `POST /v3/spans/fields` — field coverage for a filter | out | Useful for exploring an unknown application; carries no measurement. Not implemented. |
| `POST /v3/sessions/query` — session roll-ups | out | Aggregates, not interactions. A session is a different scale from an observation. |
| `POST /v3/queries` — monitoring-chart metrics | out | Pre-aggregated hourly metrics. Not interactions. |
| `POST /v3/scores/bulk` — create up to 100 scores | **in** | 🟢 **Yes — the write-back.** `source: code` is accepted; `source: evaluator` is refused, which is correct: Fiddler's own evaluator rows stay Fiddler's. |
| `DELETE /v3/traces`, `DELETE /v3/sessions` | destructive | Never called. See `LIMITATIONS.md` §7. |
| Fiddler Guardrails (`guardrails:invoke`) | runtime | A protection, not a source of observations. Out of scope. |
| Fiddler MCP Server | out | Queries applications, traces and metrics for an AI assistant. A human-facing route, not a measurement pipeline. |

---

## 3. What is actually exploitable, field by field

The `Span` object `POST /v3/spans/query` returns, mapped against what a
NeoMundi observation requires:

| NeoMundi needs | Fiddler serves | via |
| --- | --- | --- |
| the prompt | `gen_ai.llm.input.user`, or the flat `input` column | span attribute / column |
| the completion | `gen_ai.llm.output`, or the flat `output` column | span attribute / column |
| a token count | `gen_ai.usage.total_tokens`, or `input_tokens` + `output_tokens` | span attribute, **as a string** |
| the host's latency | `duration`, in nanoseconds | span field |
| the model | `gen_ai.request.model` | span attribute |
| the provider | `gen_ai.system` | span attribute |
| correlation | `trace_id`, `span_id`, `parent_span_id`, `session_id`, `agent_id`, `agent_name` | span fields |
| conversation history | `gen_ai.llm.context` | span attribute, format undeclared |

Two properties of that response shaped the whole connector:

🟢 **`semantic_mapping` is the find of this audit.** The response carries a
lookup table from canonical concept names to the attribute key that holds them
on *this* span — `span_attributes[semantic_mapping["input_tokens"]]`. Fiddler
ships 140+ such mappings across 13+ frameworks. It means a connector can read
a LangGraph span and a Strands span with the same code, without hard-coding
either framework's naming. The connector reads by concept first, and falls
back to the verbatim `gen_ai.*` key — because the served schema says
`semantic_mapping` is "only populated by the V2 code path".

🔴 **Every `span_attributes` value is a string, including the integers.** The
schema says so explicitly: the API unwraps ClickHouse's `groupArrayMap` to a
single string per key. So `gen_ai.usage.total_tokens`, documented by Fiddler
itself as `int`, arrives as `"14"`. A connector that trusted the documented
type would crash or, worse, coerce. This one parses strictly and refuses
everything that does not read as a positive base-10 integer.

### What is **not** exploitable as a measurement

- **Tool spans.** `gen_ai.tool.name`, `tool.input`, `tool.output` describe a
  function call, not one prompt and one completion. Read as context, never
  submitted.
- **Agent and chain spans.** Containers. Their `duration` is the workflow's,
  not a model call's.
- **Fiddler's own evaluator scores.** Read-only, and read as information. They
  are Fiddler's measurement, and restating them as NeoMundi's would be the
  plainest form of inventing.

---

## 4. 🔴 The hard decision: token-count provenance

`otel-neomundi` **refuses** to submit a token count read from a span
attribute. Its reason is sound: at emission time the caller holds the
provider's response object, so a span attribute is a strictly weaker copy, and
accepting it would be a regression.

Reading Fiddler has no such alternative. There is no caller, no response
object, and no live process: the stored attribute is the only count that
exists. The options were three:

| option | consequence |
| --- | --- |
| refuse, as `otel-neomundi` does | the connector submits nothing, ever. The hypothesis is answered "no" by a rule rather than by the contract. |
| submit silently | the observation would read as if the provider had reported the count. That is a fabricated attribution. |
| **submit, with declared provenance** | **chosen.** `metadata.token_source` on every record, refusal when the attribute is absent or unparseable, and the weakening written into the documentation rather than implied. |

The reasoning in full, and why this does not soften "nothing is invented", is
in [`ARCHITECTURE_DECISION.md`](ARCHITECTURE_DECISION.md). ⚠ It is a departure
from a sibling connector's rule and is flagged as such for arbitration, not
presented as settled doctrine.

---

## 5. 🔴 The blockages, consigned as blockages

### 5.1 No Fiddler tenant — access, not engineering

`fiddler.ai/pricing`, read 2026-12-28: three plans, and **every one** of them
carries *"Request demo"* or *"Contact sales"*. There is no self-serve sign-up,
no free tier that creates itself, no sandbox. The Free plan — real-time
guardrails only, no observability — still goes through a demo request.

The mission that produced this connector explicitly excludes contacting
Fiddler: the commercial relationship is outside DevRel's scope. So the
blockage is **structural for this mission**, and E2 is not reachable from
inside it.

**It is not transformed into a success.** The connector is E1, the README says
so first, and `LIMITATIONS.md` §1 lists exactly what is therefore unestablished.

### 5.2 No Station campaign

A campaign requires real observations. With no tenant there are none, and a
campaign run against synthetic Fiddler-shaped spans would measure the NeoMundi
API against fixtures of our own making — a result about ourselves, presented
as a result about Fiddler. Not run, and consigned as not run.

---

## 6. What would unblock it, precisely

A single credential, with the **smallest** permission that works:

| | |
| --- | --- |
| what | one Fiddler **service-account API key** (`fks_…`), scoped **Specific Projects** |
| role | **Project Viewer** on the one project holding the application to read — enough for `POST /v3/spans/query` |
| role, if the write-back is wanted | **Project Writer** on that same project ⚠ role-level reading, not verified against a tenant |
| explicitly **not** needed | `traces:ingest` (that is the push route), Entire Org scope, Project Admin, a personal API key |
| also needed | the **application UUID** and the tenant address (`https://<instance>.fiddler.ai`) |
| where it comes from | an Org Admin of a Fiddler organisation, in Settings → Service Accounts |

With a read-only key the connector qualifies at E2 for the read-and-measure
half; the write-back half needs the writer role, and the two halves should be
proven separately rather than claimed together.

---

## 7. Sources

All read 2026-12-28 unless stated. Published Fiddler documentation only; no
Fiddler endpoint was called and no Fiddler employee was contacted.

| | |
| --- | --- |
| span query contract | `docs.fiddler.ai/sdk-api/rest-api/spans/query-spans` — OpenAPI 3.0.3, `POST /v3/spans/query`, schemas `SpanQueryRequest`, `Span`, `QueryCondition`, `EvaluatorScore` |
| score creation contract | `docs.fiddler.ai/sdk-api/rest-api/scores/bulk-create-scores` — `POST /v3/scores/bulk`, schemas `BulkCreateScoresRequest`, `BaseScoreFields` |
| span attributes | `docs.fiddler.ai/integrations/agentic-ai/attributes` — the attribute reference and semantic-mapping sections |
| agentic observability | `docs.fiddler.ai/observability/agentic` |
| trace import (the other direction) | `docs.fiddler.ai/integrations/agentic-ai/otel-trace-export` |
| authentication | `docs.fiddler.ai/sdk-api/authentication-and-api-keys` |
| service accounts and scopes | `docs.fiddler.ai/reference/access-control/service-accounts` |
| roles | `docs.fiddler.ai/reference/access-control/role-based-access` |
| plans and sign-up | `fiddler.ai/pricing` |
| prior NeoMundi work on Fiddler | `integrations/otel/examples/03_fiddler_recipe.py`, contract read 2026-12-07 |

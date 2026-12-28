# Limitations — Fiddler × NeoMundi

[English](LIMITATIONS.md) · [README](README.md) · [What it adds](VALUE.md)

What this connector does **not** do, and what it structurally cannot. Measured
or read from a published contract, never assumed. The numbered sections are
the ones a reader should check before deciding to use it.

---

## 1. 🔴 No real Fiddler tenant was ever reached, and the reason is access

This package is at evidence level **E1**. Every request body it sends, every
refusal it raises and every score it plans is exercised by 129 offline tests
and three runnable examples — against local stubs and mock transports that
answer in the shape Fiddler's own OpenAPI documents declare.

**Not one span has ever been read from a real Fiddler application, and not one
score has ever been written to one.**

The reason is not engineering. Fiddler publishes **no self-serve sign-up**: on
`fiddler.ai/pricing`, read 2026-12-28, all three plans — Free, Developer at
$0.002 per trace, Enterprise — carry the call to action *"Request demo"* or
*"Contact sales"*. There is no route to a tenant, not even an empty one, that
does not go through Fiddler's sales team.

**Consequences, stated plainly:**

- It is **not established** that a real Fiddler deployment answers
  `POST /v3/spans/query` in the shape documented here.
- It is **not established** that a real deployment accepts these scores on
  `POST /v3/scores/bulk`, nor that they display in the Trace Explorer.
- No `measurement_version` was served to this connector by the NeoMundi API in
  a real run. The offline suite replays a captured production response under
  **3.3.1**; that number describes the fixture, not a run of this connector.
- Any statement about latency, throughput or cost at scale would be a guess.
  None is made.

What would close it: see [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md)
for the exact key and the minimum permission.

---

## 2. The token count has a weaker provenance here than in `otel-neomundi`

`otel-neomundi` refuses to submit a token count read from an OpenTelemetry
span attribute: at emission time the caller holds the provider's own response
object, so a span attribute is a strictly weaker copy and preferring it would
be a regression.

Reading Fiddler after the fact has no such alternative. The stored attribute
is the only count that exists. So this package submits it, and the chain it
depends on is:

```
provider response -> instrumentation -> OTLP -> Fiddler store -> /v3/spans/query -> here
```

**NeoMundi cannot verify the second hop.** Whether the instrumentation copied
the provider's count faithfully, or computed it, is a property of whichever
library emitted the span. Every record therefore carries
`metadata.token_source`, one of:

| value | what it means |
| --- | --- |
| `fiddler_span_attribute_total_tokens` | Fiddler stored a total, and it parsed |
| `fiddler_span_attribute_input_plus_output_tokens` | no total was stored; the two recorded halves were added |

🔴 **Neither value means "the provider said so".** Read
[`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md) before using
these observations as a billing or capacity reference.

---

## 3. Fiddler serves every span attribute as a string, including integers

The `Span` schema states it: `span_attributes` values are "a scalar string (or
null when no value was recorded). The underlying ClickHouse `groupArrayMap`
returns arrays; the API layer unwraps each to a single string".

So `gen_ai.usage.total_tokens`, which Fiddler's own attribute reference
documents as `int`, arrives as `"14"`. This connector parses it with a strict
base-10 integer parse and refuses everything else — `"14.0"`, `"1e3"`,
`"0x0e"`, `"fourteen"`, `"0"`, `"-3"` and whitespace all stop.

**The limitation that follows:** a framework whose instrumentation writes the
count in a form this parse rejects produces `not_measurable_invalid_token_count`
for every one of its spans, and the fix is in that framework or in a Fiddler
semantic mapping, not here.

---

## 4. `semantic_mapping` is not always populated

The connector reads token counts by Fiddler's **canonical concept name**
first — `semantic_mapping["total_tokens"]` — because that is the only route
that works across frameworks, and Fiddler ships 140+ mappings covering 13+ of
them.

But the served schema says `semantic_mapping` is "only populated by the V2
code path". When it is absent the connector falls back to the verbatim
`gen_ai.usage.*` keys, and a framework that uses neither — a proprietary
attribute name with no mapping configured — is not read at all.

⚠ This was read from the contract, **not observed**: with no tenant, which
deployments serve the V2 path is unknown.

---

## 5. Only `llm` spans are measured — 3 of 11, in the example that shows it

NeoMundi measures a model interaction: one prompt, one completion. A `tool`
span is a function call, an `agent` or `chain` span is a container. None of
them is one prompt and one completion, and submitting an observation for one
would attribute a measurement to something that carries no interaction.

[`examples/03_multi_agent_tool_chain.py`](examples/03_multi_agent_tool_chain.py)
makes the arithmetic explicit on an eleven-span, two-agent trace: **3
measurable, 7 refused as non-`llm`, 1 refused for a missing token count.**

**So this connector does not measure:** tool-call success or failure, retry
behaviour, agent hand-offs, workflow latency, or the structure of the graph.
Fiddler already holds all of that, natively and better — see
[`docs/NATIVE_CAPABILITIES.md`](docs/NATIVE_CAPABILITIES.md). The connector
reads it as context and submits nothing about it.

---

## 6. It measures stored text, not the live interaction

Two consequences of reading after the fact:

- **Content retention is Fiddler's setting, not ours.** A deployment
  configured not to retain span content yields spans with no `input` and no
  `output`, and every one of them is refused with
  `not_measurable_no_prompt` / `no_completion`. The connector cannot measure
  what was not kept.
- **`gen_ai.llm.context` travels as one unparsed context entry.** Fiddler
  documents it as "conversation history (prior messages)" without declaring a
  format. Splitting it into turns would mean guessing one, so it is passed
  whole when `send_rag_context=True`, and not sent at all by default.

---

## 7. Deletion and retention are Fiddler's, and they are destructive

Fiddler's own API carries `DELETE /v3/traces` and `DELETE /v3/sessions`, and
retention settings (`GENAI_TRACES_TTL_DAYS`) that "permanently delete data"
past their window.

🔴 **This connector calls neither, and must not be read as a backup.** A span
deleted or aged out of Fiddler is gone from the source; the NeoMundi
observation made from it survives, with its `request_id` and its signed
record, but the span it points back to may no longer exist. A window must be
measured while Fiddler still holds it.

---

## 8. The bulk score endpoint always answers 200

`POST /v3/scores/bulk` is documented to return 200 "regardless of per-item
outcome — a fully-failed batch still returns 200 with `created: 0` and a
populated `errors` array".

The connector therefore reports `written` only when `created > 0`, and exposes
`item_errors`. A caller that checks the HTTP status alone would conclude a
write succeeded when nothing landed. ⚠ This behaviour is read from the
contract and exercised against a stub; it has not been seen on a real
deployment.

---

## 9. No Fiddler SDK, and the cost of that choice

This package speaks HTTP to two documented endpoints rather than depending on
`fiddler-client`. Fiddler's own Python client targets models, baselines,
alerts and evaluators, none of which is used here, and pulling it in would add
a vendor dependency and its release cadence to a package that needs an HTTP
client and a JSON body.

**The cost:** a breaking change to the v3 contract reaches this package as a
failing request at runtime, not as a dependency-resolver conflict at install
time. There is no version pin on the API. `compatibility.target` in
`INTEGRATION.yaml` records the date the contract was read and nothing
stronger.

---

## 10. What is not implemented, and is not planned here

| Fiddler capability | why not |
| --- | --- |
| `POST /v3/spans/fields` (field coverage) | useful for exploring an unknown application; adds a second endpoint for no measurement |
| `POST /v3/sessions/query` (session roll-ups) | NeoMundi measures interactions, not sessions; a session aggregate would be a new scale |
| `POST /v3/queries` (monitoring charts) | pre-aggregated metrics, not interactions |
| Fiddler Guardrails (`guardrails:invoke`) | a runtime protection, not a source of observations |
| Trace ingestion (`POST /v1/traces`) | the opposite direction; already covered by [`integrations/otel`](../otel/examples/03_fiddler_recipe.py) — adding it here would duplicate a qualified result |

---

## 11. The rate limits are defaults, and one endpoint publishes none

Fiddler's published table gives `POST /v3/spans/query` **10 req/s and 120
req/min** -- and says in the same breath that these are "default limits and are
deployment-overridable", tunable per environment, with rate limiting itself
switchable per deployment.

⚠ So the numbers quoted in this integration's documents are a **starting
point**, not a contract, and a window sized against them on one deployment may
behave differently on another.

🔴 **And `POST /v3/scores/bulk` appears in no category of that table.** There is
no published limit for the write-back at all. The connector batches at the
documented 100 scores per request and reports a 429 as an outcome, but **it
cannot tell you in advance how many spans an hour you can write back to.** That
has to be measured on the deployment.

---

## 12. Platform and version coverage

The suite is exercised on the Python versions and platforms declared in
`INTEGRATION.yaml`. Nothing in this package is platform-specific: it is an
HTTP client, a parser and a planner. The examples bind a local HTTP server on
`127.0.0.1` with an ephemeral port, which is the only place a socket opens in
the whole suite.

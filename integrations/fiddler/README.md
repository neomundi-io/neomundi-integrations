# Fiddler × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md) · [Feasibility study](docs/FEASIBILITY.md) · [Architecture decision](docs/ARCHITECTURE_DECISION.md)

**Fiddler already stores your agents' traces. This connector reads them back and measures what is inside them.**
It calls two Fiddler REST endpoints and nothing else: `POST /v3/spans/query` to read the
spans your application has already produced, and `POST /v3/scores/bulk` to write the
NeoMundi result back onto the same span. It installs nothing in your application, adds no
instrumentation, re-emits no span, and never sits in a request path.

---

## Status

| | |
| --- | --- |
| Maturity | experimental |
| Evidence level | **E1** — offline suite green, no real Fiddler tenant reached |
| Offline test suite | 129 tests, no key, no socket, no cost |
| Host verified | Fiddler REST API **v3** — `POST /v3/spans/query` and `POST /v3/scores/bulk`, per the OpenAPI documents Fiddler serves, read 2026-12-28 |
| NeoMundi SDK | `neomundi` 2.3.0 |
| Real execution | 🔴 **none** — see the blockage below, which is an access gate and not an engineering one |
| `measurement_version` served | none; the offline suite replays a captured response under 3.3.1 |
| Clean-environment reproduction | 🟢 2026-12-28 — fresh shallow clone of this branch, new `venv`, `pip install -e integrations/fiddler` (`neomundi` 2.3.1, `httpx` 0.29.0): all three examples exit 0, **129/129 tests pass**, and `examples/01_five_minutes_no_key.py` prints the block below **character for character** |

🔴 **The blockage, stated first because it changes what this package is worth today.**
Fiddler publishes **no self-serve sign-up**. On `fiddler.ai/pricing` (read 2026-12-28) all
three plans — Free, Developer at $0.002 per trace, Enterprise — carry the call to action
*"Request demo"* or *"Contact sales"*. There is no route to a tenant, not even an empty
one, that does not go through Fiddler's sales team. So no span was ever read from a real
Fiddler application by this connector, no score was ever written to one, and **none of
this README claims otherwise**. [`LIMITATIONS.md`](LIMITATIONS.md) names the exact key and
the minimum permission that would close it.

What **is** established is what this connector asks for and what it does with an answer:
every request body, every refusal, every planned score and the withholding rule are
exercised by 129 offline tests and three runnable examples.

---

## The one thing to understand first

There are **two** ways to connect NeoMundi and Fiddler, they go in opposite directions, and
you want the one that matches what you already have.

| | this package | `otel-neomundi`, recipe 03 |
| --- | --- | --- |
| direction | Fiddler → NeoMundi (and back) | application → Fiddler |
| when | after the fact, on stored spans | at emission time, in the live process |
| needs | a Fiddler **read** key | the application instrumented, and redeployed |
| touches the application | **no** | yes — a second OTLP exporter and a `SpanProcessor` |
| what it gets you | the model calls inside your stored traces, measured | a NeoMundi `request_id` on the trace as it is created |

If your agents are already in production and already reporting to Fiddler, this package is
the only one of the two you can use without a deployment. If you are instrumenting a new
application and want the correlation key present from the first span,
[`integrations/otel`](../otel/examples/03_fiddler_recipe.py) is the right one. They are not
rivals and they can both be installed; [`VALUE.md`](VALUE.md) compares them properly.

---

## Quickstart

> ⚠ `fiddler-neomundi` is **not published** to PyPI. It is built and tested, and there is
> no install line to copy here that would work. From a clone of this repository:
> `python -m pip install -e integrations/fiddler` — that is the path the examples and the
> notebook assume.

```python
from fiddler_neomundi import FiddlerMeasurementPipeline, FiddlerSpanReader

reader = FiddlerSpanReader(
    base_url="https://your-instance.fiddler.ai",  # your own Fiddler address
    api_key=FIDDLER_API_KEY,  # a service-account key, fks_...
    application_id=APPLICATION_UUID,
)

# submit=False reads Fiddler, reports what WOULD be measured, and bills nothing.
pipeline = FiddlerMeasurementPipeline(reader, client=None, submit=False)
outcomes, summary = pipeline.run(
    start_time="2026-12-27T00:00:00Z",
    end_time="2026-12-28T00:00:00Z",
)
print(summary.spans_read, summary.refused, summary.billed_observations)
```

Five minutes, no key, no tenant, no cost:

```bash
python -m pip install -e integrations/fiddler
python integrations/fiddler/examples/01_five_minutes_no_key.py
```

which prints, and asserts, this:

```
## the arithmetic of this window
spans read            : 6
measurable            : 2   (submit=False, so measured: 0)
refused               : 4
  not_measurable_not_an_llm_span         1
  not_measurable_span_error              1
  not_measurable_no_token_count          1
  not_measurable_invalid_token_count     1
billed observations   : 0
cost                  : 0.00 CHF -- submit=False opened no NeoMundi socket
```

---

## What it reads, and what it refuses

A Fiddler `llm` span becomes one NeoMundi observation when — and only when — Fiddler
stored enough to make one. Four refusals, each exercised by the suite and visible in
example 01:

| refusal | why |
| --- | --- |
| `not_measurable_not_an_llm_span` | `fiddler.span.type` is `tool`, `chain` or `agent`. A tool call is not one prompt and one completion, and a chain is a container. |
| `not_measurable_span_error` | the span's OTel status is `Error`: the host's own call failed, so there is no complete interaction to measure. |
| `not_measurable_no_token_count` | the span carries no `gen_ai.usage.*` count, under its canonical concept or its verbatim key. **Nothing is estimated from the text.** |
| `not_measurable_invalid_token_count` | a token attribute is there but does not read as a positive integer. Fiddler serves span attributes as **strings**, and a count that will not parse is refused rather than repaired. |
| `not_measurable_no_prompt` / `no_completion` | Fiddler can be configured not to retain span content. Without the text there is nothing to measure. |
| `not_measurable_no_latency` | no usable duration. Latency is observed or absent, never assumed. |

🔴 **On the token count, read [`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md).**
`otel-neomundi` *refuses* a count read from a span attribute, because at emission time the
caller holds the provider's own response and a span attribute is a weaker copy. Reading
Fiddler after the fact has no such alternative: the stored attribute is the only count
that exists. This package therefore submits it and **stamps `token_source` on every
record**, so the weaker provenance is readable in the observation rather than implied. An
estimate would be a fabricated measurement; a recorded number with a declared provenance is
not, and the difference is written out in that document.

---

## What it writes back

`POST /v3/scores/bulk`, `source: code`, `annotator_id: neomundi` — one numeric score per
signal the NeoMundi server **declared measured**, plus a categorical summary carrying the
decision, the coverage and the `request_id`.

🔴 **A signal the server did not declare measured gets no numeric score, not even its
conventional value.** A coherence score of `1.0` for a check that never ran would put a
reassuring number on someone's dashboard that no measurement supports. Example 02 shows
the same code against two measurements and prints, for each withheld signal, the number
the payload still carries and the server's own reason for withholding it.

Idempotence is Fiddler's own: with no `id` supplied, the server derives a deterministic
UUID v5 from `(application_id, target_id, name, annotator_id)`, so writing the same
measurement twice upserts the same rows instead of duplicating them. This package supplies
no `id`, and that is a decision rather than an omission.

---

## Cost

🔴 **Every submitted observation is a billed NeoMundi measurement.** There is no
trace-only route on the NeoMundi API, and a Fiddler window can hold a lot of spans. Two
controls exist and the first one is the one to use first:

- **`submit=False`** reads Fiddler, reports span by span what *would* be submitted, opens
  no NeoMundi socket and bills nothing. Size the window before paying for it.
- **`sample_rate`** is applied deterministically on the **Fiddler trace id** — the same
  SHA-256 rule `otel-neomundi` uses — so the same window sampled twice selects the same
  traces. A sampled run is replayable rather than a coin flip nobody can reproduce.
  `sample_rate=0.0` opens no socket at all.

Reading Fiddler costs nothing on the NeoMundi side, but it is not free on Fiddler's: the
span query endpoint's **default** limit is 10 req/s and 120 req/min, and the Developer plan
bills **$0.002 per trace** ingested. This connector ingests nothing — it reads — but your
plan's terms are between you and Fiddler.

⚠ Those limits are **defaults that a Fiddler administrator can tune per environment**, and
rate limiting can be disabled per deployment — so treat the numbers as a starting point,
not a contract. And `POST /v3/scores/bulk` carries **no published limit at all**: the
write-back's throughput cannot be predicted from the documentation.

---

## Examples

| | what it establishes |
| --- | --- |
| [`01_five_minutes_no_key.py`](examples/01_five_minutes_no_key.py) | the real read path, over a real socket to a local stub: the request body, the filter tree, the paging walk, and 4 refusals for 4 distinct reasons |
| [`02_write_back_scores.py`](examples/02_write_back_scores.py) | the withholding rule, shown on a complete and a partial measurement, and one planned score row in full |
| [`03_multi_agent_tool_chain.py`](examples/03_multi_agent_tool_chain.py) | an eleven-span, two-agent trace: the tool-call chain reconstructed, and the honest answer that **3 of 11 spans** are measurable |

[`notebooks/quickstart.ipynb`](notebooks/quickstart.ipynb) runs all of it end to end, with
outputs committed.

---

## Refusals, in one list

- A span that is not an `llm` span is not measured.
- A span whose own status is `Error` is not measured.
- A token count that is absent, or that does not parse to a positive integer, is refused —
  never estimated.
- A signal the server did not declare measured is written as **no numeric score**.
- Sampling at zero opens no socket and bills nothing.
- No Fiddler failure and no NeoMundi failure reaches your application: every one comes back
  as an outcome with a reason.
- No key, prompt or completion appears in any outcome, reason or log line.

---

## Documents

| | |
| --- | --- |
| [`docs/FEASIBILITY.md`](docs/FEASIBILITY.md) | the study: what Fiddler exposes, what is exploitable, what is not, and the two blockages |
| [`docs/NATIVE_CAPABILITIES.md`](docs/NATIVE_CAPABILITIES.md) | what Fiddler already does, so this connector does not restate it |
| [`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md) | the token-count provenance decision, and the two it rejected |
| [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md) | permissions, key, and the conditions of a real integration |
| [`LIMITATIONS.md`](LIMITATIONS.md) | what this cannot do, measured rather than assumed |
| [`VALUE.md`](VALUE.md) | complementarity with Fiddler, and with `otel-neomundi` |

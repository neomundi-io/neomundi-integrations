<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-2563eb?style=flat-square)](README_FR.md)

# LangChain × NeoMundi

> 🟢 **New here? Start with [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** It is the **single source of truth** for the whole path: exact versions, executable commands, measured outputs, the common errors — and 🔴 **which steps are still blocked, and why**.

**Measure what your LangChain application actually does at runtime.**

One callback handler. Five measured signals per interaction. Verifiable evidence.

**[Quickstart](#quickstart)** · **[What it refuses to do](#four-refusals)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limitations](LIMITATIONS.md)** · **[Cost](#what-it-costs)**

[NeoMundi SDK](https://github.com/neomundi-io/neomundi-python-sdk) · [Product architecture](https://github.com/neomundi-io/.github/blob/main/docs/PRODUCT_ARCHITECTURE.md) · [Create an account](https://controltower.neomundi.io/welcome)

</div>

---

## What this is

`langchain-neomundi` attaches the [NeoMundi measurement API](https://github.com/neomundi-io/neomundi-python-sdk) to a LangChain application through a standard callback handler. Every LLM interaction your chain performs becomes a measured observation: five signals, each with explicit provenance and an explicit `measured` / `not_measured` state.

It is a thin driver for `neomundi`'s own `client.trace()`. The SDK measures latency, enforces the request contract and submits the observation. **Nothing is reimplemented here**, which is the reason this package is small enough to audit in one sitting.

```
your chain  ──▶  LangChain callback  ──▶  client.trace()  ──▶  POST /v1/govern
                 (this package)           (neomundi SDK)        (measurement API)
```

## What it is not

- **Not an evaluator.** It transports measurements; it does not interpret them. No threshold, no verdict, no `is_safe()`. That boundary is inherited from the SDK on purpose.
- **Not a tracer.** There is no trace-only route on the NeoMundi API. Closing a measurement *is* a billed observation. See [what it costs](#what-it-costs).
- **Not a truth checker.** NeoMundi verifies the integrity and authenticity of a record. It does **not** verify that your model's answer was true.

## Install

```bash
pip install langchain-neomundi
```

Python 3.11 or newer — the floor comes from LangChain 1.x, not from NeoMundi. Two dependencies: `langchain-core` and `neomundi`.


🔴 **`pip install` does not ship `examples/`, `notebooks/` or `evidence/`.** Measured on 2026-12-01 against the eight published wheels: each ships its package and its metadata, and **none** carries those directories. They live in the repository — [`integrations/langchain/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/langchain) — so every path this page states relative to them is a repository path, not a file your install contains.
## Quickstart

```python
from langchain_neomundi import NeoMundiCallbackHandler

handler = NeoMundiCallbackHandler(
    api_key="ct_live_...",  # your NeoMundi key
    base_url="https://api.neomundi.io",  # mandatory: no host is ever assumed
)

# `chain` is YOUR OWN LangChain runnable — this package measures what you
# already run and builds nothing. ⚠ This block is therefore a FRAGMENT: it
# assumes your chain and your key. For one that runs on a bare install, with
# neither, see the block just below.
answer = chain.invoke(
    {"question": "What changed in our refund policy?"},
    config={"callbacks": [handler]},
)

outcome = handler.last_outcome
print(outcome.status)  # 'submitted'
print(outcome.request_id)  # the server's id -- your only correlation key
print(outcome.latency_ms)  # measured, not declared
```

## Five minutes, no key, no provider, no network

🟢 **`submit=False` needs nothing but the package.** No `api_key`, no
`base_url`, no placeholder. It captures each model call, prepares the payload
that *would* be submitted, and opens no socket — verified by replacing
`socket.socket.connect` with a raise: nothing connects.

🔴 **And it is not a measurement.** Nothing is scored, nothing is judged, no
engine runs locally. `submitted` is `False`, `request_id` is `None` and
`measurement_version` is `None`, because no measurement happened. What you get
is an honest local ledger of what your calls did — **including what cannot be
proven**.

⚠ **Before 0.2.2 this needed a placeholder key**, and the page you may have
read on PyPI said *"wire it up for free first"* without saying so. Measured in
a clean environment on 2026-12-03, and fixed here. The old form still works.

**Runnable as published — no key, no provider, no network.** `langchain-core`
ships fake chat models, so this whole block runs on a bare install:

```python
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_neomundi import NeoMundiCallbackHandler

handler = NeoMundiCallbackHandler(submit=False)  # 🟢 that is all

chain = FakeMessagesListChatModel(
    responses=[
        AIMessage(
            content="Refunds now take 14 days instead of 30.",
            usage_metadata={"input_tokens": 12, "output_tokens": 9, "total_tokens": 21},
        )
    ]
)
chain.invoke("What changed in our refund policy?", config={"callbacks": [handler]})

print(handler.summary())
# NeoMundi: 1 LLM call(s) seen. Local only -- nothing left this process.
#   ready to measure   <your model>, 21 tokens, 3 ms
# What activation adds: the measurement itself -- NeoMundi's signals on this
# interaction, their signed audit, and a request_id that makes the result
# re-readable. Not a delivery service.

print(dict(handler.last_outcome.prepared))  # exactly what WOULD be submitted
# {'token_count': 21, 'latency_ms': 3.1, 'prompt_length': 31, ...}
# ⚠ lengths, never the text of your prompts
print(outcome.reason)  # submit=False: nothing left the process
```

🟢 **Those three values are measured, not illustrative** — the block was
extracted from this file and executed, with `socket.socket.connect` replaced by
a raise. **Nothing connected.**

⚠ **Swap the fake for your real model and the token count comes from the
provider instead.** A fake that publishes **no** usage gives
`not_submitted_no_token_count` rather than a guess — that is the refusal in the
table below, and you can see it by dropping `usage_metadata`.

### Where a real key comes from

**Ask for one at <https://neomundi.io/contact-us/>** — verified reachable, and
the only route this page states. ⚠ It is **not** a claim that no other route
exists; it is the one we can point you to today.

🟢 **You do not need one to evaluate this package.** The block above measures
locally, the offline test suite needs no credential, and the published evidence
can be checked without an account.

### RAG chains

Retrieved documents are picked up automatically from `on_retriever_end` and attached to the measurement as `rag_context`, so grounding signals have something to work with. No extra wiring:

```python
chain = {"context": retriever | format_docs, "question": RunnablePassthrough()} | prompt | model
chain.invoke(question, config={"callbacks": [handler]})
```

## LangGraph through LangChain's own callbacks — no adapter

**Qualified E2 on 2026-12-31.** LangGraph needs no `langgraph-neomundi` package and no
LangGraph-specific code: a handler passed in `config={"callbacks": [...]}` to
`graph.invoke()` is delivered by LangGraph to the chat models **inside the nodes**.

```python
from langchain_neomundi import NeoMundiCallbackHandler

handler = NeoMundiCallbackHandler(api_key=..., base_url="https://api.neomundi.io")
graph = builder.compile()  # YOUR graph, unchanged
graph.invoke(state, config={"callbacks": [handler]})

for outcome in handler.outcomes:  # one per model call, in graph order
    print(outcome.status, outcome.token_count, outcome.request_id)
```

Runnable, with no key and no provider: [`examples/03_langgraph_recipe.py`](examples/03_langgraph_recipe.py).

### What was measured, and on what

| | |
|---|---|
| LangGraph | **1.3.6** (MIT) |
| langchain-core | **1.9.8** |
| provider | Ollama **0.40.25**, local, `llama3.2:3b` |
| observations | **3** submitted, **3/3** re-read as persisted, `measurement_version` 3.8.0 |
| cost | **0.09 CHF** |
| protocol, frozen first | [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) |
| proof | [`evidence/langgraph_e2_qualification_20261231T105756Z.json`](evidence/langgraph_e2_qualification_20261231T105756Z.json) |
| the decision and its evidence | [`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md) |

A real four-step graph — three nodes that call the model, one that computes — ran once.
Three model calls produced three observations; the deterministic step produced **none**.

### Requalified on OVH — 2026-12-31

The section above was first proved on a developer workstation. It was then
**requalified from the registered OVH inference VM**, against a second protocol
frozen beforehand
([`docs/EXPERIMENT_PROTOCOL_OVH_20261231.md`](docs/EXPERIMENT_PROTOCOL_OVH_20261231.md)).
Both proofs are kept: a requalification does not retire the run it repeats.

| | original run | OVH requalification |
|---|---|---|
| driven from | a developer workstation | **the registered OVH inference VM** |
| model | `llama3.2:3b`, local Ollama | **`ministral-3b-2512`**, hosted, OpenAI-compatible endpoint |
| observations | 3 submitted, 3/3 persisted | **3 submitted, 3/3 persisted** |
| token counts | 38 / 37 / 36 | **15 / 17 / 18**, `model_source` `served` |
| deterministic step | 42, no observation | **42, no observation** |
| `measurement_version` | 3.8.0 | **3.8.0** |
| NeoMundi cost | 0.09 CHF | **0.09 CHF** |
| proof | [`langgraph_e2_qualification_20261231T105756Z.json`](evidence/langgraph_e2_qualification_20261231T105756Z.json) | [`langgraph_ovh_e2_qualification_20261231T141735Z.json`](evidence/langgraph_ovh_e2_qualification_20261231T141735Z.json) |

🔴 **The hypothesis under test was H5: that the connector would not have to
change.** It did not. `src/langchain_neomundi/` is byte-identical across both
runs; only the probe gained a declared provider switch. A compatibility that
needed package changes to reach a second model service would be a weaker claim
than the one published here.

⚠ **Three deviations, declared before the shot rather than explained after**:
the model differs (`llama3.2:3b` is not offered by that endpoint, so the two
runs are **not** a model-to-model comparison), the model is hosted rather than
local, and Python is 3.12.3. The protocol names all three.

### What NeoMundi adds to a LangGraph agent, and what it does not

LangGraph keeps the graph: state, edges, checkpoints, retries, human-in-the-loop, and
whatever tracing you already run (LangSmith, Langfuse, OpenTelemetry). NeoMundi adds
**signed, independently verifiable behavioural measurement of each model call inside
that graph**, with an explicit measured / not-measured state and a `request_id` that
makes the record re-readable from the API.

🔴 **Five things it does not establish, and they are easy to conflate:**

| not the same thing | what is actually established |
|---|---|
| a model call was observed | the interaction was measured, nothing more |
| a tool executed | **nothing** — a tool run carries no observation at all |
| the mission succeeded | never measured here; a signed record is not a success |
| the record is intact | integrity, which says nothing about the answer's content |
| the answer was correct | not measured by a signed record |

### Four things to know before you wire it up

- **It measures model calls, not nodes.** A node that calls a provider SDK directly,
  bypassing `langchain-core`, emits no callback and is **silently not measured**. Go
  through a LangChain chat model.
- **The graph's shape is not carried into the observation.** The node name, the
  `graph:step:N` tag and the checkpoint thread id are all visible to the callback and
  **absent** from the submitted record. Correlate on `request_id`.
- 🔴 **Attach ONE handler, at ONE level.** The *same* instance attached both at compile
  time and at invoke time is de-duplicated by langchain-core and bills once. **Two
  distinct instances, one at each level, each submit — two billed measurements of one
  interaction.** `examples/03_langgraph_recipe.py` demonstrates both.
- **Reading an observation back is a read, not a measurement.** `GET /v1/govern/{request_id}`
  confirms persistence without creating a second observation or debiting again; the E2 run
  above used exactly that route for its 3/3. `scripts/readback.py <evidence.json>` does it
  for a whole proof file.
- **Every refusal survives the graph.** No token count declared, your model raised, the
  API unreachable, sampling excluded the run: the graph answers in every case and
  nothing is invented. See [Four refusals](#four-refusals).

## Four refusals

This is the part worth reading. An instrumentation layer that guesses, or that fails quietly, produces fabricated measurements — which is worse than measuring nothing. So:

| Situation | What happens | Status |
|---|---|---|
| The provider reports no token count | **Nothing is submitted.** No estimate is ever made: the API counts nothing on this route, and an invented count would be a fabricated measurement. | `not_submitted_no_token_count` |
| Your own LLM call failed | **Nothing is submitted.** There is no complete interaction to measure. | `not_submitted_application_error` |
| The measurement API is down, 401, 402 or 429 | **Your chain is unaffected** and still returns its answer. The failure is reported, never raised. | `not_submitted_transport_error` |
| `sample_rate` excluded the run | No socket, nothing billed. | `skipped_sampling` |

Every decision produces an `Outcome`. Nothing is silent:

```python
handler = NeoMundiCallbackHandler(..., on_outcome=my_metrics_sink)

for outcome in handler.outcomes:
    print(outcome.status, outcome.submitted, outcome.request_id)
```

**No exception from this handler, the SDK or the network ever reaches your chain.** That is tested against a real LCEL chain under six distinct API failures — see `tests/test_never_raises.py`.

## What it costs

🔴 **Each submitted observation counts toward your account usage.** Closing a measurement sends `POST /v1/govern`. There is no trace-only route.

With the default `sample_rate=1.0`, 10,000 eligible LLM calls can produce 10,000 observations. Billing follows your account terms.

To sample about one in twenty calls, set the rate when creating the handler.

```python
# Measure one call in twenty.
handler = NeoMundiCallbackHandler(..., sample_rate=0.05)
```

The decision is **deterministic in the run id**, so a sampled trace is reproducible rather than a coin flip you cannot replay. `sample_rate=0.0` opens no socket at all, which makes it a usable kill switch.

`handler.submitted_count` reports the number of submitted observations.

## Honest status

| | |
|---|---|
| Offline test suite | **131 tests**, green on Python 3.11–3.13. No network, no key, no cost. 21 of them drive a real LangGraph graph, and 10 the E2 probe's provider switch. |
| Real execution | **6 observations** submitted to `https://api.neomundi.io` and 6/6 read back as persisted, from a real LangChain chain driving a real local LLM. See [`evidence/`](evidence/). |
| Measurement version | Production serves **3.5.0**, which `neomundi` 2.2.0 verified on live evidence on 2026-11-26. Every `Outcome` records the version that served it; the **SDK** warns when that version is not one it verified, and this handler adds no second warning. See [LIMITATIONS.md](LIMITATIONS.md) §1. |
| Maturity | **Beta.** The callback surface is stable; the package is new. |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from any score. It is short, and it is not marketing.

How this was built, what broke along the way and what it cost: [MISSION_REPORT.md](MISSION_REPORT.md). Why it is worth paying for: [VALUE.md](VALUE.md).

## Reference

### `NeoMundiCallbackHandler`

| Parameter | Default | Meaning |
|---|---|---|
| `client` | — | An existing `neomundi.NeoMundiClient`. Mutually exclusive with the two below. |
| `api_key`, `base_url` | — | Build a client here instead. Both required: the SDK never assumes a host. |
| `sample_rate` | `1.0` | Fraction of runs submitted. Deterministic in the run id. |
| `submit` | `True` | `False` measures locally and opens no socket. |
| `mode` | `"OBS"` | Measurement mode passed through to the API. |
| `metadata` | `None` | Merged into the observation's metadata. |
| `capture_prompt` / `capture_response` | `True` | Set `False` to keep content in your process. |
| `on_outcome` | `None` | Called with each `Outcome`. Its own exceptions are caught. |
| `max_outcomes` | `256` | Bound on retained history. |
| `raise_errors` | `False` | `True` re-raises instead of reporting. For debugging only. |

### `Outcome`

`run_id`, `status`, `submitted`, `request_id`, `latency_ms`, `token_count`, `model_name`, `model_source`, `measurement_version`, `reason`, `error_type`.

`request_id` is the **only** reliable correlation key against the API. `run_id` is LangChain's; the server never stores it as an identity. `error_type` carries the exception class name and never its message, which could contain a prompt.

`model_name` is the model the provider says **served** the call when LangChain's result carries it (`model_source == "served"`), and the one you **asked for** otherwise (`"asked"`). See [LIMITATIONS.md](LIMITATIONS.md) §4.

## Running the tests

```bash
cd integrations/langchain
pip install -e ".[dev]"
pytest
```

The examples drive a local Ollama model, which is **optional** and not a
dependency of the package — the handler is provider-agnostic. To run them:

```bash
pip install -e ".[dev,examples]"
```

Offline by design: every test goes through `httpx.MockTransport`, and the base URL is `https://example.invalid` (RFC 2606) so a forgotten mock fails DNS rather than reaching a server.

To reproduce the real-execution proof — **this spends money**:

```bash
python scripts/real_execution_proof.py --dry-run     # free
python scripts/real_execution_proof.py --max-billed 10
```

## License

Apache-2.0. See [LICENSE](../../LICENSE).

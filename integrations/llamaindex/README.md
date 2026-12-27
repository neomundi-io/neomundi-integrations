<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# LlamaIndex × NeoMundi

**One instrumentation on LlamaIndex's dispatcher, and every LLM call of your RAG pipeline becomes a signed, verifiable measurement — with its retrieved nodes attached.**

**[Quickstart](#quickstart)** · **[What it refuses to do](#refusals)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limitations](LIMITATIONS.md)** · **[Cost](#what-it-costs)**

</div>

> **Evidence level E2 · maturity experimental.** 55 offline tests, and three
> real model calls in a LlamaIndex query engine, measured and re-read as
> persisted on 2026-12-11 (measurement 3.8.0).

---

## What this is

`llamaindex-neomundi` attaches to LlamaIndex's instrumentation dispatcher —
the place LlamaIndex documents for third-party observability — and drives the
`neomundi` SDK's `client.trace()` around each LLM call: chat, completion, and
streams after their last chunk, whether you call the LLM yourself or a query
engine, chat engine or agent does. The nodes your retriever returned travel
with the call as RAG context. It reimplements nothing of the SDK.

## What it is not

- **Not an evaluator.** It transports measurements; it does not interpret them.
- **Not a tracer.** There is no trace-only route: closing a measurement is a billed observation.
- **Not a truth checker.** NeoMundi verifies integrity and authenticity, not whether an answer was true.

## Install

```bash
pip install llamaindex-neomundi
```

For a source installation, use this command instead.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git#subdirectory=integrations/llamaindex"
```

It depends on `llama-index-core` (0.12 to 0.14) and `neomundi` 2.2 or later —
never on the `llama-index` meta-package, which would pull a provider.

## Quickstart

```python
neomundi = NeoMundiInstrumentation(api_key=..., base_url="https://api.neomundi.io").instrument()
answer = index.as_query_engine().query(question)
print(neomundi.last_outcome.request_id)  # your correlation key
```

### Without a key, first

`NeoMundiInstrumentation()` with no client captures and **prepares**; it opens
no socket. The example runs a real query engine on `llama-index-core` alone:

```bash
python examples/00_five_minutes_no_key.py
```

Output (the millisecond figure varies):

```
NeoMundi: 2 LLM call(s) seen. Local only -- nothing left this process.
  ready to measure    stand-in, 50 tokens, 0 ms
  cannot be measured  no token count was reported, and none is invented
prepared payload: {'token_count': 50, 'latency_ms': ..., 'model_name': 'stand-in', 'prompt_length': 267, 'response_length': 31, 'mode': 'OBS', 'source_type': 'llm', 'rag_context_count': 2, 'metadata_keys': ()}
```

The first call uses a stand-in LLM that *declares* a usage block, shaped like
an OpenAI-compatible provider's; the second uses LlamaIndex's `MockLLM`, which
reports none, and is refused. **Nothing in that output is a measurement.**

## Refusals

| situation | outcome | submitted |
|---|---|---|
| the response reports no token count | `not_submitted_no_token_count` | no — nothing is estimated |
| your LLM call raised, or its stream broke | `not_submitted_application_error` | no |
| the NeoMundi API is unreachable, refuses, or answers garbage | `not_submitted_transport_error` | attempted; your query is untouched |
| `sample_rate` excluded the run | `skipped_sampling` | no socket opened |
| no client, or `submit=False` | `not_submitted_local_only` | no |
| a defect in this package | `not_submitted_internal_error` | no; reported, never raised |

A `chat()` that LlamaIndex runs through the same LLM's `complete()` is **one**
interaction: the inner call, closest to the provider, is measured, once.

## What it costs

🔴 **Every submitted observation is a billed measurement.** `sample_rate`
(default `1.0`) is the control: the decision is deterministic in the root
span of the call, so every LLM call of one query is in or out together.
`uninstrument()` is the kill switch. Wire it up for free first, with no client.

## Honest status

| | |
|---|---|
| Offline test suite | 55 tests, green on Python 3.11–3.13 in CI; run by hand on `llama-index-core` 0.12.0 and 0.14.26 |
| Real execution | E2: 3 real calls (local Ollama model through `OpenAILike`), 3/3 re-read as persisted |
| Maturity | experimental |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from any score.

## License

Apache-2.0. See [LICENSE](../../LICENSE).

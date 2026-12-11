# Known limitations

Each item was measured rather than assumed, on `llama-index-core` 0.12.0 and
0.14.26, on 2026-12-11. Read this before drawing a conclusion from any score.

---

## 1. Evidence level E2, on one provider shape

On 2026-12-11, three questions were answered by a real `VectorStoreIndex`
query engine with a real model: `OpenAILike` pointed at a local Ollama server
(`llama3.2:3b`). Each LLM call was timed from LlamaIndex's own span events,
its count read from the provider's `usage`, submitted through the SDK client,
and re-read as persisted at measurement 3.8.0
(`evidence/e2_qualification_20261211T170128Z.json`). A MockLLM call with no
usage was refused by name and not billed.

**Not exercised:** a hosted provider (OpenAI, Anthropic, Gemini...), whose
response objects may carry usage differently; streaming; agents and
multi-call pipelines; a real embedding model. The offline suite covers those
shapes, not a real run.

## 2. The token count comes from the provider's response, and many are silent

The count is read where LlamaIndex's own `TokenCountingHandler` reads it:
`raw["usage"]` or `raw["usage_metadata"]`, else `additional_kwargs`. When
none is there, **nothing is submitted** — where that handler would fall back
to a tokenizer estimate. LlamaIndex's `MockLLM` reports nothing, and so may a
provider integration that drops the usage block, or a stream whose last chunk
carries no usage (OpenAI only sends it with `stream_options.include_usage`).
Those calls are refused, with `not_submitted_no_token_count`.

## 3. Nested calls: the inner one is measured

A `CustomLLM`'s `chat()` calls its own `complete()`: two start events for one
provider call. Only the inner, closest to the provider, is measured. So for
such an LLM **the prompt submitted is the formatted completion prompt** (role
prefixes included), not your chat messages — it is what the provider received.
Chat-native LLMs (OpenAI, Anthropic, ...) are not nested this way.

## 4. Which model is named

The model the provider says served the call (`raw["model"]`) wins; otherwise
the model the LLM was configured with. On `llama-index-core` 0.12 the start
event carries the LLM's fields (`model`), on 0.14 its metadata
(`model_name`); both are read. LlamaIndex's placeholder `"unknown"` is treated
as no name at all.

## 5. Submission happens inside your call

The measurement is submitted when the LLM's end event fires, on the thread of
your call: your call returns after the NeoMundi round trip. The **reported
latency** is measured before that round trip and does not include it (a test
holds this with a 400 ms API). Lower `sample_rate` if the added wall time
matters.

## 6. Every measurement is billed

There is no trace-only route. Rate limits answered by the API (HTTP 429) are
reported as `not_submitted_transport_error`; the SDK does not retry, by
design, because the route is not idempotent.

## 7. What is not measured at all

- Embedding calls, rerankers and retrievers on their own: only LLM calls.
- Agent tool calls, except the LLM calls the agent makes.
- Async-only events emitted through `aevent` by third-party code; LlamaIndex's
  own LLM wrappers emit synchronously, sync and async calls alike.
- **Truth.** NeoMundi verifies the integrity and authenticity of a record. It
  does not verify that the answer was correct.

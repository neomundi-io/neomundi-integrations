# Known limitations

Each item was measured rather than assumed, on `dify_plugin` 0.11.1, on
2026-12-11. Read this before drawing a conclusion from any measurement.

---

## 1. Evidence level E1: no real measurement yet

32 offline tests: the measuring core against a recorded transport, and the
plugin's own YAML files and tool class loaded with `dify_plugin`'s models.
**No call has been submitted to the real API from this plugin**, and it has not
yet run inside a Dify server. Reaching that is the E2 step, with the service
verification account.

## 2. Dify may hand over an ESTIMATED token count, and the plugin cannot tell

The plugin reads the count the workflow maps, normally the LLM node's
`usage.total_tokens`. That number is not always the provider's: in
`dify_plugin` 0.11.1, the OpenAI-compatible model base
(`interfaces/model/openai_compatible/llm.py`, around line 765) **falls back to
a GPT-2 tokenizer estimate** when the provider's response carries no
`completion_tokens`, and the LLM node publishes the result in the same field.

The n8n connector refuses an estimate because n8n names it differently
(`tokenUsageEstimate`). Dify does not, so this plugin **cannot** refuse it: a
measurement of a provider that reports no usage rests on Dify's estimate.
Prefer providers that return a usage block.

## 3. The latency is Dify's, in seconds

`usage.latency` is measured by Dify around the model invocation and published in
seconds; the plugin converts it to milliseconds and never adjusts it. It
includes Dify's own overhead around the provider call.

## 4. The key is not checked when saved

The only authenticated route is a billed measurement, so saving a credential
does not call the API. A wrong key surfaces on the first submitted measurement
as `not_submitted_transport_error` with HTTP 401 — the key is scrubbed from the
message.

## 5. One call per tool node

The tool measures the call you map. An Agent node's inner model calls, or the
calls of an iteration, are measured only if you map each one to a tool node.

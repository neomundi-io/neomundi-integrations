# Known limitations

Each item was measured rather than assumed, on `dify_plugin` 0.11.1, on
2026-12-11. Read this before drawing a conclusion from any measurement.

---

## 1. Evidence level E2 — and what it does not cover

33 offline tests, and on 2026-12-11 three real model calls (local Ollama,
`llama3.2:3b`, provider usage block) measured through the plugin's own tool
class and transport, submitted to production and re-read as persisted at
measurement version 3.8.0 (0.09 CHF, `evidence/`).

**Not exercised: a Dify server.** The tool class ran in its own process with
`dify_plugin` 0.11.1's runtime objects, and the packaged plugin starts and
registers under Dify's install test (`Dify package` workflow) — but no workflow
has yet run it inside Dify Community Edition or Dify Cloud, so Dify's own
parameter mapping and credential storage are not covered.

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

## 4. A plugin process must not share an SDK client created before it

Importing `dify_plugin` applies gevent's `monkey.patch_all`. Inside Dify this is
harmless (each plugin runs in its own process), but a test harness that imports
the plugin next to an HTTP client created earlier breaks that client; the E2
probe paid this once and now runs the tool in a child process.

## 5. The key is not checked when saved

The only authenticated route is a billed measurement, so saving a credential
does not call the API. A wrong key surfaces on the first submitted measurement
as `not_submitted_transport_error` with HTTP 401 — the key is scrubbed from the
message.

## 6. One call per tool node

The tool measures the call you map. An Agent node's inner model calls, or the
calls of an iteration, are measured only if you map each one to a tool node.

# Limitations

## 1. Evidence level E2 — and what it does not cover

43 offline tests run the component with LangFlow's own classes (`lfx` 1.14)
and check that LangFlow's own folder loader builds it. On 2026-12-11, three
real model calls (`ChatOpenAI` on a local Ollama server, `llama3.2:3b`) were
made, timed and measured by the component, submitted through its own
transport, and re-read as persisted at measurement version 3.8.0 (0.09 CHF,
`evidence/`).

**Not exercised: a LangFlow server.** The component ran in-process; no flow
has yet run it inside LangFlow's server or desktop app.

## 2. The latency is the component's, not the provider's

LangFlow puts no latency on the messages a flow can read, so the component
times its own call to the model: network, provider queue and generation. It is
not the provider's server-side time.

## 3. One call, no streaming

The component calls the model once, without streaming, and does not run tools.
It measures a plain model call; an agent's internal calls are not measured.

## 4. Providers that report no usage are refused

The token count comes only from the provider's usage metadata, read by
LangFlow. A provider or proxy that returns none is refused by name
(`not_submitted_no_token_count`): the component never counts tokens itself.

## 5. Not yet in LangFlow's bundles

Today it loads from a components folder (`LANGFLOW_COMPONENTS_PATH`) with the
package installed from source. A submission to LangFlow's bundles is the next
step.

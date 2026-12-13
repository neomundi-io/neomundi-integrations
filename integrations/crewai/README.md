# `crewai-neomundi`

> 🟢 **New here? Start with [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** It is the **single source of truth** for the whole path: exact versions, executable commands, measured outputs, the common errors — and 🔴 **which steps are still blocked, and why**.

> **Evidence level E2 · maturity experimental**
> 32 offline tests, and three real model calls (a local Ollama model through
> `crewai.LLM`) measured and re-read as persisted on 2026-12-11.

Measure the model calls of a **CrewAI** crew with NeoMundi, over OpenTelemetry.

## Install

Install it from this repository until its first release lands on the index:

```sh
pip install 'git+https://github.com/neomundi-io/neomundi-integrations.git#subdirectory=integrations/crewai'
```

This pulls `otel-neomundi` and `crewai` from PyPI as dependencies.

```python
from opentelemetry.sdk.trace import TracerProvider
from otel_neomundi import NeoMundiSpanProcessor
from crewai_neomundi import listen

provider = TracerProvider()
processor = NeoMundiSpanProcessor(submit=False, tracer_provider=provider)
provider.add_span_processor(processor)
mailbox = listen(processor, tracer_provider=provider)
```

### Where a real key comes from

**Ask for one at <https://neomundi.io/contact-us/>** — verified reachable, and
the only route this page states. ⚠ It is **not** a claim that no other route
exists; it is the one we can point you to today.

🟢 **You do not need one to evaluate this package.** The offline test suite
needs no credential, and the evidence committed in `evidence/` can be checked
without an account.


`submit=False` needs **no key** and **opens no socket**. Start there.

---

## 🔴 Why this layer emits the span itself

**Measured on 2026-11-29**, a real crew against a local stub provider:

| | |
|---|---|
| spans received by the **application's** tracer provider | 🔴 **0** |
| `gen_ai.*` attributes received | 🔴 **0** |

CrewAI carries OpenTelemetry as a hard dependency and declares **more than
twenty** `gen_ai.*` attributes — but it builds its **own** tracer provider and
never calls `set_tracer_provider`. Its tracing path is also credential-gated.

> Without a GenAI span, `otel-neomundi` refuses every interaction with
> `not_submitted_no_genai_span` — *"nothing was observed"*. **So this package
> emits the span.**

That makes it more than a thin adapter: it is the **first GenAI-conventional
instrumentation of CrewAI that reaches your own OpenTelemetry pipeline**.

## 🔴 What it will never tell you: the served model

CrewAI publishes the **requested** model on its events. `event.response` is
plain text. **The served model is nowhere.**

So `gen_ai.request.model` carries the requested model, and
**`gen_ai.response.model` is deliberately absent**. Setting the requested model
there would read as a provider attestation — the most expensive kind of wrong
measurement. A test guards this.

## What stays in `otel-neomundi`

The `Outcome`, the closed set of refusals, the decision, the submission and the
model-to-tool join. **None of it is copied here.**

## Double instrumentation is refused at wiring time

If CrewAI already writes spans into the provider you pass, `listen()` **raises**
rather than produce `not_submitted_ambiguous_spans` — the right refusal, but a
lost measurement.

## What it refuses

- the **served model**, never asserted;
- a token count read from a span — only the total the provider returned;
- `gen_ai.usage.total_tokens` on the span: the OTel convention **defines no such
  attribute**;
- a second model call while one is pending — refused, and `mailbox.refused`
  counts them;
- deferred close is **not** requested, unlike `adk-neomundi`: the span is ours.

## Read before concluding

[`LIMITATIONS.md`](LIMITATIONS.md) — what E2 covers here, and the six things this
package does not establish.

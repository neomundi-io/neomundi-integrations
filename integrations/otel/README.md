<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# OpenTelemetry × NeoMundi

> 🟢 **New here? Start with [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** It is the **single source of truth** for the whole path: exact versions, executable commands, measured outputs, the common errors — and 🔴 **which steps are still blocked, and why**.

**Measure the model calls your application already traces — one span processor next to your exporters, the latency your trace already observed, and the NeoMundi `request_id` written back into the same trace.**

**[Quickstart](#quickstart)** · **[What it refuses to do](#refusals)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limitations](LIMITATIONS.md)** · **[Cost](#what-it-costs)**

</div>

---

> **Evidence level: E2 — measured against production.** Four real
> observations on 2026-11-26, each re-read from the API as persisted,
> served `measurement_version 3.5.0`. Two further phases were refused on
> real spans and billed nothing. Earlier text said E1; that was true until
> the qualification ran. The window that built it had no NeoMundi
> service verification key. The suite drives the real `openai` client, the
> real contrib openai-v2 instrumentation and the real OpenTelemetry SDK
> through mock transports. See [LIMITATIONS.md §9](LIMITATIONS.md#9-evidence-level-e2--and-what-e2-does-not-say).

## What this is

`NeoMundiSpanProcessor` is an OpenTelemetry `SpanProcessor`. You add it to
the tracer provider your application already uses. Around a model call you
want measured, you open an interaction and declare the token count your
provider returned; the processor finds the GenAI span your instrumentation
produced inside it, takes its latency, model and trace identity, and
submits to NeoMundi's `POST /v1/govern` through the `neomundi` SDK. The
`request_id` is then set on a `neomundi.interaction` span in the **same
trace**, which your exporter ships to your backend.

## What it is not

- **Not a way to measure spans on their own.** A span's `gen_ai.usage.*` is written by an instrumentation, and we measured one that replaces the provider's count with an estimate while the span looks the same. A span's count is **never** submitted ([LIMITATIONS §1](LIMITATIONS.md#1-a-spans-token-count-is-never-measured--and-that-is-the-design)).
- **Not zero-touch.** One `with` block per measured call, to declare the count.
- **Not an instrumentation.** It reads the GenAI span of whichever instrumentation you run; it installs none.
- **Not a tracer, evaluator or truth checker.** Every submission is a billed measurement; NeoMundi verifies integrity and authenticity, not whether an answer was true.

## Install

```bash
pip install otel-neomundi
```

Python ≥ 3.11. Depends on `opentelemetry-sdk>=1.45.2,<2.0` and
`neomundi>=2.1.0,<3.0`. If you use the contrib openai-v2 instrumentation,
pin `opentelemetry-util-genai>=1.1b0,<1.2` — the latest release breaks its
import ([LIMITATIONS §6](LIMITATIONS.md#6-the-latest-contrib-instrumentation-does-not-import-as-pip-installs-it)).


🔴 **`pip install` does not ship `examples/`, `notebooks/` or `evidence/`.** Measured on 2026-12-01 against the eight published wheels: each ships its package and its metadata, and **none** carries those directories. They live in the repository — [`integrations/otel/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/otel) — so every path this page states relative to them is a repository path, not a file your install contains.
## Quickstart

⚠ **A wiring sketch, not a runnable program.** It assumes your own `tracer_provider` and your own provider `client`, and a real key. **The block that runs on a bare install is just below.**

```python
processor = NeoMundiSpanProcessor(
    api_key=..., base_url="https://api.neomundi.io", tracer_provider=tracer_provider
)
tracer_provider.add_span_processor(processor)  # next to your exporters

with processor.interaction() as interaction:
    reply = client.chat.completions.create(model=..., messages=...)
    # The count the PROVIDER returned -- or None if it returned none.
    interaction.declare(token_count=reply.usage.total_tokens if reply.usage else None)

print(interaction.outcome.status, interaction.outcome.request_id)
```

### Runnable as published — no key, no provider, no network

🟢 **Needs nothing but `pip install otel-neomundi`.** The GenAI span is written
by hand here, so the block does not need an instrumentation either; any
instrumentation's GenAI span works the same way.

```python
from opentelemetry.sdk.trace import TracerProvider

from otel_neomundi import NeoMundiSpanProcessor

tracer_provider = TracerProvider()
processor = NeoMundiSpanProcessor(submit=False, tracer_provider=tracer_provider)
tracer_provider.add_span_processor(processor)

with processor.interaction() as interaction:
    # Where your model call goes. This hand-written GenAI span stands in for it.
    with tracer_provider.get_tracer("quickstart").start_as_current_span(
        "chat",
        attributes={"gen_ai.operation.name": "chat", "gen_ai.provider.name": "example"},
    ):
        pass
    # The count the PROVIDER returned -- or None if it returned none.
    interaction.declare(token_count=14)

outcome = interaction.outcome
print(outcome.status)
print(outcome.token_count, outcome.token_source)
print(outcome.reason)
```

It prints exactly this:

```
not_submitted_local_only
14 caller_declared
submit=False: nothing left the process
```

### Where a real key comes from

**Ask for one at <https://neomundi.io/contact-us/>** — verified reachable, and
the only route this page states. ⚠ It is **not** a claim that no other route
exists; it is the one we can point you to today.

🟢 **You do not need one to evaluate this package.** The offline test suite
needs no credential, and the evidence committed in `evidence/` can be checked
without an account.


Free first: `NeoMundiSpanProcessor(submit=False, tracer_provider=...)`
needs no key, opens no socket, and tells you which of your calls would be
measured. Runnable, offline: [`examples/01_offline_interaction.py`](examples/01_offline_interaction.py)
and the [notebook](notebooks/quickstart.ipynb).

## Refusals

Every interaction ends with an `Outcome` and an explicit status. Nothing is
submitted, and nothing is billed, when:

| Status | Why |
|---|---|
| `not_submitted_no_token_count` | nothing declared — **even if the span carries `gen_ai.usage.*`** |
| `not_submitted_invalid_token_count` | the declared count is not a positive integer |
| `not_submitted_no_genai_span` | no GenAI span inside the interaction, or the processor is on another provider |
| `not_submitted_ambiguous_spans` | several GenAI spans: which call is meant is not guessed |
| `not_submitted_unsupported_operation` | not chat / text completion / generate content, or no operation name |
| `not_submitted_application_error` | your block raised (re-raised unchanged), or the span status is `ERROR` |
| `not_submitted_no_latency` | the span has no usable start and end |
| `skipped_sampling` / `not_submitted_local_only` | `sample_rate` excluded it / `submit=False` |
| `not_submitted_transport_error` | the API was unreachable — your call was not affected |

No exception from this package reaches your application. Outcomes carry no
prompt, response or key — only lengths and identifiers.
[`examples/02_refusals.py`](examples/02_refusals.py) shows each one on a real span.

## Recipes: Fiddler, ValidMind, Credo AI, Pydantic AI and Semantic Kernel — E1 offline, no new package

🔴 **E1 offline, and only that.** Each recipe runs the real client libraries
against **HTTP stubs on 127.0.0.1**, or — for Pydantic AI — against a model
that is itself a local function, no network at all. What it establishes is
what the client **emits**; what Fiddler, ValidMind or Credo AI **accept,
display or index** is not established — that needs an account on each, which
this library does not have. The integration's own E2 (below) says nothing
about any of the three. Pydantic AI needs no such caveat: there is no
platform on its side to accept, display or index anything — it is the
agent framework making the measured call, not a destination for the
measurement.

### Fiddler, through its OTLP ingestion

Fiddler ingests OpenTelemetry over OTLP/HTTP, so this package needs nothing
new: add Fiddler's exporter next to the backend you already run, and
`neomundi.request_id` lands on the `neomundi.interaction` span in **both**,
in the same trace as the GenAI span.

One gap, and it is the application's to close: Fiddler documents
`fiddler.span.type` (`chain | tool | llm | agent`) as required **on every
span**, and neither the instrumentation nor this package sets it. A ten-line
`SpanProcessor` in the application does —
[`examples/03_fiddler_recipe.py`](examples/03_fiddler_recipe.py) runs both
configurations and prints eight checks:

| | configuration A, as published | B, plus `FiddlerSpanType` |
|---|---|---|
| F1–F7 (measured, `/v1/traces`, headers, `application.id`, `request_id` in both backends, one trace) | 7/7 PASS | 7/7 PASS |
| F8 `fiddler.span.type` valid on every span | **FAIL** | PASS |

```sh
pip install -e ".[examples]"          # includes the OTLP/HTTP exporter
python examples/03_fiddler_recipe.py  # exit 0 = A fails F8 only, B passes all
```

Covered in CI by `tests/test_recipes.py`.

### ValidMind, through its official SDK

The `Outcome` already carries the three references a model-validation record
needs: `request_id`, `trace_id` and `measurement_version`. The official
`validmind` SDK attaches them with one custom test, and the model is chosen
by `vm.init(model=...)`, which the SDK sends as the `X-MODEL-CUID` header:

```python
@vm.test("neomundi.ProvenanceRecord")
def provenance_record(request_id, trace_id, measurement_version, status):
    """Attach a NeoMundi measurement to the model's validation record."""
    row = dict(
        request_id=request_id,
        trace_id=trace_id,
        measurement_version=measurement_version,
        status=status,
    )
    return [row], status == "submitted"


vm.tests.run_test(
    "neomundi.ProvenanceRecord",
    params={
        "request_id": outcome.request_id,
        "trace_id": outcome.trace_id,
        "measurement_version": outcome.measurement_version,
        "status": outcome.status,
    },
).log()
```

[`examples/04_validmind_recipe.py`](examples/04_validmind_recipe.py) measures
one interaction offline, attaches it to two fictitious models, and prints what
the stub received: **8/8 criteria held** with `validmind` 2.15.0.

```sh
pip install -e ".[examples]" validmind==2.15.0
python examples/04_validmind_recipe.py   # exit 0 = 8/8
```

⚠ `validmind` is **not** in this package's extras — it is heavy and nothing
here depends on it — so **CI skips this recipe's test**; it is replayed by
hand with the command above. ⚠ The SDK also sends the **list of installed pip
packages** with every result. See
[LIMITATIONS §10](LIMITATIONS.md#10-fiddler-and-validmind-recipes-e1-offline-only).

### Credo AI, through its official SDK

The same `request_id`, `trace_id` and `measurement_version` — plus a sha256 of
the full persisted record — become a text evidence attached to an **existing**
Credo AI use-case control requirement, through the official `pycredoai` SDK.
The full record is also attached as a `.json` file evidence on the same
control, and the same reference is checked separately on a **model**:

```python
from credoai import CredoAI
from credoai.models import ControlEvidenceCreate, TextData

client = CredoAI(api_key=credo_key, tenant=tenant)
text = (
    f"NeoMundi evidence -- request_id={record['request_id']}; "
    f"trace_id={record['audit']['trace_id']}; "
    f"measurement_version={record['audit']['measurement_version']}; "
    f"record_sha256={sha256(record_bytes)}"
)
client.use_case_evidence.create_use_case_control_evidence(
    use_case_id,
    control_id,
    ControlEvidenceCreate(control_requirement_id=control_requirement_id, data=TextData(value=text)),
)
```

[`examples/05_credoai_recipe.py`](examples/05_credoai_recipe.py) runs this
against a local stub and prints **13/13 criteria held** with `pycredoai`
1.5.1, covering: the use-case control evidence, the full record as a file
evidence, a questionnaire-question evidence, a use-case custom field, the
same two on a model, a free `metadata=` field silently dropped by the SDK,
an unnamed file refused client-side, and a successful read-back.

```sh
pip install -e ".[examples]" pycredoai==1.5.1
python examples/05_credoai_recipe.py   # exit 0 = 13/13
```

⚠ `pycredoai` is **not** in this package's extras — it is a niche SDK and
nothing here depends on it — so **CI skips this recipe's test**; it is
replayed by hand with the command above. See
[LIMITATIONS §11](LIMITATIONS.md#11-credo-ai-recipe-e1-offline-only).

### Pydantic AI, through its own instrumentation — no adapter at all

Pydantic AI's own instrumentation follows the OpenTelemetry Semantic
Conventions for Generative AI exactly: `gen_ai.operation.name` is `"chat"`,
the same value this package already recognises from every other
instrumentation it supports. Set `agent.instrument = InstrumentationSettings(tracer_provider=...)`,
add `NeoMundiSpanProcessor` to the same provider, and it reads a Pydantic AI
span with zero adaptation code — the only recipe here that needs none.

[`examples/06_pydantic_ai_recipe.py`](examples/06_pydantic_ai_recipe.py) runs
two configurations and prints the difference a single line makes:

| | configuration A, estimate declared as a count | B, the provider's own count |
|---|---|---|
| Model | offline estimate (`TestModel`-shaped) | reports what a real provider's response would carry |
| `interaction.declare(token_count=...)` | `None` — nothing to declare honestly | the provider's `input_tokens + output_tokens` |
| Outcome | `not_submitted_no_token_count` — refused | `submitted`, with a `request_id` |

```sh
pip install -e ".[examples]"             # pydantic-ai is already in this extra
python examples/06_pydantic_ai_recipe.py # exit 0 = A refuses honestly, B measures
```

### Microsoft Semantic Kernel, through its own instrumentation — no adapter

Semantic Kernel's own model-diagnostics instrumentation
(`SEMANTICKERNEL_EXPERIMENTAL_GENAI_ENABLE_OTEL_DIAGNOSTICS=true`) follows
the same conventions: `gen_ai.operation.name` is `"chat"`, `gen_ai.system`
and `gen_ai.usage.*` are set from the connector's own `CompletionUsage`,
never estimated. One wiring detail matters here and nowhere else in this
file: Semantic Kernel's tracer binds to the global OpenTelemetry provider
at **import time**, so `trace.set_tracer_provider(...)` must run before its
diagnostics module is first imported — set it after, even one line later,
and every span silently goes to the no-op default. The recipe measured this
directly before fixing it; see its docstring.

[`examples/07_semantic_kernel_recipe.py`](examples/07_semantic_kernel_recipe.py)
runs two configurations:

| | configuration A, usage never populated | B, the provider's own count |
|---|---|---|
| Connector | forgets `metadata["usage"]` | sets it to a real-shaped `CompletionUsage` |
| `interaction.declare(token_count=...)` | `None` — nothing to declare honestly | the provider's `input_tokens + output_tokens` |
| Outcome | `not_submitted_no_token_count` — refused | `submitted`, with a `request_id` |

```sh
pip install -e ".[examples]"                # semantic-kernel is already in this extra
python examples/07_semantic_kernel_recipe.py # exit 0 = A refuses honestly, B measures
```

## What it costs

🔴 **Every submitted observation is a billed measurement** (0.030 CHF on
TIER_03). A span alone is never billed; only an interaction with a declared
count. `sample_rate` (default `1.0`) is deterministic in the trace id.
**Kill switch:** `processor.sample_rate = 0.0`, immediate.

## Honest status

| | |
|---|---|
| Offline test suite | 109 tests, green on Python 3.12 / Linux locally (the ValidMind and Credo AI recipe tests skip where their SDK is absent, CI included); CI runs 3.11–3.13 on Linux, macOS, Windows |
| Real execution | **E2** — 4 observations submitted against production, 4 re-read as persisted, `measurement_version 3.5.0`, 0.12 CHF (2026-11-26) |
| Maturity | beta |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from any score.

## License

Apache-2.0. See [LICENSE](../../LICENSE).

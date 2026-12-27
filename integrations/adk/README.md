# adk-neomundi

> 🟢 **New here? Start with [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** It is the **single source of truth** for the whole path: exact versions, executable commands, measured outputs, the common errors — and 🔴 **which steps are still blocked, and why**.

Measure the model calls of a **Google ADK** agent with NeoMundi, over the
OpenTelemetry spans ADK already emits.

> 🟢 **Published on PyPI since 2026-11-28** — [`adk-neomundi`](https://pypi.org/project/adk-neomundi/) · **evidence level
> `E2`** since 2026-11-30: four real model calls, 4/4 re-read as persisted.
> ⚠ **Read [`LIMITATIONS.md`](LIMITATIONS.md) §1 before quoting any of it**, and
> in particular that those four observations are **not third-party verifiable
> today**.

## What it is, and what it is not

🔴 **This package is deliberately thin.** It is **two ADK callbacks and a
one-slot mailbox**. The span processor, the `Outcome`, the parentage, the closed
set of refusals, the deferred close and the model-to-tool join all live in
[`otel-neomundi`](../otel/README.md) and are **imported**.

⚠ **Why that matters**: none of those pieces knows anything about Google. A
copy of them in a package named `adk-neomundi` would make the next host pay for
it twice.

## Install

```sh
pip install adk-neomundi
```

🟢 **Published on PyPI since 2026-11-28** —
[`adk-neomundi`](https://pypi.org/project/adk-neomundi/). The two conditions this
page used to list are met: `otel-neomundi` 0.2.0 is published, and the
`Private :: Do Not Upload` classifier was removed in its activation commit.

⚠ **This section said « Install: you cannot, yet » until 2026-11-30**, two days
after the package reached the index — while the manifest beside it already said
`published_on: pypi`. 🔴 **A page that tells a reader to go away is the most
expensive kind of stale documentation**, and `check_conformance.py` could not
catch it: it refuses a copyable `pip install` when the manifest says
`published_on: none`, and never the reverse.


🔴 **`pip install` does not ship `examples/`, `notebooks/` or `evidence/`.** Measured on 2026-12-01 against the eight published wheels: each ships its package and its metadata, and **none** carries those directories. They live in the repository — [`integrations/adk/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/adk) — so every path this page states relative to them is a repository path, not a file your install contains.
## Use

⚠ **A wiring sketch, not a runnable program.** Measured on a bare `pip install adk-neomundi`: it raises `NameError` on `LlmAgent`, which the page does not import, and on `validate_address`, which is your own tool. **The block that runs as published is just below**, and the fuller example is [`examples/measure_an_agent.py`](https://github.com/neomundi-io/neomundi-integrations/blob/main/integrations/adk/examples/measure_an_agent.py) — 🔴 **in the repository, not in the wheel.**

```python
from opentelemetry.sdk.trace import TracerProvider
from otel_neomundi import NeoMundiSpanProcessor, join
from adk_neomundi import callbacks

provider = TracerProvider()
# Start here: submit=False needs no key and opens no socket.
processor = NeoMundiSpanProcessor(submit=False, tracer_provider=provider)
provider.add_span_processor(processor)

before, after, mailbox = callbacks(processor)

agent = LlmAgent(
    name="validator",
    model="gemini-3.5-flash-lite",
    tools=[validate_address],
    before_model_callback=before,
    after_model_callback=after,
)
```

### Runnable as published — no key, no provider, no network

🟢 **Needs nothing but `pip install adk-neomundi`.** 🔴 **And it produces no observation — deliberately.** There is no key-free path that yields an `Outcome` here: that needs a real model turn behind a real ADK agent, which is a billed call and a decision. What this block establishes is the wiring, and it prints its state.

⚠ **`turns refused` is the number to watch later**: non-zero means model turns ran **unmeasured**, because a previous interaction was still pending.

```python
from opentelemetry.sdk.trace import TracerProvider
from otel_neomundi import NeoMundiSpanProcessor

from adk_neomundi import callbacks

tracer_provider = TracerProvider()
# submit=False needs no key and opens no socket.
processor = NeoMundiSpanProcessor(submit=False, tracer_provider=tracer_provider)
tracer_provider.add_span_processor(processor)

before, after, mailbox = callbacks(processor)

print("callbacks ready  :", callable(before) and callable(after))
print("mailbox empty    :", not mailbox.pending)
print("turns refused    :", mailbox.refused)
print("outcomes so far  :", len(processor.outcomes))
print()
print("Wire them onto your agent, then read processor.outcomes after the run:")
print("    agent = LlmAgent(..., before_model_callback=before,")
print("                          after_model_callback=after)")
```

It prints exactly this:

```
callbacks ready  : True
mailbox empty    : True
turns refused    : 0
outcomes so far  : 0

Wire them onto your agent, then read processor.outcomes after the run:
    agent = LlmAgent(..., before_model_callback=before,
                          after_model_callback=after)
```

### Where a real key comes from

**Ask for one at <https://neomundi.io/contact-us/>** — verified reachable, and
the only route this page states. ⚠ It is **not** a claim that no other route
exists; it is the one we can point you to today.

🟢 **You do not need one to evaluate this package.** The offline test suite
needs no credential, and the evidence committed in `evidence/` can be checked
without an account.


The `Outcome` arrives on `processor.outcomes` **after ADK ends its model span**,
which is later than the end of any callback -- that is the whole reason
`close_on_model_span=True` exists.

### Reading the tool result the model consumed

```python
for outcome in processor.outcomes:
    verdict = join(spans, trace_id=outcome.trace_id, model_span_id=outcome.span_id)
    if verdict.joined:
        print(verdict.tool_name, verdict.result)
    else:
        print("refused:", verdict.refusal)  # never a guess
```

🔴 **This needs `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=SPAN_ONLY`.**
⚠ **And that switch puts tool content on spans**: if your tool handles personal
data, so does your telemetry. Decide it on purpose.

⚠ **The value `true` does NOT work for this.** It resolves to `EVENT_ONLY` --
content on the log record, **not** on the span.

Five unrecognized values were reported in
[google/adk-python#8432](https://github.com/google/adk-python/issues/8432).

[Does an empty trace mean the agent said nothing?](docs/TELEMETRY.md)

## What it refuses to do

- submit a token count **read from a span** -- only the one the provider returned;
- measure a **second** model call while one is pending: the mailbox **refuses**,
  and `mailbox.refused` counts it. ⚠ **Read that number**: non-zero means turns
  ran unmeasured;
- defer an interaction in which the **application raised**;
- guess **which** tool result a model call consumed when several are candidates.

## Before you draw a conclusion

Read [`LIMITATIONS.md`](LIMITATIONS.md). Evidence level is **E2**: twenty-three
offline tests, plus **4 real model calls** of a real ADK agent, submitted and
**4/4 re-read as persisted** on 2026-11-30 under `measurement_version` 3.5.0.
Proof: [`evidence/`](evidence/).

🔴 **What E2 does not mean.** Four observations are a qualification record,
not a sample: they establish that the layer measures what it claims, and
**nothing** about model behaviour. ⚠ **Not E3** — nobody outside the team has
reproduced it.

<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# LiteLLM × NeoMundi

> 🟢 **New here? Start with [Getting Started — From Integration to Verifiable Evidence](https://github.com/neomundi-io/neomundi-integrations/blob/main/GETTING_STARTED.md).** It is the **single source of truth** for the whole path: exact versions, executable commands, measured outputs, the common errors — and 🔴 **which steps are still blocked, and why**.

**Measure every completion that goes through LiteLLM — in your application or in the Proxy — with one custom logger, and never a token count the provider did not publish.**

**[Quickstart](#quickstart)** · **[What it refuses to do](#refusals)** · **[Notebook](notebooks/quickstart.ipynb)** · **[Limitations](LIMITATIONS.md)** · **[Cost](#what-it-costs)**

</div>

---

> **Evidence level: E2.** Four real completions, through LiteLLM's
> OpenAI-compatible route to a local Ollama model, were measured on the
> service verification account on 2026-11-26 and re-read from the API as
> persisted: 4/4, served `measurement_version` 3.5.0, 0.12 CHF. Two more
> phases were refused on real calls and billed nothing: LiteLLM's native
> `ollama/` route, whose count cannot be proven to be the provider's, and
> an embedding. Proof: [`evidence/e2_qualification_20261126T094917Z.json`](evidence/e2_qualification_20261126T094917Z.json). See
> [LIMITATIONS.md §9](LIMITATIONS.md#9-evidence-level-e2-on-one-route).

## What this is

`NeoMundiLogger` is a LiteLLM `CustomLogger`. Attached once, it submits each
chat completion LiteLLM reports to NeoMundi's `POST /v1/govern`, with the
latency LiteLLM observed around the call and the token count **the
provider** published. It drives the `neomundi` SDK and reimplements none of
it.

The one thing it adds on top of a plain logger: LiteLLM fills a silent
provider's usage with `0` or with its own tokenizer's estimate, and those
look exactly like a real count. This logger checks each count against the
provider's raw payload and **refuses** what it cannot trace there.

## What it is not

- **Not an evaluator.** It transports measurements; it does not interpret them.
- **Not a tracer.** There is no trace-only route: every submission is a billed observation.
- **Not a truth checker.** NeoMundi verifies integrity and authenticity, not whether an answer was true.
- **Not a cost meter.** LiteLLM's `response_cost` is a price-table value; it is reported, and not sent unless you ask.

## Install

```bash
pip install litellm-neomundi
```

Python ≥ 3.11. Depends on `litellm>=1.111.0,<2.0` and `neomundi>=2.1.0,<3.0`.


🔴 **`pip install` does not ship `examples/`, `notebooks/` or `evidence/`.** Measured on 2026-12-01 against the eight published wheels: each ships its package and its metadata, and **none** carries those directories. They live in the repository — [`integrations/litellm/`](https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/litellm) — so every path this page states relative to them is a repository path, not a file your install contains.
## Quickstart

⚠ **A wiring sketch, not a runnable program.** It assumes a real key and a provider LiteLLM can reach. **The block that runs on a bare install is just below.**

```python
logger = NeoMundiLogger(api_key=..., base_url="https://api.neomundi.io")
litellm.callbacks = [logger]
answer = litellm.completion(model="ollama_chat/llama3.2", messages=messages)
```

### Runnable as published — no key, no provider, no network

🟢 **Needs nothing but `pip install litellm-neomundi`.** `mock_response` is
LiteLLM's own feature: it builds the reply itself, so no provider is called and
nothing leaves the process.

```python
import time

import litellm

from litellm_neomundi import NeoMundiLogger

logger = NeoMundiLogger(submit=False)  # no key: nothing ever leaves the process
litellm.callbacks = [logger]

reply = litellm.completion(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "hi"}],
    mock_response="Hello.",
)

# LiteLLM runs success callbacks on a worker thread; the logger has no flush().
for _ in range(500):
    if logger.last_outcome is not None:
        break
    time.sleep(0.01)

print("LiteLLM reports      :", reply.usage.total_tokens, "tokens")
print("traced to a provider :", logger.last_outcome.status)
print("why                  :", logger.last_outcome.reason)
```

It prints exactly this — 🔴 **and the refusal is the point**: LiteLLM shows you
a number that no provider ever declared.

```
LiteLLM reports      : 30 tokens
traced to a provider : not_submitted_unverified_token_count
why                  : the provider's raw payload is not JSON
```

### Where a real key comes from

**Ask for one at <https://neomundi.io/contact-us/>** — verified reachable, and
the only route this page states. ⚠ It is **not** a claim that no other route
exists; it is the one we can point you to today.

🟢 **You do not need one to evaluate this package.** The offline test suite
needs no credential, and the evidence committed in `evidence/` can be checked
without an account.


Free first: `NeoMundiLogger(submit=False)` needs no key, opens no socket,
and runs every check — so you can see how many of your completions would be
measured before spending anything.

Two lines, no key, and you see it happen: [`examples/03_the_count_you_see.py`](examples/03_the_count_you_see.py)
shows LiteLLM reporting a token count that **no provider published**, and the
logger refusing it.

In the **LiteLLM Proxy**, put an instance in a module and reference it under
`litellm_settings.callbacks` in `config.yaml`. Read
[LIMITATIONS §2](LIMITATIONS.md#2-async-streams-are-never-measured) first:
async streams are refused.

### Which model the measurement names

`Outcome.model_name` is the model the **provider said served the call** when
LiteLLM carries that name — measured in every mode, plain and streamed, sync
and async. `Outcome.model_source` says which it is: `"served"`, or `"asked"`
when the provider named none and the model you requested is kept. 🔴 **Never
a guess.**

This matters behind a gateway, an alias or a fallback, where the model that
answers is not the one you asked for. The measurement carries **one** name,
so the served one replaces the asked one rather than joining it:
[LIMITATIONS §8](LIMITATIONS.md#8-model_name-is-the-model-that-served-the-call-when-litellm-carries-it).

### OVHcloud AI Endpoints

No separate package: OVHcloud AI Endpoints is one of the providers behind
LiteLLM, and this logger attaches to it unchanged. LiteLLM 1.112.2 ships a
native `ovhcloud/` route whose default base URL is
`https://oai.endpoints.kepler.ai.cloud.ovh.net/v1`; OVHcloud documents the
service as OpenAI-compatible, so the `openai/` route pointed at that URL
works too.

```python
import litellm
from litellm_neomundi import NeoMundiLogger

logger = NeoMundiLogger(submit=False)  # free first: no key, no socket to NeoMundi
litellm.callbacks = [logger]

# Plain calls: LiteLLM's native route. Reads OVHCLOUD_API_KEY from the environment.
answer = litellm.completion(model="ovhcloud/Meta-Llama-3_3-70B-Instruct", messages=messages)

# Streams: use the OpenAI-compatible route and ask for the usage chunk.
stream = litellm.completion(
    model="openai/Meta-Llama-3_3-70B-Instruct",
    api_base="https://oai.endpoints.kepler.ai.cloud.ovh.net/v1",
    api_key=ovh_key,
    messages=messages,
    stream=True,
    stream_options={"include_usage": True},
)
```

What the suite proves, offline only
([`tests/test_ovhcloud_recipe.py`](tests/test_ovhcloud_recipe.py)):

| OVHcloud-shaped response | Result |
|---|---|
| `usage` published, native route | `submitted`, with the NeoMundi `request_id` |
| `usage` published, `openai/` route, plain or streamed with `include_usage` | measured |
| no `usage`, `usage` with `prompt_tokens` only, or all zeros | `not_submitted_unverified_token_count`, nothing sent |

🔴 **This is E1: the response shape, not OVHcloud.** No call to OVHcloud was
made. Whether OVHcloud publishes `usage` for every model, and in a stream,
is not established — read
[LIMITATIONS §11](LIMITATIONS.md#11-ovhcloud-ai-endpoints-e1-only-and-the-native-route-refuses-streams)
before relying on it. The `request_id` is where this package stops: it is
the key of the observation in the NeoMundi API. Producing an Evidence Pack
from it is not something a developer can do today —
[GETTING_STARTED §7](../../GETTING_STARTED.md#7-verify-evidence-packs-independently--no-key-no-account).

## Refusals

| Situation | Status | Sent to NeoMundi |
|---|---|---|
| The provider published no token count (LiteLLM says `0` or estimates) | `not_submitted_unverified_token_count` | nothing |
| Async stream: the provider's payload is out of the logger's reach | `not_submitted_unverified_token_count` | nothing |
| LiteLLM gave no usable start/end time | `not_submitted_no_latency` | nothing |
| LiteLLM answered from its cache | `not_submitted_cache_hit` | nothing |
| Your LLM call failed | `not_submitted_application_error` | nothing; your exception is untouched |
| Embedding, image or other non-chat call | `not_submitted_unsupported_call` | nothing |
| `sample_rate` excluded the call | `skipped_sampling` | nothing |
| `submit=False` | `not_submitted_local_only` | nothing |
| The NeoMundi API failed or was unreachable | `not_submitted_transport_error` | attempted; your call is untouched |

No exception from this logger ever reaches your application — tested under
eight distinct API failures and malformed inputs.

## What it costs

🔴 **Every submitted observation is a billed measurement** (0.030 CHF on
TIER_03). `sample_rate` defaults to `1.0`, and a gateway sees every call of
every application behind it. Lower it before going live; the decision is
deterministic in `litellm_call_id`.

**Kill switch:** `logger.sample_rate = 0.0` — immediate. Do not rely on
`litellm.callbacks = []`: LiteLLM keeps a logger registered after that
([LIMITATIONS §4](LIMITATIONS.md#4-replacing-or-removing-the-logger-is-not-what-it-looks-like)).

## Honest status

| | |
|---|---|
| Offline test suite | 70 tests, green on Python 3.12 / Linux locally; CI runs 3.11–3.13 on Linux, macOS, Windows |
| Real execution | **E2**: 4 observations submitted to `https://api.neomundi.io`, 4/4 re-read as persisted (2026-11-26, Python 3.12, `neomundi` 2.1.0). See [`evidence/`](evidence/) |
| Maturity | beta |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from any score.

## See it measured

A live demonstration of this integration's subject, token-count provenance
through LiteLLM, is at [neomundi.io/demo-12](https://neomundi.io/demo-12). The
page links the sources it draws on and carries its own section on what it does
not establish.

## License

Apache-2.0. See [LICENSE](../../LICENSE).

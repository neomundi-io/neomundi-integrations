# NeoMundi for LangFlow

**Measure the model calls of your LangFlow flows.** The *NeoMundi Measured Model
Call* component calls the model you connect, times the call, reads the token
count the provider reported, and returns the model's answer together with a
signed NeoMundi measurement — or the named reason nothing was sent.

| | |
|---|---|
| Maturity | experimental |
| Real execution | E2 — three real model calls measured and re-read as persisted (measurement 3.8.0) |
| LangFlow | `lfx` 1.14 (LangFlow's component library), Python 3.10+ |
| Network | `api.neomundi.io` only, and only with a key |

- **Author:** NeoMundi · **Contact:** contact@neomundi.org
- **Licence:** Apache-2.0

## What it does

NeoMundi measures the *behaviour* of a model call — token use, latency, answer
shape — and returns a signed, verifiable record of it. In a flow:

```
Chat Input → NeoMundi Measured Model Call ← Language Model
                   ├── Model Response → Chat Output
                   └── Measurement   → (branch on decision / status)
```

The component calls the connected model **once**, with your input and an
optional system message, and:

- **times the call itself** — LangFlow does not put a latency on the messages a
  flow can read;
- **reads the provider's token count** with LangFlow's own
  `extract_usage_from_message` — a count is never estimated;
- submits one observation to `POST https://api.neomundi.io/v1/govern`.

The answer flows on unchanged. A measurement failure never breaks the flow: it
comes back as a named status. It is not an evaluator: it does not judge whether
an answer is true.

## Install

Install the component from PyPI in the Python environment that runs LangFlow.

```bash
pip install langflow-neomundi
```

For a source installation, use this command instead.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations#subdirectory=integrations/langflow"
git clone https://github.com/neomundi-io/neomundi-integrations
export LANGFLOW_COMPONENTS_PATH="$PWD/neomundi-integrations/integrations/langflow/langflow_components"
langflow run
```

The component then appears in the sidebar under **neomundi**.

Without a key it runs in **free local mode**: it calls the model, returns the
payload that *would* be sent, and sends nothing. To get a key, request access at
<https://neomundi.io/contact-us/> — access is granted by the NeoMundi team; it is
not self-service today.

## Inputs

| Input | | Default |
|---|---|---|
| Language Model | any LangFlow model component | required |
| Input | the prompt | required |
| System Message | optional instruction | empty |
| NeoMundi API Key | optional | none: free local mode |
| Send Measurement | off: prepare locally, send nothing | on |
| Sample Rate | share of runs measured, 0 to 1 | 1 |
| Run Id | sampling key: same id, same decision; without one, a random draw at the rate | none |

## What you get back

- **Model Response** — the model's answer, as a `Message`.
- **Measurement** — a `Data` with `status`, `submitted`, `request_id`,
  `decision`, `decision_basis`, `measurement_status`, `stability_score`,
  `measurement_context_id`, `token_count`, `latency_ms` and a one-line `summary`.

| `status` | meaning | billed |
|---|---|---|
| `submitted` | measured; `request_id` is your correlation key | yes |
| `prepared_not_submitted` | no key, or Send off: the payload is returned, nothing sent | no |
| `not_submitted_sampled_out` | this run is outside the sample | no |
| `not_submitted_no_token_count` | the provider reported no usage — **never estimated** | no |
| `not_submitted_invalid_token_count` | the count is not a positive integer | no |
| `not_submitted_not_a_model_call` | empty answer | no |
| `not_submitted_transport_error` | the API refused or could not be reached; the key is never shown | no |

## What it costs

**Submitted measurements count toward your account usage.**
Billing follows your plan. There is no trace-only route. No key, Send off, a run outside the sample, or a refusal:
nothing is sent and nothing is billed.

## Privacy

With a key and Send on, the answer, the prompt, the model name, token count and
latency are sent to NeoMundi (<https://neomundi.io/privacy-policy/>). The system
message is not sent.

## Development

```bash
pip install "lfx>=1.14,<2" pytest
pytest tests        # offline tests: fake chat model, no key, no socket
python examples/00_five_minutes_no_key.py
```

See [LIMITATIONS.md](LIMITATIONS.md) and [VALUE.md](VALUE.md).

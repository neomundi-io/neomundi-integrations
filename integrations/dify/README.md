# NeoMundi for Dify

**Measure the LLM calls of your Dify workflows.** Drop the *Measure an LLM call*
tool after an LLM node, map the node's text and `usage`, and every run returns a
signed NeoMundi measurement — or the named reason nothing was sent.

- **Author:** NeoMundi · **Contact:** contact@neomundi.org
- **Source:** <https://github.com/neomundi-io/neomundi-integrations/tree/main/integrations/dify>
- **Licence:** Apache-2.0

## What it does

NeoMundi measures the *behaviour* of a model call — token use, latency, answer
shape — and returns a signed, verifiable record of it. This plugin is the
bridge from a Dify workflow: it takes what the LLM node already published and
submits it to `POST https://api.neomundi.io/v1/govern`.

It never rewrites, blocks or delays your workflow, and it is not an evaluator:
it does not judge whether an answer is true.

## Setup

1. Install **NeoMundi** from the Dify Marketplace.
2. *Optional:* in **Tools → NeoMundi → Authorize**, paste your NeoMundi API key.
   - **No key?** The tool still runs in **free local mode**: it checks what can be
     measured, prepares the measurement and sends nothing.
   - **To get a key**, request access at <https://neomundi.io/contact-us/>.
     Access is granted by the NeoMundi team; it is not self-service today.

## Use it in a workflow

```
Start → LLM → NeoMundi: Measure an LLM call → (branch on decision / status) → End
```

Map these fields from the LLM node:

| Tool field | Map from the LLM node | Required |
|---|---|---|
| Model answer | `text` | yes |
| Prompt | the prompt you sent | no |
| Total tokens | `usage.total_tokens` | yes, to submit |
| Latency (seconds) | `usage.latency` | yes, to submit |
| Model name | the model you selected | no |
| Run id | `sys.workflow_run_id` | for sampling |
| Submit | on / off | default on |
| Sample rate | 0 to 1 | default 1 |

### What you get back

Variables you can branch on: `status`, `submitted`, `request_id`, `decision`,
`measurement_status`, `stability_score`; plus the full result as JSON and a
one-line text summary.

| `status` | meaning | billed |
|---|---|---|
| `submitted` | measured; `request_id` is your correlation key | yes |
| `prepared_not_submitted` | no key, or Submit off: the payload is returned, nothing sent | no |
| `not_submitted_sampled_out` | this run is outside the sample | no |
| `not_submitted_no_token_count` | no token count mapped — **never estimated** | no |
| `not_submitted_invalid_token_count` | the count is not a positive integer | no |
| `not_submitted_no_latency` | no latency mapped — never invented | no |
| `not_submitted_not_a_model_call` | empty answer | no |
| `not_submitted_transport_error` | the API refused or could not be reached; the key is never shown | no |

## What it costs

**Submitted measurements count toward your account usage.**
Billing follows your plan. There is no trace-only route. The following
settings control what you submit.

- **No key, or Submit off** → nothing leaves Dify, nothing is billed.
- **Sample rate** → measure a share of runs. The choice is deterministic in the
  run id: a given run is always measured or always skipped, so it can be replayed.
- **Refusals are free** → a call that cannot be measured honestly is never sent.

## Connection requirements

Outbound HTTPS to `api.neomundi.io` only (declared in the manifest). 30-second
timeout per request. No other host, file or environment variable is read.

## Privacy

See [PRIVACY.md](PRIVACY.md). With a key and Submit on, the answer, the prompt
(if mapped), the model name, token count and latency are sent to NeoMundi.

## Development

```bash
pip install dify_plugin==0.11.1 pytest
pytest tests        # 33 offline tests: no Dify host, no key, no socket
```

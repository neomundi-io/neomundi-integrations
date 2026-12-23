# Getting Started — From Integration to Verifiable Evidence

> **Single source of truth, version `1.0.1`, measured 2026-12-01, re-qualified 2026-12-13.**
> Every command below was run in a **clean virtual environment**, and every output
> is the transcript it produced.
> The versions this guide cites are checked against the index by
> [`tools/check_getting_started.py`](tools/check_getting_started.py).

**[Get an API key — 500 free observations](https://controltower.neomundi.io/welcome)**

Create an account and verify your email to activate your key.

---

## 0. The path, step by step

| # | step | what you need |
|---|---|---|
| 1 | **install an integration** | `pip` — §1 |
| 2 | **get your first observation** | nothing: no key, no provider, no network — §2 |
| 3 | **submit a measured observation** | an API key — §4 |
| 4 | **verify published evidence independently** | nothing: no key, no account — §7 |

Steps 1, 2 and 4 need no account and cost nothing.

---

## 1. Install — exact versions, measured

```sh
pip install litellm-neomundi
```

```
litellm-neomundi 0.1.1
neomundi         2.2.1
litellm          1.113.4
site-packages    True
```

Every Python integration installs `neomundi` **2.1.0 or newer**, which carries the full
verification surface (§3).

Pick the integration that matches your stack — [`CATALOG.md`](CATALOG.md) lists
every one with its evidence level. The Python integrations below all follow the
path of this guide:

| integration | package | first observation with no key |
|---|---|---|
| LangChain | `langchain-neomundi` | 🟢 |
| LiteLLM | `litellm-neomundi` | 🟢 |
| OpenTelemetry | `otel-neomundi` | 🟢 |
| OpenAI Agents | `openai-agents-neomundi` | 🟢 |
| Langfuse | `langfuse-neomundi` | 🟢 |
| Microsoft Agent Framework | `agent-framework-neomundi` | 🟢 |
| MLflow | `mlflow-neomundi` | 🟡 with the `[examples]` extra — §6.4 |
| Google ADK | `adk-neomundi` | 🟡 wiring, offline — §6.5 |
| CrewAI | `crewai-neomundi` — installed from the repository: `pip install 'git+https://github.com/neomundi-io/neomundi-integrations.git#subdirectory=integrations/crewai'` | 🟡 with a reachable model (a local stub works) — see its guide |

**Using self-hosted n8n?** Install [`n8n-nodes-neomundi`](https://www.npmjs.com/package/n8n-nodes-neomundi)
from **Settings → Community nodes**. [Try it without an API key](https://github.com/neomundi-io/n8n-nodes-neomundi#first-run-without-a-key).
Import the sample workflow with 5 simulated tokens.
With **Submit** off, the node sends nothing.
If AI Agent returns only text, use HTTP Request to preserve the provider's usage data.
Availability on n8n Cloud is unconfirmed.

## 2. Your first observation — no key, no provider, nothing leaves the process

```python
import time

import litellm

from litellm_neomundi import NeoMundiLogger

logger = NeoMundiLogger(submit=False)
litellm.callbacks = [logger]

reply = litellm.completion(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "hi"}],
    mock_response="Hello.",
)

for _ in range(500):
    if logger.last_outcome is not None:
        break
    time.sleep(0.01)

print("LiteLLM reports      :", reply.usage.total_tokens, "tokens")
print("traced to a provider :", logger.last_outcome.status)
print("why                  :", logger.last_outcome.reason)
```

It prints exactly this:

```
LiteLLM reports      : 30 tokens
traced to a provider : not_submitted_unverified_token_count
why                  : the provider's raw payload is not JSON
```

🟢 **NeoMundi records only what a provider attests.** LiteLLM shows 30 tokens; the
mock provider declared none, so NeoMundi keeps them out of the measurement and
tells you why. Every number you bill, budget or report on is one a provider
actually published.

`submit=False` sends nothing: no key, no socket, no cost.

## 3. What the SDK gives you

Measured on `neomundi` **2.2.1**, installed from the index:

```
NeoMundiClient : base_url, build_request_body, close, govern, govern_stream,
                 is_closed, stream, trace, verify, verify_audit_certificate
RGC_VERIFY_PATH  : /v1/rgc/verify/{request_id}
EVIDENCE_COMMAND : neomundi-evidence
```

| | |
|---|---|
| 🟢 **measure** | `govern`, `govern_stream`, `stream`, `trace` |
| 🟢 **verify** | `verify`, `verify_audit_certificate`, `verify_evidence_archive`, `RGC_VERIFY_PATH`, `AUDIT_VERIFY_PATH`, `EVIDENCE_COMMAND` |

## 4. Submitting a real measurement

```python
from neomundi import NeoMundiClient

client = NeoMundiClient(api_key="ct_live_...", base_url="https://api.neomundi.io")
```

| | |
|---|---|
| Trial allowance | 500 free observations are included with a self-service API key. |
| Submit an observation | Closing a submitted measurement calls `POST /v1/govern`. |
| Get a key | [Open Control Tower](https://controltower.neomundi.io/welcome), create an account and verify your email. |

## 5. What a measurement contains

Each observation carries the signals NeoMundi measured, each with its
provenance and an explicit measured / not-measured state, and a `request_id`
that links your trace to the signed record. Each integration's
`LIMITATIONS.md` documents its exact scope.

## 6. Common errors, and how to fix them

### 6.1 `HTTP 403` when calling the verification route

The CDN expects a `User-Agent` header, which a bare `urllib.request.urlopen`
does not send. `curl` works as is:

```sh
curl https://api.neomundi.io/v1/rgc/verify/<request_id>
```

```json
{"valid":true,"request_id":"187e3c40-9535-4382-9846-a018caf04f2a",
 "payload_hash_match":true,"signature_valid":true,
 "key_id":"neomundi-rgc-2026-01","verified_at":"2026-12-01T14:01:58Z"}
```

From Python, send any user agent:

```python
import json, urllib.request

req = urllib.request.Request(
    "https://api.neomundi.io/v1/rgc/verify/<request_id>",
    headers={"User-Agent": "my-application/1.0"},
)
with urllib.request.urlopen(req, timeout=20) as r:
    print(json.load(r))
```

A `403` is about the request headers; a contract with no record answers `404`.

### 6.2 `AttributeError` on `client.verify`, or `RGC_VERIFY_PATH` missing

You are on `neomundi` **2.0.0**, which predates the verification surface.
Upgrade:

```sh
pip install --upgrade neomundi    # 2.2.1 or newer
```

### 6.3 `pip` fails with `OSError: [Errno 2]` or an `AssertionError` on Windows

Your virtual-environment path is too long: Windows caps a file path at 260
characters, and the limit applies to the **installed file**, not the venv.
Create it near the drive root — `C:/venv`.

### 6.4 `ModuleNotFoundError: No module named 'openai'` with MLflow

The MLflow walkthrough uses a tracing store and an autolog instrumentation,
shipped as an extra:

```sh
pip install "mlflow-neomundi[examples]"
```

### 6.5 `SyntaxError: 'await' outside function`

The OpenAI Agents and Agent Framework snippets are `async`. Put them in an
`async def main()` and call `asyncio.run(main())`.

### 6.6 `ConfigurationError: api_key is required` on a local-only run

The SDK validates the key **format** locally, so an invalid key never reaches a
billed call. For a local run, pass `submit=False` and no client at all — as in §2.

### 6.7 Where are `examples/`, `notebooks/` and `evidence/`?

They live in the repository, next to each integration:
<https://github.com/neomundi-io/neomundi-integrations>. The wheels ship the
library itself.

### 6.8 Which PyPI page is current?

**The index is authoritative, and `pip install` works.** Ask it directly:

```sh
pip index versions adk-neomundi
```

A PyPI page is frozen with the version it describes. For these packages, the
pages of the versions below and later carry the current install section:

| package | current page from |
|---|---|
| `adk-neomundi` | **0.1.1** |
| `agent-framework-neomundi` | **0.1.1** |
| `langfuse-neomundi` | **0.1.1** |
| `mlflow-neomundi` | **0.1.1** |
| `openai-agents-neomundi` | **0.1.1** |

CI keeps it that way: `tools/check_pypi_consistency.py --dist` checks every
distribution's description before upload, and a scheduled job re-reads what
pypi.org serves.

## 7. Verify Evidence Packs independently — no key, no account

NeoMundi produces Evidence Packs; `neomundi-evidence-verify` lets anyone check
one, offline. Install it with its two cryptographic dependencies:

```sh
pip install neomundi-evidence-verify cryptography opentimestamps
neomundi-evidence doctor
```

```
neomundi-evidence 0.4.2 (protocole 1.0.0-rc.1, corpus 1.3.0)
    OK      attest      verify_attestation.py
    OK      submission  adapters\ingest.py
    OK      timestamp   timestamp.py
    OK      verify      verify.py
  dependances OPTIONNELLES :
    presente cryptography
    presente opentimestamps

  Aucun appel reseau, aucune cle d API, aucun acces a un depot prive.
```

`rc=0`. **No network call, no API key, no private repository access.**

```sh
neomundi-evidence verify <archive>      # 0 pass · 1 fail · 2 strict unmet
                                        # 3 verifier missing · 4 misuse
```

A full worked example — a published Evidence Pack of 248 observations, verified
end to end — is on the [README](README.md).

## 8. Exact versions this guide was measured against

| | |
|---|---|
| date | **2026-12-01**, re-qualified **2026-12-13** |
| `neomundi` | **2.2.1** |
| `litellm-neomundi` · `litellm` | **0.1.1** · **1.113.4** |
| `neomundi-evidence-verify` | **0.4.2** (protocol `1.0.0-rc.1`, corpus `1.3.0`) |
| verification route | `GET /v1/rgc/verify/{request_id}` — keyless |
| Python | **3.12** (every package requires ≥ 3.11) |

🟢 **Drift is machine-checked.** `python tools/check_getting_started.py` compares
every NeoMundi version above against the index and **fails** if one has moved — so
this page stays true. For `litellm`, which releases almost daily, it checks that the
cited version is still served and meets the integration's floor (`>=1.111.0`).

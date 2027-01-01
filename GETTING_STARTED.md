# Getting Started — From Integration to Verifiable Evidence

> **Getting started, version `1.0.2` · 2026-12-24.**
> Sections 1–3 cover the packages installed from PyPI in a clean Python 3.12 environment.
> The live receipt in §6.1 and the published evidence in §7 are historical examples.
> [The version check](tools/check_getting_started.py) compares §8 against PyPI.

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

## 1. Install the tested versions

These are the published wheels used below. The LiteLLM integration on
`main` may be ahead of the version available from PyPI.

```sh
python -m pip install "litellm-neomundi==0.2.0" "neomundi==2.3.1" "litellm==1.113.4"
```

Installed versions in the clean environment

```
litellm-neomundi 0.2.0
neomundi         2.3.1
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
NeoMundi is a verified community node on n8n Cloud.

## 2. Your first observation — no key, no provider, nothing leaves the process

Run this example in a fresh Python process. Set LiteLLM's offline mode before
importing it so its model catalogue and tokenizer stay local.

```python
import os
import time

os.environ["LITELLM_OFFLINE_MODE"] = "true"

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

Observed with the versions in §1

```
LiteLLM reports      : 30 tokens
traced to a provider : not_submitted_unverified_token_count
why                  : the provider's raw payload is not JSON
```

LiteLLM reports a token count, but the simulated response contains no
provider-reported usage. The logger keeps that count out of the measurement.
`submit=False` prevents submission to NeoMundi.

## 3. What the SDK gives you

Public interface checked on `neomundi` **2.3.1** from PyPI on 2026-12-24.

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

The following step is optional. Creating a client does not submit a measurement.
For a complete example that uses one observation, follow the
[Python SDK quickstart](https://github.com/neomundi-io/neomundi-python-sdk#make-your-first-measurement).

```python
from getpass import getpass
from neomundi import NeoMundiClient

client = NeoMundiClient(
    api_key=getpass("Control Tower API key: "), base_url="https://api.neomundi.io"
)
```

| | |
|---|---|
| Trial allowance | 500 free observations are included with a self-service API key. |
| Submit an observation | Closing a submitted measurement calls `POST /v1/govern`. |
| Get a key | [Open Control Tower](https://controltower.neomundi.io/welcome), create an account and verify your email. |

## 5. What a measurement contains

Each observation carries the signals NeoMundi measured, their provenance
and their measured or unavailable state. Keep the `request_id`. Public
verification requires a signed contract issued for that ID. Each integration's
`LIMITATIONS.md` documents its exact scope.

## 6. Common errors, and how to fix them

### 6.1 `HTTP 403` when calling the verification route

If an intermediary rejects a request, check the `User-Agent` header.
Replace `REQUEST_ID` with the ID of an issued contract.

```sh
curl "https://api.neomundi.io/v1/rgc/verify/REQUEST_ID"
```

Example receipt from 2026-12-01, shown here as an excerpt.

```json
{"valid":true,"request_id":"187e3c40-9535-4382-9846-a018caf04f2a",
 "payload_hash_match":true,"signature_valid":true,
 "key_id":"neomundi-rgc-2026-01","verified_at":"2026-12-01T14:01:58Z"}
```

From Python, send any user agent:

```python
import json, urllib.request

req = urllib.request.Request(
    "https://api.neomundi.io/v1/rgc/verify/REQUEST_ID",
    headers={"User-Agent": "my-application/1.0"},
)
with urllib.request.urlopen(req, timeout=20) as r:
    print(json.load(r))
```

A `403` alone does not establish whether the contract exists. A `404` can
indicate that no signed contract is on record for this ID.

### 6.2 `AttributeError` on `client.verify`, or `RGC_VERIFY_PATH` missing

Check the installed SDK version. For example, `neomundi` **2.0.0** predates
these verification helpers. To reproduce this guide, install the tested SDK.

```sh
python -m pip install --upgrade "neomundi==2.3.1"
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
| `langfuse-neomundi` | **0.2.0** |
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

Selected output from the local setup check on 2026-12-24

```
neomundi-evidence 0.4.2
  protocole  : evidence-protocol/1, revision 1.0.0-rc.1
  corpus     : 1.3.0 (les verificateurs en sont issus)
  python     : 3.12.10
  ...
    OK      attest      verify_attestation.py
    OK      submission  adapters\ingest.py
    OK      timestamp   timestamp.py
    OK      verify      verify.py
  dependances OPTIONNELLES :
    presente cryptography
    presente opentimestamps

  Aucun appel reseau, aucune cle d API, aucun acces a un depot prive.
```

`doctor` returned exit code 0. This checks local dependencies. To check a
specific archive, replace `archive.zip` with its local path.

```sh
neomundi-evidence verify archive.zip    # 0 pass · 1 fail · 2 strict unmet
                                        # 3 verifier missing · 4 misuse
```

The [verification walkthrough](CATALOG.md#verification) documents a published
Evidence Pack of 248 observations and the checks run on 2026-11-30.

## 8. Exact versions this guide was measured against

| | |
|---|---|
| Local package checks | **2026-12-24** |
| `neomundi` | **2.3.1** |
| `litellm-neomundi` · `litellm` | **0.2.0** · **1.113.4** |
| `neomundi-evidence-verify` | **0.4.2** (protocol `1.0.0-rc.1`, corpus `1.3.0`) |
| verification route | `GET /v1/rgc/verify/{request_id}` — keyless |
| Python | **3.12** (every package requires ≥ 3.11) |

The 2026-12-01 and 2026-12-13 checks used SDK 2.2.1. The 2026-12-24
checks did not submit a live measurement or repeat a public verification.

🟢 **Drift is machine-checked.** `python tools/check_getting_started.py` compares
every NeoMundi version above against the index and **fails** if one has moved — so
this page stays true. For `litellm`, which releases almost daily, it checks that the
cited version is still served and meets the integration's floor (`>=1.111.0`).

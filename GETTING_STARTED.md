# Getting Started — From Integration to Verifiable Evidence

> **Single source of truth, version `1.0.1`, measured 2026-12-01, re-qualified 2026-12-13.**
> The command transcripts below were recorded in a **clean virtual environment**, and
> every output is a transcript — not an illustration. §1, §2, §3 and §9 were re-run on
> 2026-12-13 against the versions the index served that day (§10).
> Divergences are machine-checked by
> [`tools/check_getting_started.py`](tools/check_getting_started.py).

**[Get an API key — 500 free observations](https://controltower.neomundi.io/welcome)**

Create an account and verify your email to activate your key. The access instructions reflect the current offer. The measured transcripts below are dated 2026-12-01.

---

## 0. What you can do today, and what you cannot

| # | step | state | if blocked, why |
|---|---|---|---|
| 0 | **get an account and a key** | 🟢 **self-service** | [Create an account](https://controltower.neomundi.io/welcome), then verify your email |
| 1 | **install an integration** | 🟢 **works** | — |
| 2 | **get your first observation, with no key** | 🟢 **works** | — |
| 3 | **submit a measured observation** | 🟡 **needs a key** | step 0 |
| 4 | **emit an RGC contract** for your observation | 🔴 **blocked** | the route exists, the SDK does not expose it, **and emitting today would freeze a known defect into a signed object** |
| 5 | **produce an Evidence Pack** | 🔴 **blocked** | the Evidence engine has **no API** and is not installable with `pip` |
| 6 | **verify independently, with no key** | 🟢 **works, fully** | — |

You can install an integration, observe locally, submit a measurement with your key and verify published evidence. Emitting a contract for your own observation and producing your own Evidence Pack are tracked in
`DEVREL-CHAINE-01` of the private architecture register; §7 of this guide gives
the exit criteria.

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

🔴 **Do not pin `neomundi==2.0.0`.** Measured on 2026-12-01: that version's
client exposes `govern`, `govern_stream`, `stream` and **nothing else** — no
`verify`, no `RGC_VERIFY_PATH`, no `verify_evidence_archive`. ⚠ **You would not
be able to verify anything, and nothing would tell you why.** See §8.2.

Ten integrations exist; **eight are published** on PyPI, and CrewAI installs
straight from this repository (row below). Pick the one that matches your
stack — [`CATALOG.md`](CATALOG.md) lists them with their evidence level.

🔴 **And one of the ten is not on this path at all.** Everything below is a
`pip install` into a Python virtual environment. `n8n` is an **npm community
node** for the n8n editor: no pip, no venv, no Python. Its own guide is
[`integrations/n8n/README.md`](integrations/n8n/README.md), and nothing in this
document applies to it except §6 (what a measurement means) and §7
(verification).

| integration | package | first observation with no key |
|---|---|---|
| LangChain | `langchain-neomundi` | 🟢 |
| LiteLLM | `litellm-neomundi` | 🟢 |
| OpenTelemetry | `otel-neomundi` | 🟢 |
| OpenAI Agents | `openai-agents-neomundi` | 🟢 |
| Langfuse | `langfuse-neomundi` | 🟢 |
| Microsoft Agent Framework | `agent-framework-neomundi` | 🟢 |
| MLflow | `mlflow-neomundi` | 🟡 needs `[examples]` — §8.4 |
| Google ADK | `adk-neomundi` | ⚠ wiring only — §8.5 |
| CrewAI | `crewai-neomundi` — installed from the repository: `pip install 'git+https://github.com/neomundi-io/neomundi-integrations.git#subdirectory=integrations/crewai'` | 🟡 needs a reachable model (a local stub works) — see its guide |
| n8n | `n8n-nodes-neomundi` | ⚠ **not a pip package** — npm node, see its own guide |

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

🔴 **The refusal is the point.** LiteLLM shows you **30 tokens**. NeoMundi
refuses to trace them, because no provider declared them. If you bill, budget or
report on that number, you are reporting something nobody attested.

⚠ `submit=False` means **nothing is sent**: no key, no socket, no cost.

## 3. What the SDK actually gives you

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
| 🔴 **emit a contract** | **nothing** — see §5 |
| 🔴 **produce a pack** | **nothing** — see §6 |

## 4. Submitting a real measurement — what it costs, and what it needs

```python
from neomundi import NeoMundiClient

client = NeoMundiClient(api_key="ct_live_...", base_url="https://api.neomundi.io")
```

| | |
|---|---|
| Trial allowance | 500 free observations are included with a self-service API key. |
| Submit an observation | Closing a submitted measurement calls `POST /v1/govern`. |
| Get a key | [Open Control Tower](https://controltower.neomundi.io/welcome), create an account and verify your email. |


## 5. 🔴 Emitting an RGC contract — blocked, and not for the reason usually given

An observation is independently verifiable **only once its RGC contract has been
emitted**, and emission is **a separate act**:

| | |
|---|---|
| the route | `POST /v1/rgc/contracts/{request_id}` — up to 3 calls per observation, **0 CHF** |
| who may call it | 🟢 **the minimal account tier** — this is *not* an internal-only route |
| 🔴 the SDK | **does not expose it** (measured, §3) |
| 🔴 and today | emitting is **ordered behind a deployment**: a correction to the projection is merged and **not yet deployed**, and emitting before it lands would freeze that defect into a **signed object that no later deployment or re-emission can amend** |

> 🔴 **So this is not a frozen feature — it is an ordered one.** Deploy first,
> then emit. §7 gives the order and the exit criteria.

## 6. 🔴 Producing an Evidence Pack — no API exists

Read from the SDK's own documentation:

> *« The Evidence engine has **no API**: it is a collection of command-line
> programs, and it is not installable with `pip`. The installable public surface
> is `pip install neomundi-evidence-verify` »*

🟢 **That is the verifier, not the producer.** You can **check** a pack today;
you cannot **build** one. ⚠ Any claim that a developer can generate their own
Evidence Pack today is false, including ours when we have made it.

## 7. The blocked steps, their owners, and their exit criteria

🔴 **In this order — the order is determined, not a preference.**

| # | dependency | exit criterion |
|---|---|---|
| 1 | deploy the merged projection correction | the **running container's** `org.opencontainers.image.revision` label carries the revision that embeds it — not a commit SHA quoted in a document |
| 2 | land the verification fix | `GET /v1/rgc/verify/{id}` **reads the signed payload** instead of replaying the projection and recomparing the hash. ⚠ Until then, **any measurement-version bump can silently invalidate contracts that verify today** |
| 3 | emit contracts | an emission that needs **no** separate step, or a documented and tooled one |
| 4 | expose emission to developers | an SDK method, or the route documented here |
| 5 | an API that **produces** an archive | a surface a third party can run, with proof of execution |

## 8. Common errors, and what they actually mean

### 8.1 `HTTP 403` when calling the verification route

🔴 **This is not a verdict about your contract.** Measured 2026-12-01: a bare
`urllib.request.urlopen` is refused by the CDN because it sends no
`User-Agent`. `curl` works as is.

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

⚠ **Never read a `403` as “no contract on record”.** That answer has its own
body, and it is a `404`.

### 8.2 `AttributeError` on `client.verify`, or `RGC_VERIFY_PATH` missing

You are on `neomundi` **2.0.0**. Measured: that version has none of the
verification surface. Every integration requires **≥ 2.1.0**, so installing one
upgrades the SDK — **silently**.

```sh
pip install --upgrade neomundi    # 2.2.1 or newer
```

### 8.3 `pip` fails with `OSError: [Errno 2]` or an `AssertionError` on Windows

Your virtual-environment path is too long: Windows caps a file path at 260
characters, and the limit applies to the **installed file**, not the venv.
Create it near the drive root — `C:/venv`, not a deep temporary directory.

### 8.4 `ModuleNotFoundError: No module named 'openai'` with MLflow

Expected. The MLflow walkthrough needs a tracing store and an autolog
instrumentation, and neither is a dependency:

```sh
pip install "mlflow-neomundi[examples]"
```

### 8.5 `SyntaxError: 'await' outside function`

The OpenAI Agents and Agent Framework snippets are `async`. Put them in an
`async def main()` and call `asyncio.run(main())`.

### 8.6 `ConfigurationError: api_key is required` on a local-only run

The SDK validates the key **format** locally so an invalid key cannot burn a
billed call, and it never assumes a host. For a local run, pass `submit=False`
and no client at all — as in §2.

### 8.7 `examples/`, `notebooks/` and `evidence/` are missing after `pip install`

They are not shipped in the wheels — measured on all eight. They live in the
repository: <https://github.com/neomundi-io/neomundi-integrations>.

### 8.8 The PyPI page says the package is *not* on PyPI — which one is right?

🟢 **The index is right. `pip install` works.** If you are reading a NeoMundi
project page whose install section says *"Not on PyPI yet"* or *"Not
published"*, you are reading a **frozen page**, not a live status.

**Why it happens.** A version's metadata on PyPI is **immutable**. Five of the
ten public NeoMundi packages were uploaded while their README still carried the
pre-release wording; each README was repaired in the repository within a day,
but the page already published kept the old sentence. Audited on 2026-12-01 and
corrected by a PATCH release per package — the versions below are the ones
whose page is current.

| package | page to trust |
|---|---|
| `adk-neomundi` | **0.1.1** and later — 0.1.0's page denies its own publication |
| `agent-framework-neomundi` | **0.1.1** and later |
| `langfuse-neomundi` | **0.1.1** and later |
| `mlflow-neomundi` | **0.1.1** and later |
| `openai-agents-neomundi` | **0.1.1** and later |

**What to do, in one command** — ask the index rather than the page:

```sh
pip index versions adk-neomundi
```

🔴 **And a page is never the authority on availability.** The index is. The
library now refuses, in CI and before any upload, a distribution whose long
description denies the index it is about to reach
(`tools/check_pypi_consistency.py --dist`), and a scheduled job re-reads what
pypi.org actually serves.

## 9. Verify independently — the part that works completely

🔴 **Install all three packages.** Measured both ways: with
`neomundi-evidence-verify` alone, `cryptography` is **absent** and the tool says
so itself — *“`attest` returns NOT TESTED on the signature and the trust, never
PASS”*.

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

⚠ **One bound, and it matters**: the public verification route **replays the
projection** rather than reading the signed payload. A measurement-version bump
can therefore invalidate a contract that verifies today **with no file having
changed**. Exit criterion 2 in §7 closes this.

## 10. Exact versions this guide was measured against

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
this page cannot quietly become wrong. For `litellm`, a third-party dependency that
releases almost daily, it checks that the cited version is still served and meets the
integration's declared floor (`>=1.111.0`); a newer `litellm` is reported, not failed.

## 11. What this guide does not claim

- 🔴 **that you can generate your own Evidence Pack.** You cannot: §5 and §6;
- 🔴 **that an observation you measure today will be independently verifiable.**
  Emission is a separate act and is ordered behind a deployment;
- ⚠ **that a contract verifying today will verify tomorrow** — exit criterion 2;
- ⚠ **that the stub providers used in §2 say anything about any real model.**
  They show the *shape* of the report on a canonical payload;
- 🔴 **that any of this has been reproduced by a third party.** No independent
  reproduction of a measurement exists at the date of this page.

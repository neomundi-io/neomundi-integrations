# Experiment protocol — LangGraph compatibility, OVH requalification

**Frozen on 2026-12-31, before any inference — dry runs included.** The commit
that introduces this file precedes every model call and every observation in
this branch's history. Nothing below is edited afterwards: a correction, if one
is needed, is added as a dated section at the end rather than by rewriting a
hypothesis.

Classification: **PUBLIC**. The corpus is the three harmless factual prompts of
the original protocol. No private network detail, host address or account
identifier appears here.

🔴 **This does not replace
[`EXPERIMENT_PROTOCOL.md`](EXPERIMENT_PROTOCOL.md), and does not retire its
evidence.** That protocol and its proof describe a completed run on a developer
workstation. Both are kept. This one is a **second, separate** qualification,
and it writes its own proof.

---

## 1. Question

The published E2 proof for the LangGraph compatibility was collected on a
personal workstation. Does the same graph, driven **from the registered OVH
inference VM** — the host pinned by
[`tools/qualification_host.py`](../../../tools/qualification_host.py) — still
produce three persisted, re-readable observations, with the provider's own token
counts and none attributed to the deterministic step?

## 2. Hypotheses

| id | hypothesis | falsified if |
|---|---|---|
| **H1** | One `graph.invoke()` driven from the pinned VM submits exactly one observation per model call, and none for the deterministic step. | the count of submitted observations differs from the count of model calls |
| **H2** | Every submitted observation is re-readable from `GET /v1/govern/{request_id}` as persisted, under a single `measurement_version`. | any `request_id` returns 404, or two versions are served in one run |
| **H3** | The model service publishes a usable token count, so a real count is submitted and nothing is estimated. | a submitted count has no counterpart in the provider's reported usage |
| **H4** | The deterministic step runs and returns 42, carrying no observation. | an observation is attributed to it, or the result is not 42 |
| **H5** | Changing the model service changes nothing in the connector: `langchain-neomundi` 0.3.0 stays unmodified. | the connector's source has to change for the run to work |

🔴 **A negative is a result.** If the provider publishes no count the handler
refuses, and the refusal is the finding — it is not re-run until it looks
better.

## 3. 🔴 The environment, measured — and why it is not the historical one

Everything below was read on the pinned VM **before** this file was committed.

### 3.1 What the host check establishes, and what it does not

`require_ovh_model_host()` was executed on the VM and **passed**; the same code
with the identity file pointed elsewhere **refused**, so the check can fail and
is therefore a check. The SHA-256 of the cloud-init instance id equals the pin
already published in that module. No address, hostname or account id is
reproduced here.

### 3.2 🔴 The model service is NOT the VM's own Ollama, and this is measured

`integrations/langchain/qualify.py` shipped with
`OLLAMA = "http://127.0.0.1:11434"`, i.e. it assumed Ollama on the pinned VM's
own loopback. **On 2026-12-31 that assumption did not hold on that VM:**

| measured on the VM | result |
|---|---|
| Ollama on the host's `127.0.0.1:11434` | **`000`** — nothing listening |
| the Ollama container | running, inside a pod whose network is **`none`** |
| published ports, any container of that pod | **none** |
| Ollama inside the pod's network namespace | `127.0.0.1:11434`, version **0.40.22** |
| `llama3.2:3b` inside that namespace | present, digest **`a80c4f17acd5`** — the historical digest |
| `https://api.neomundi.io/health` from the pod namespace | **`000`** |
| `https://api.neomundi.io/health` from the host namespace | **`200`** |

So the historical model **exists on that VM with its original digest**, and a
probe cannot use it: one process needs the model *and* the measurement API, and
no single network namespace on that host offers both. The owner's instruction of
2026-12-31 settles the direction independently — a locally served model is not to
be solicited; a hosted model API is.

### 3.3 The model service actually used

| | |
|---|---|
| provider | **OpenAI-compatible endpoint**, `https://api.mistral.ai/v1` |
| model | **`ministral-3b-2512`** — a **pinned** version, never a `-latest` alias |
| parameters | `temperature=0`, `max_tokens=24` |
| client | `langchain-openai` **1.8.11** (`openai` 3.77.0) |
| credential | read from `NEOMUNDI_QUALIFY_MODEL_API_KEY` in the process environment, from the owner's encrypted vault. 🔴 Never an argument, never written to disk, never printed |

### 3.4 Versions on the VM

| | this run (VM) | historical run (workstation) |
|---|---|---|
| langgraph | **1.3.6** | 1.3.6 |
| langgraph-checkpoint / -prebuilt | **4.4.2 / 1.2.0** | 4.4.2 / 1.2.0 |
| langchain-core | **1.9.8** | 1.9.8 |
| langchain-neomundi | **0.3.0, unmodified** | 0.3.0, unmodified |
| neomundi SDK | **2.3.1** | 2.3.1 |
| Python | **3.12.3** | 3.12.10 |
| model | **`ministral-3b-2512`** (hosted) | `llama3.2:3b`, digest `a80c4f17acd5` (local Ollama 0.40.25) |

### 3.5 🔴 The four declared deviations, stated before the shot

1. **The model differs.** `llama3.2:3b` is not offered by the endpoint used.
   `ministral-3b-2512` is the closest substitute kept: a **3B-class** model,
   pinned. ⚠ The two runs are therefore **not** a model-to-model comparison, and
   this protocol does not claim one.
2. **The model is hosted, not local.** The inference leaves the VM over HTTPS.
   What the VM hosts is the probe, the graph, the handler and the submission.
3. **Python is 3.12.3, not 3.12.10.** The VM's distribution interpreter.
4. **`qualify.py` gains a provider switch.** `NEOMUNDI_QUALIFY_PROVIDER`
   selects `ollama` (default, historical) or `openai_compatible`. The host check
   runs on **both** paths. 🔴 `langchain-neomundi` itself is untouched — H5.

## 4. The graph — unchanged

The four-step graph of the original protocol, its three prompts and its
deterministic step, reused verbatim:

| step | node | what it does | model call |
|---|---|---|---|
| 1 | `plan` | "Name the capital of France. One word only." | yes |
| 2 | `compute` | `17 + 25` in Python — deterministic, no external effect | **no** |
| 3 | `verify` | "Reply with the number {total} and nothing else." | yes |
| 4 | `summarise` | "Reply with the single word: done." | yes |

**Three model calls, one deterministic step**, which sits between two
model-calling nodes on purpose: a measurement that leaked onto it would be
visible as a fourth observation.

## 5. Declared volumes and projected cost

| | |
|---|---|
| model calls the graph will make | **3** |
| observations submitted to NeoMundi | **3** |
| NeoMundi tariff applied | 0.030 CHF per observation (TIER_03) |
| **projected NeoMundi cost** | **0.090 CHF** |
| ceiling enforced before sending | `--max-billed 3`, `--budget-chf 0.12` → **3** |
| model-side cost | separate, and **not** a NeoMundi observation. Three prompts of a few dozen tokens on a 3B model; it is reported as *calculated*, never as *verified*, unless the provider returns a billed amount |

🔴 **The ceiling was verified before execution, not after.**
`tools/qualify_e2.py` computes `min(--max-billed, budget / 0.030)` = `min(3, 4)` =
**3** and enforces it before anything is sent; independently, the graph contains
exactly three model-calling nodes and is invoked once, so three is also the
structural maximum.

## 6. Account, authorisation and marking

- **Account**: the service verification account only
  (`NEOMUNDI_VERIFICATION_KEY`). Never a pilot account, never
  `NEOMUNDI_API_KEY`.
- **Authorisation, specific to THIS run**: the owner's written mission of
  2026-12-31, *"Requalifier la compatibilité LangGraph sur OVH"*, which
  prioritises it, fixes three observations, 0.09 CHF projected and a 0.12 CHF
  ceiling. 🔴 The authorisation of the historical run does **not** cover this
  one, and is not cited for it.
- **Marking**: `role=devrel-verify`,
  `excluded_from=Study2_Stage1_Stage2_Stage3`, applied by the shared harness so
  these records never enter Station's scientific data.
- **Service-account guard**: executed before this protocol was frozen, exit `0`,
  `AUTORISE`. ⚠ By its **offline fingerprint** route — it reported *"Vérification
  hors ligne — aucune requête émise"* — so what it establishes is *this key is
  the service account's registered key*, not *the API answered under that account
  id today*.

## 7. Unit of observation

**One model call inside one graph run.** Not the graph run, not the node, not the
mission. Three model calls in one `invoke()` are three observations, and the
graph returning a correct answer is explicitly *not* what is measured.

## 8. Success criteria, fixed in advance

The OVH run is **QUALIFIED** only if all five hold:

1. **3** observations submitted — one per model call, none for the deterministic
   step (H1, H4).
2. **3/3** re-read as persisted over `GET /v1/govern/{request_id}` (H2).
3. Every submitted token count traces to the provider's reported usage, with no
   estimate anywhere (H3).
4. The deterministic step's result is **42** in the graph's final state (H4).
5. `langchain-neomundi` is unmodified (H5).

The served `measurement_version` is recorded whatever it turns out to be.
Anything less than the five is recorded as **NOT QUALIFIED**, with the reason,
and the identifiers already received are kept rather than discarded.

## 9. Expected limits — stated before, not after

- Three sequential model calls in one graph run establish **nothing** about
  volume, concurrency in production, or any provider or model other than the one
  named in § 3.3.
- This run says nothing about the VM's own Ollama path, which it does not
  exercise.
- A compatibility's `evidence_level` is **declared**, not computed:
  `check_conformance.py` verifies a proof file for a *connector's* level and does
  not do so for a compatibility's. The level is only as good as the proof named
  beside it.
- **E3 is out of scope.** It requires an independent third party.
- No campaign is launched, and nothing is published to PyPI.

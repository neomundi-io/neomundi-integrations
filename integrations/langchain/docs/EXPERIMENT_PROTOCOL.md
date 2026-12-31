# Experiment protocol — LangGraph compatibility, E2 qualification

**Frozen on 2026-12-31, before any observation was submitted.** The commit that
introduces this file precedes the evidence file in this branch's history.
Nothing below is edited after the run: a correction, if one is needed, is added
as a dated section at the end rather than by rewriting a hypothesis.

Classification: **PUBLIC**. The corpus is three harmless factual prompts written
for this protocol; the target is a model running on this workstation; no
third-party system is contacted and no personal data is involved.

---

## 1. Question

Does `langchain-neomundi` 0.3.0, **unmodified**, produce persisted, re-readable
NeoMundi observations for the model calls a real LangGraph graph makes — with
the provider's own token counts, one observation per model call, and none for
the graph's tool step?

The architecture is already decided and measured offline:
[`ARCHITECTURE_DECISION.md`](ARCHITECTURE_DECISION.md). This protocol raises
that compatibility from E1 to E2, or fails to.

## 2. Hypotheses

| id | hypothesis | falsified if |
|---|---|---|
| **H1** | A LangGraph graph of several steps, driven once with the handler in `config={"callbacks": [...]}`, submits exactly one observation per model call and none for the deterministic tool step. | the count of submitted observations differs from the count of model calls |
| **H2** | Every submitted observation is re-readable from `GET /v1/govern/{request_id}` as persisted, under a single `measurement_version`. | any `request_id` returns 404, or two versions are served in one run |
| **H3** | The token count submitted is the one the provider published, relayed through `usage_metadata`, never an estimate. | a submitted count has no counterpart in the provider's reported usage |
| **H4** | The tool step of the graph runs and returns its result, and carries **no** NeoMundi observation. | an observation is attributed to the tool step |

🔴 **A negative is a result.** If the provider publishes no count the handler
refuses, and the refusal is the finding — it is not re-run until it looks
better.

## 3. Target and corpus

| | |
|---|---|
| framework | **LangGraph 1.3.6** (MIT), `langgraph-checkpoint` 4.4.2, `langgraph-prebuilt` 1.2.0 |
| host connector | **`langchain-neomundi` 0.3.0**, from this tree, unmodified |
| chat model | `langchain-ollama` **1.2.0** |
| provider | **Ollama 0.40.25**, local, `http://127.0.0.1:11434` |
| model | `llama3.2:3b`, Ollama digest **`a80c4f17acd5`**, `temperature=0` |
| SDK | `neomundi` **2.3.1** |
| langchain-core | **1.9.8** |
| runtime | Python **3.12.10**, Windows 11 |
| API | `https://api.neomundi.io` |

### The graph

Four nodes, one run, exercised in a single `graph.invoke()`:

| step | node | what it does | model call |
|---|---|---|---|
| 1 | `plan` | asks the model for one fact | yes |
| 2 | `compute` | adds two integers in Python — deterministic, no external effect | **no** |
| 3 | `verify` | asks the model to state the arithmetic result | yes |
| 4 | `summarise` | asks the model for a one-word closing token | yes |

**Three model calls, one deterministic step.** The deterministic step sits
*between* two model-calling nodes on purpose: a measurement that leaked onto it
would be visible as a fourth observation.

## 4. Declared volumes and projected cost

| | |
|---|---|
| model calls the graph will make | **3** |
| observations submitted to NeoMundi | **3** |
| tariff applied | 0.030 CHF per observation (TIER_03) |
| **projected cost** | **0.090 CHF** |
| ceiling enforced before sending | `--max-billed 3`, `--budget-chf 0.12` |

The ceiling is enforced by `tools/qualify_e2.py` before anything is sent.

## 5. Account, authorisation and marking

- **Account**: the service verification account only
  (`NEOMUNDI_VERIFICATION_KEY`, Windows USER scope). Never a pilot account,
  never `NEOMUNDI_API_KEY`.
- **Authorisation**: Sébastien Lecca, written mission of 2026-12-31 —
  "MISSION DEVREL — LangGraph × NeoMundi — Qualification E2", which prioritises
  this work explicitly and bounds it to the verification account's envelope.
- **Marking**: `role=devrel-verify`, `excluded_from=Study2_Stage1_Stage2_Stage3`,
  applied by the shared harness so these records never enter Station's
  scientific data.
- **Guard**: `verification_account_guard.py` requires a session inside the
  production container. 🔴 Whether it ran is stated beside the evidence in
  `MISSION_REPORT.md`, because `tools/qualify_e2.py` writes the sentence
  *"guard authorised before this run"* into **every** proof unconditionally —
  including a dry run that reads no key at all. That line is not evidence and is
  not cited as such.

## 6. Unit of observation

**One model call inside one graph run.** Not the graph run, not the node, not the
mission. Three model calls in one `invoke()` are three observations, and the
graph returning a correct answer is explicitly *not* part of what is measured.

## 7. Success criteria, fixed in advance

E2 is reached if **all four** hold:

1. **3** observations submitted, i.e. one per model call and none for the
   deterministic step (H1, H4).
2. **3/3** re-read as persisted over `GET /v1/govern/{request_id}` (H2).
3. Every submitted token count traces to the provider's reported usage, with no
   estimate anywhere (H3).
4. The graph's final state contains the deterministic step's result, proving the
   host application ran to completion and was not disturbed.

Anything less is recorded as **E2 NOT REACHED**, with the reason.

## 8. Expected limits — stated before, not after

- Three sequential model calls in one graph run are three sequential model
  calls. This establishes **nothing** about volume, concurrency in production,
  any provider other than Ollama, or any model other than `llama3.2:3b`.
- A compatibility's `evidence_level` is **declared**, not computed:
  `check_conformance.py` verifies a proof file for a *connector's* level and
  does not do so for a compatibility's. The level is therefore only as good as
  the proof named beside it — which is exactly why this run writes one.
- The node name, the `graph:step:N` tag and the checkpoint thread id are visible
  to the callback and are **not** carried into the submitted observation. This
  run does not change that and does not claim otherwise.
- No claim is made about LangGraph Platform, the hosted service.

## 2026-12-31 — subsequent qualifications

The workstation provider in section 3 describes the completed historical run.
For a new qualification, run the graph and its model on the registered OVH
inference VM. Follow the [current qualification recipe](../../../CONTRIBUTING.md#running-model-qualifications)
and freeze a new protocol before collecting separate evidence.

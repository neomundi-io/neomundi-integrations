# Mission report — first DevRel integration

**Mission:** build and prove a real NeoMundi integration with LangChain.
**Date:** 2026-11-25 / 26
**Spend:** 0.18 CHF of measurement (6 billed observations). LLM free (local Ollama).
**Status:** delivered, PR #1 open, CI green on the whole matrix.

This mission doubles as the end-to-end acceptance test of the DevRel system
itself, so the report records how the work actually went — including what
went wrong — rather than only what shipped.

---

## 1. Acceptance criteria, defined before implementation

The ten criteria were fixed in the architecture dossier *before* any code
was written. Each is verified by a command, not by an opinion.

| | Criterion | Status | Where |
|---|---|---|---|
| R1 | A measured interaction produces a persisted observation, re-read from the API | ✅ | `evidence/`: 6 submitted, **6/6 read back HTTP 200** |
| R2 | A provider with no token count submits nothing, invents nothing | ✅ | `test_refusals.py`, and end to end on a real chain |
| R3 | No exception ever reaches the host chain | ✅ | `test_never_raises.py`: 6 API failures + injected defect + broken sink |
| R4 | Reported latency is the provider call's, not the measurement's | ✅ | `test_measured.py::test_latency_is_measured_not_declared` |
| R5 | `sample_rate=0` opens no socket and debits nothing | ✅ | `test_refusals.py`, request count asserted at 0 |
| R6 | A RAG chain's documents reach the measured observation | ✅ | payload-level assertion on a **real** LCEL chain |
| R7 | The whole suite runs offline, no key, no cost | ✅ | CI matrix green with no secret configured |
| R8 | The notebook runs end to end on a fresh machine from the README alone | ✅ | `notebooks/quickstart.ipynb`, executed, 0 error cells |
| R9 | An unverified `measurement_version` warns without blocking | ✅ | `test_rag_and_contract.py`, plus the real 3.5.0 case pinned |
| R10 | No key, prompt or response in any log, outcome or error | ✅ | hygiene tests + tree scan for a live key prefix |

**54 offline tests**, green on Python 3.11 / 3.12 / 3.13 and on Linux,
Windows and macOS. `ruff check` and `ruff format --check` clean.

## 2. What was built, and what was deliberately not

One class — `NeoMundiCallbackHandler` — driving the SDK's existing
`client.trace()`. Latency measurement, the request contract, retries and
submission all stayed in `neomundi`. The adapter adds exactly four things
the SDK cannot know about: LangChain's hook lifecycle, token extraction
from `usage_metadata`, RAG context from the retriever, and sampling.

Not built, on purpose: no evaluator, no threshold, no verdict, no
reimplementation of anything the SDK already owns, and no new orchestration.

## 3. Three defects found, and how

Worth recording, because two of them were found by the *deliverables*
rather than by the tests — which is an argument for keeping notebooks and
examples in scope rather than treating them as decoration.

### 3a. RAG context never arrived — found by the notebook

The first implementation matched retrieved documents to an LLM run by
walking up `parent_run_id`. In a real LCEL chain that can never work: the
retriever is not an ancestor of the model, it sits in a sibling subtree.

```
root
├── parallel
│   └── "context" branch
│       └── retriever      <- documents produced here
└── model                  <- measurement opened here
```

**The unit test passed anyway**, because it asserted only that
`handler._documents` had captured something — not that `rag_context`
reached the submitted payload. The notebook printed `rag_context : null`
and exposed it.

Fixed by keying the lookup on the shared **root**. The weak test was
replaced with a payload-level assertion, and
`test_retriever_is_not_an_ancestor_of_the_model_run` now pins the ancestry
fact that justifies the design.

### 3b. The refusals example demonstrated the wrong refusal — found by reading its output

`examples/02_refusals.py` claimed to show API failures (401/402/429,
unreachable) but used a provider reporting no usage. The handler therefore
refused *before* any network contact, and every case printed
`not_submitted_no_token_count`. The example taught the wrong lesson while
appearing to work.

Fixed with a usage-reporting model for those cases, and locked by
`test_examples.py`, which asserts that each claimed section shows its own
distinct status.

### 3c. The minimal example died on an optional provider — found by CI

`examples/01_minimal.py` imported `langchain_ollama` at module level. The
local environment had it installed for the execution proof, so this was
invisible; a clean environment — which is what a developer following the
README has — got `ModuleNotFoundError` before the example could report a
missing key.

Fixed by checking the key first, importing the provider lazily with an
actionable message, and declaring an `examples` extra that CI installs.
Both failure paths are now tested.

A fourth, smaller one: the CI wheel check used a bash heredoc, which is a
parse error in PowerShell on `windows-latest`. Every test passed there;
only the verification step was red. Moved to `scripts/check_wheel.py`.

## 4. Ecosystem findings

Two things learned about the surrounding product, reported rather than
silently worked around.

**Production serves `measurement_version 3.5.0`.** The SDK verifies only
`3.3.0` and `3.3.1`, deliberately — its own `docs/COMPATIBILITY_350.md`
says *"DO NOT add 3.5.0 to `verified_measurement_versions` yet."* So the
handler's drift warning fires on every real production use today. That is
correct behaviour, documented as limitation 1, and
`test_production_version_350_is_currently_unverified_and_warns` turns red
when the SDK qualifies 3.5.0.

**This integration contradicts a public document.** NeoMundi's product
architecture lists *"no framework hook, no auto-instrumentation"* as a
current limit, and marks TRACE 🟡. Its §8 forbids describing in the
present tense a capability not marked 🟢. **That document must be updated
alongside the first release**, in another repository — flagged in the PR,
not changed unilaterally.

Separately, and outside this mission's scope: the SDK's deployed wire
contract parity check currently fails, and its workflow is path-filtered
so it cannot detect the drift. Recorded for a follow-up mission.

## 5. Cost

| Item | Amount |
|---|---|
| Measurement API | 6 observations × 0.030 CHF = **0.18 CHF** |
| LLM | 0 — local Ollama `llama3.2:3b` |
| CI | GitHub Actions minutes only |
| Total | **0.18 CHF** |

Every observation was produced on the **service verification account**,
with `verification_account_guard.py` authorising it beforehand, and marked
`role=devrel-verify` / `excluded_from=Study2_Stage1_Stage2_Stage3`. No
pilot account was touched. The guard exists precisely because that went
wrong once before, on 2026-11-21.

The dry-run path (`--dry-run`, `submit=False`) was used first and cost
nothing, which is the pattern the README recommends to developers.

## 6. What this says about the DevRel system

What worked: fixing acceptance criteria before implementation made the
RAG defect undeniable rather than debatable; reusing the SDK's own test
tooling (`httpx.MockTransport`, the fake-key convention, a real production
fixture) removed most setup work; and producing the notebook and examples
as first-class deliverables found two defects the test suite missed.

What to carry forward: a local environment that has extra packages
installed will hide dependency defects, so a clean-environment check
belongs in every mission; and a test that asserts internal state instead
of observable output can stay green over a real bug.

## 7. Next

Not done here, each a separate decision:

- **PyPI publication.** The name is free; publishing is deliberate.
- **Making the repository public.** The only irreversible step in this
  mission, so it stays a decision rather than a default.
- **Updating `PRODUCT_ARCHITECTURE.md`**, which belongs to another
  repository.
- **The contract parity defect** in the SDK, as its own mission.

---

# Mission report — LangGraph compatibility, 2026-12-31

A second, separate mission against the same package. Its question was not
*"what should we build"* but *"does anything need building at all"*.

## 8. The answer: nothing in `src/`

**Not one line of `src/langchain_neomundi/` changed.** LangGraph 1.3.6 is
reached by the 0.3.0 handler unmodified, so the deliverable is a
**compatibility obtained by reuse** — the method already applied to Pydantic AI
over `otel-neomundi` — and not a `langgraph-neomundi` package.

The five measurements that decided it, all offline and free, are in
[`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md). The short
version: callbacks reach the nodes' chat models; token counts are the
provider's; a deterministic node and a real `ToolNode` are not measured; the
same handler attached twice is de-duplicated; every refusal survives the graph.

## 9. E2, and what the proof is worth

| | |
|---|---|
| protocol, frozen **before** measuring | [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md), commit `a02392e` |
| observations submitted | **3** — one per model call, none for the deterministic step |
| re-read as persisted | **3/3**, HTTP 200, `measurement_version` 3.8.0 |
| provider token counts | 38, 37, 36 — `model_source` `served` on all three |
| cost | **0.09 CHF**, ceiling 0.12 CHF enforced before sending |
| proof | [`evidence/langgraph_e2_qualification_20261231T105756Z.json`](evidence/langgraph_e2_qualification_20261231T105756Z.json) |

All four success criteria fixed in § 7 of the protocol were met, and the
control is carried **inside** the proof file — `model_calling_nodes: 3`,
`outcomes_recorded: 3`, `deterministic_step_result: 42`,
`node_replies_collected: 3` — so H1 and H4 are checkable from the artefact
alone rather than from this report.

## 10. 🔴 The service-account guard: what actually ran

`tools/qualify_e2.py` wrote, into this proof as into every other,
*"service verification account; guard authorised before this run"*. **That
sentence was unconditional** — it appeared even in a `--dry-run` that reads no
key and touches no account — so it is not evidence and is not cited as such.
It has been made conditional in the harness as part of this mission.

What is actually established, stated here because the harness cannot witness
it: `verification_account_guard.py` **was run before the measurement and
returned exit 0**, `AUTORISE`, confirming the key belongs to the service
account `d81bab2b-1936-4f80-bbb4-82b1a024e96f`
(`sebastienlecca+ctverify@gmail.com`).

⚠ **And by which route it concluded, which matters.** The guard reported
*"Verification hors ligne — aucune requete emise, aucune observation creee,
aucun debit"*: it matched the key's recorded fingerprint locally, and did
**not** read `client_id` back from `GET /v1/reports/snapshot`. So what is
established is *this key is the service account's registered key*, not *the
API answered under that account id on this date*. Those are different claims
and only the first was made.

Observations carry `role=devrel-verify` and
`excluded_from=Study2_Stage1_Stage2_Stage3`, so they never enter Station's
scientific data. No pilot account was touched and `NEOMUNDI_API_KEY` was never
used.

## 11. Two defects of mine, and one that will outlive this mission

Both were found by **running** the probe, never by reading it.

- The probe's graph state had no reducer, so each node **replaced** the
  accumulated replies: the control record reported one reply for three model
  calls. A control that under-reports is worse than none — it would have been
  read as a defect of the host.
- 🔴 **`Annotated` in a `TypedDict` under `from __future__ import annotations`
  raised `NameError` inside `StateGraph`.** `typing.get_type_hints` resolves a
  deferred annotation against `sys.modules[cls.__module__].__dict__`, and a
  probe loaded by `spec_from_file_location` is **not registered there**. Any
  future probe whose host library reads its type hints would have paid the same
  hour, so the fix went into the shared harness — `sys.modules[spec.name] =
  module` before `exec_module` — and not only into this probe.

## 12. What is explicitly NOT claimed

- **E3 is not reached.** It requires an independent third party to reproduce
  this, with a verifiable reference. Nothing here substitutes for that.
- **No PyPI release.** The package is unchanged at 0.3.0; nothing was published
  and nothing is announced as published.
- **A compatibility's `evidence_level` is declared, not computed.**
  `check_conformance.py` verifies a proof file for a connector's level and does
  not do so for a compatibility's. This E2 is worth exactly the proof named
  beside it — which is why the proof exists.
- **Volume, concurrency in production, another provider, another model**: none
  of them. Three sequential model calls in one graph run are three sequential
  model calls. Concurrency is covered offline only.
- **LangGraph Platform**, the hosted service: out of scope entirely.

## 13. The outside developer's path, exercised from a clean environment

Preparing for E3 means the path has to work for someone who has none of this
repository. Measured on 2026-12-31, in a **fresh virtual environment** with no
NeoMundi source on `PYTHONPATH`:

```sh
python -m venv fresh && fresh/Scripts/python -m pip install langchain-neomundi langgraph
PYTHONPATH= fresh/Scripts/python 03_langgraph_recipe.py
```

Resolved from PyPI: `langchain-neomundi` **0.3.0**, `langgraph` **1.3.6**,
`langchain-core` 1.9.8, `neomundi` 2.3.1. The recipe ran to completion, **exit
0**, with no key, no provider and no socket — so the key-free LangGraph path is
**exercised from the published artefact**, not only from this tree.

🔴 **This is not E3.** E3 requires an *independent third party* to reproduce
the qualification and leave a verifiable reference. Running the published
artefact ourselves removes one obstacle from their path; it does not stand in
for them.

---

# Mission report — LangGraph requalified on OVH, 2026-12-31

A third mission against the same package, and again **not one line of
`src/langchain_neomundi/`**. Its question was narrow: does the published
compatibility hold when the qualification is driven from the registered OVH
inference VM rather than a developer workstation?

## 14. The result

| | |
|---|---|
| protocol, frozen **before any inference** | [`docs/EXPERIMENT_PROTOCOL_OVH_20261231.md`](docs/EXPERIMENT_PROTOCOL_OVH_20261231.md), commit `6406f21` |
| driven from | the registered OVH inference VM, host check passed on site |
| model | `ministral-3b-2512`, hosted, OpenAI-compatible endpoint |
| observations submitted | **3** — one per model call, none for the deterministic step |
| re-read as persisted | **3/3**, HTTP 200, `measurement_version` 3.8.0 |
| token counts | 15 / 17 / 18, `model_source` `served` on all three |
| deterministic step | **42** |
| NeoMundi cost | **0.09 CHF**, ceiling 3 enforced before sending |
| proof | [`evidence/langgraph_ovh_e2_qualification_20261231T141735Z.json`](evidence/langgraph_ovh_e2_qualification_20261231T141735Z.json) |

All five success criteria fixed in § 8 of that protocol were met, including
**H5**: the shipped package is byte-identical across both qualifications.

## 15. 🔴 The host check, stated precisely

`require_ovh_model_host()` was executed **on the VM** and passed; the same code
with its identity path pointed elsewhere **refused**. Both halves matter — a
check that cannot fail is not a check. The SHA-256 of the instance identity
equals the pin already published in `tools/qualification_host.py`. No address,
hostname or account identifier is reproduced in this repository.

## 16. 🔴 The service-account guard, and the sentence that is now conditional

`verification_account_guard.py` ran **before** the protocol was frozen and
returned exit `0`, `AUTORISE`, on the service account. ⚠ **By its offline
fingerprint route** — it reported *"Vérification hors ligne — aucune requête
émise"* — so what is established is *this key is the service account's
registered key*, not *the API answered under that account id today*.

🟢 And the proof file now says so itself: the harness line that used to read
*"guard authorised before this run"* in **every** proof, dry runs included, was
made conditional during the previous mission. This proof reads *"the guard is
run separately and its result is recorded in the integration's mission
report"* — which is this section.

## 17. The authorisation, which is not the previous one

The historical run was authorised for the historical run. This one carries its
own: the owner's written mission of 2026-12-31, *"Requalifier la compatibilité
LangGraph sur OVH"*, fixing three observations, 0.09 CHF projected and a 0.12
CHF ceiling. The proof records that authorisation verbatim, not the earlier one.

## 18. What this does NOT establish

- **Not a model-to-model comparison.** `llama3.2:3b` is not offered by the
  endpoint used; `ministral-3b-2512` was substituted and declared before the
  shot. The two runs share a graph, not a model.
- **Not a statement about volume or concurrency.** Three sequential model calls
  in one graph run, twice, are six sequential model calls.
- **Not E3.** That requires an independent third party, and nothing here
  substitutes for it.
- **Not a verified model-side cost.** The endpoint returns no billed amount; the
  proof carries the token totals instead, so the arithmetic is anyone's to do.
- **Not a qualification of the VM's own Ollama path**, which § 14.1 of
  `LIMITATIONS.md` records as unusable by this probe and which this run does not
  exercise.

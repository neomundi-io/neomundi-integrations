# Known limitations

Each item was **measured on 2026-12-29**, not assumed. Unless stated
otherwise: `neomundi` 2.3.1, `openai` 3.76.1, `opentelemetry-sdk` 1.46.2,
Python 3.12.10 on Windows 11, FinRobot V2 at
`6b1a4f7588b9ce32aecd4bdd454f9d73c6b9b44e`. The probes that established
each point are in `observation/` and `tests/`, and their outputs are in
`evidence/`.

🔴 **`pydantic-ai` is deliberately NOT in that list, because it is not one
version.** Two were in play on 2026-12-29 and each item below names its
own. Read **§10** before reading any other section: a silent downgrade,
caused by this package's own pin, means the reuse probe ran on **2.85.0**
while the E2 qualification and every observation ran on **1.107.12**.
The offline suite is now run on **both**.

Read this before relying on any NeoMundi score produced through this
package.

---

## 1. It does not check that a narrated figure is the right figure

🔴 **This is the first thing to understand, because the package's
subject is financial narration.**

NeoMundi measures the **interaction**: the effective prompt FinRobot
composed, the reply, the provider's token count, the latency of the
provider call, with provenance. That is behavioural measurement.

It is **not** an accounting verification. Nothing in a NeoMundi
observation says whether `120` was the revenue, whether the period was
right, or whether the caveat survived.

The bounded observation in `docs/EXPERIMENT_PROTOCOL.md` answers that
question — with a **separate, deterministic checker** against a
**separate** business reference. The two results are published side by
side and are **not** claimed to predict one another.

FinRobot's own `narrative_numeric_grounding` does not do it either: its
docstring says it "does not try to … cross-check against the prompt's
actual whitelist", and the December 16 probe confirmed on the real
function that a thesis whose figures *contradict* the fixture raises no
warning.

## 2. Reuse was tested first, and the reason it failed is specific

🔴 **A dedicated package was not the first choice.** Both candidates
were driven against the genuine upstream `run_qa` before this one was
written. The run is in `evidence/reuse_probe_*.json`.

| candidate | result on `run_qa` |
|---|---|
| `otel-neomundi` 0.2.0 + Pydantic AI's own instrumentation | `not_submitted_ambiguous_spans` |
| `finrobot-neomundi` 0.1.0 | measured, 547 tokens read from the provider body |

Two obstacles, measured, and only one of them is a passing defect:

* **A — two GenAI-shaped spans.** On pydantic-ai 2.85.0 the agent-level
  span `invoke_agent <name>` carries `gen_ai.operation.name =
  "invoke_agent"`, which is one of `otel-neomundi`'s GenAI markers, next
  to the `chat <model>` span. Two markers in one interaction, so the
  processor refuses rather than guess. Declaring a count from outside
  does not change it.
* **B — the count is out of reach, structurally.** `run_qa` returns a
  `str`. There is no `RunResult`, so no `usage()`, so nothing an
  application can declare — and `otel-neomundi` never submits a span's
  own count, by design ([its LIMITATIONS §1](../otel/LIMITATIONS.md)).
  **B would remain even if A were fixed tomorrow.**

⚠ **A side finding, reported and not fixed here.** Obstacle A is not
specific to FinRobot. `integrations/otel`'s own published recipe
`examples/06_pydantic_ai_recipe.py`, whose `pydantic-ai` compatibility
is declared E2 **at pydantic-ai 2.84.0**, prints `expected pattern (A
refuses honestly, B measures): False` on 2.85.0 — both configurations
return `not_submitted_ambiguous_spans`. That belongs to the `otel`
integration, not to this pull request.

## 3. `finrobot` is not a dependency, and cannot be

The name `finrobot` on PyPI is **V0**, the AutoGen teaching package. V2
Desktop — the PydanticAI code base this measures — lives in
`finrobot_desktop/` inside the repository and **publishes no wheel**.

Consequences you will meet:

* `pyproject.toml` depends on `pydantic-ai`, not on `finrobot`;
* the upstream suite (`tests/test_upstream_qa.py`, 4 tests) **skips**
  unless `FINROBOT_DESKTOP` points at a checkout, and says so rather
  than passing on a double;
* a V2 checkout needs `aiosqlite` and `tzdata` on top of this package's
  dependencies before `finrobot.engine.analysis.qa` imports at all —
  measured, on a clean environment.

## 4. Streams are not measured

`request_stream` is passed through untouched and recorded as
`not_submitted_streamed`. A stream's usage arrives incrementally and, on
several providers, only when the caller asked for it; measuring streams
*sometimes* would be worse than not measuring them.

FinRobot V2's workflows call `agent.run`, not `agent.run_stream`, so
this does not affect `run_qa` or the pipelines. It would affect an
application that streams through a wrapped model.

## 5. A zero token count is read as *absent*, not as zero

PydanticAI's `RequestUsage` defaults `input_tokens` and `output_tokens`
to `0`. A provider that published no `usage` block is therefore
indistinguishable, at that layer, from one that published zeros. This
package treats a non-positive half as **absent** and refuses.

That is a deliberate asymmetry, and it has a cost: a hypothetical
provider that genuinely served a completion for zero input tokens would
be refused. No such provider is known; a fabricated count would be
worse.

## 6. On the OpenAI chat route, a partial `usage` never reaches us

Measured on **both** supported bounds: pydantic-ai validates the body against
`LenientChatCompletion`. A `usage` block missing any of
`prompt_tokens` / `completion_tokens` / `total_tokens` raises
`ModelInvalidResponseError` **before** this package sees anything — the
host call fails, the exception reaches the application, and nothing is
billed (`NOT_SUBMITTED_APPLICATION_ERROR`).

So on that route the refusal is upstream's, not ours. Ours is still
there for a future PydanticAI that tolerates a partial block, and
`tests/test_refusals.py` locks it.

⚠ The exception **class** differs between the bounds —
`UnexpectedModelBehavior` on 1.107.12, `ModelInvalidResponseError` on
2.85.0. The suite asserts the behaviour, not one spelling; pinning the
class is what made the test fail when the host version moved.

## 7. `RequestUsage.cost` exists on 2.85.0 only, and is never submitted

pydantic-ai 2.85.0 ships `genai_prices` and exposes `usage.cost`. That
is a **price estimate computed locally from a price table**, not a cost
the provider reported. This package submits `cost=None`, always. An
estimated cost in an audit record is a fabricated measurement.

⚠ Measured on 1.107.12: `RequestUsage` has **no `cost` field at all**
there, though `genai_prices` is installed as a transitive dependency. The
refusal is therefore moot on that bound and binding on the other — which
is the reason it is written as a rule and not as a version check.

## 8. The step name is your declaration, not an observation of FinRobot

`recorder.step("qa:FIN-001")` labels the requests made inside it.
FinRobot does not announce its workflow steps, so this label is
**yours**: it is as accurate as your placement of the `with` block. It
is sent as `metadata.finrobot_step`, and the API **does not persist
metadata** — the durable join is `(run_id, sequence) -> request_id`,
kept on your side.

## 9. pydantic-ai checks for updates over the network, once a day

Measured on 2.85.0: importing and running an agent prints a banner and
performs a **daily version check over HTTP**. A test suite that must
open no socket has to set `PYDANTIC_AI_NO_BANNER=1` and
`PYDANTIC_AI_NO_VERSION_CHECK=1` before the import — `tests/conftest.py`
does, and that is why.

## 10. The host's version was not recorded, and a downgrade went unnoticed

🔴 **A defect in this delivery, found and corrected on the same day it was
introduced. It is listed here rather than quietly fixed because the
record it corrupted is an evidence record.**

What happened, established on one clock by file modification times:

| time (UTC) | artefact | `pydantic-ai` |
|---|---|---|
| 09:43:39 | `evidence/reuse_probe_*.json` | **2.85.0** |
| 09:46:34 | `pydantic_ai-1.107.12.dist-info` | ⬇ **the downgrade** |
| 09:48:22 | `evidence/dry_run_*.json` | 1.107.12 |
| 09:49:48 | `evidence/e2_qualification_*.json` | 1.107.12 |
| 09:51:54 | `evidence/observation_…095154Z.json` | 1.107.12 |
| 10:00:48 | `evidence/observation_…100048Z.json` | 1.107.12 |

**The cause was this package's own pin.** `pyproject.toml` declared
`pydantic-ai>=1.70.0,<2`, so installing `finrobot-neomundi` into an
environment holding 2.85.0 downgraded it. FinRobot V2 itself declares
`pydantic-ai>=1.70.0` with **no** upper bound, so a FinRobot environment
resolves to 2.x: the pin did not protect anything, it silently changed the
host under the measurement.

**Why it was invisible.** The evidence files recorded `neomundi` and
`python` — and **not `pydantic_ai`**, the host library, the one that
matters. The API introspection had been done *before* installing this
package, so `2.85.0` was observed, written down, and then quietly stopped
being true.

**What was wrong in this repository, and is corrected:**

* `INTEGRATION.yaml` said `compatibility.target.verified: "2.85.0"`. The
  E2 proof was produced on 1.107.12. Both are now named, with which
  artefact belongs to which.
* This file's header announced 2.85.0 for everything.

**What is corrected going forward:** `observation/run_observation.py`
records `pydantic_ai.__version__` in every result file, and the pin is
`<3` with **both** bounds exercised — 94 offline tests green on 1.107.12
and on 2.85.0.

⚠ **One behaviour genuinely differs between the two**, which is why
running on both is not ceremony: on a `usage` block missing a field, the
agent raises `UnexpectedModelBehavior` on 1.107.12 and
`ModelInvalidResponseError` on 2.85.0. Both refuse; only the class
differs, and the suite now asserts the behaviour rather than one spelling.

🔴 **What was NOT re-run.** The E2 proof file still records a run made on
1.107.12. It is not retroactively edited — evidence is not rewritten —
and `INTEGRATION.yaml` now states that version explicitly.

## 11. Evidence level E2 — and what E2 does not say

E2 means: real model calls through the real upstream workflow, real
submissions to `https://api.neomundi.io`, each observation **re-read**
from the API as persisted. The proof is in `evidence/`.

🔴 What it does **not** establish:

* **any provider other than a local Ollama**, and no model other than
  `llama3.2:3b`. Three sequential calls are three sequential calls.
* **more than one `pydantic-ai` version at a time.** The E2 proof was
  produced on **1.107.12** (§12). The suite passes on 2.85.0 as well, but
  no observation has been submitted from 2.85.0.
* **volume or concurrency.** Nothing here was run in parallel.
* **any FinRobot workflow other than `run_qa`.** The equity-research and
  valuation pipelines pass through the same `create_model` seam, which
  is why the binding should cover them — *should*, by reading the
  source, not because they were run.
* **the served `measurement_version`.** It is recorded from the API's
  own answer. Note that the version served is not in the `neomundi`
  2.3.1 SDK's `verified_measurement_versions` tuple
  `('3.3.0', '3.3.1', '3.5.0')`; the outcome reports that as
  `measurement_version_verified: false` rather than hiding it.

## 12. Maturity is `experimental`, and the package is one day old

The evidence axis and the maturity axis are separate. E2 says real calls
were measured and re-read. It says nothing about how much code has been
exercised by how many people. This package was written on 2026-12-29.

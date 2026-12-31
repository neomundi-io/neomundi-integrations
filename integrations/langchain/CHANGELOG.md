# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## Unreleased

🔴 **Still no package change.** The OVH requalification below touched the probe,
the documentation and the manifest — **not one line** of
`src/langchain_neomundi/`. That was hypothesis H5 of its protocol, and it held:
the package is byte-identical across both qualifications. The version stays
0.3.0 and no release is implied.

### Added

- 🟢 **LangGraph requalified from the registered OVH inference VM, 2026-12-31.**
  Second protocol frozen beforehand
  (`docs/EXPERIMENT_PROTOCOL_OVH_20261231.md`), same four-step graph and same
  three prompts, against `ministral-3b-2512` over an OpenAI-compatible
  endpoint: **3 observations submitted, 3/3 re-read as persisted** under
  `measurement_version` 3.8.0, deterministic step **42**, token counts 15/17/18
  taken from what the provider published, 0.09 CHF. Proof:
  `evidence/langgraph_ovh_e2_qualification_20261231T141735Z.json`.
  🔴 **The original workstation proof is retained, not retired.** Both files
  live side by side and the catalogue names both.

- `qualify.py` gains a **declared** provider switch.
  `NEOMUNDI_QUALIFY_PROVIDER` selects `ollama` (default, historical) or
  `openai_compatible`, whose base URL and model must be stated — a default base
  URL would silently point a qualification at the wrong service — and whose key
  is read from the environment, never from an argument.
  🔴 `require_ovh_model_host()` runs on **both** paths.

### Fixed

- 🔴 **The `openai_compatible` path imported its client BEFORE checking its
  configuration**, so a machine missing the optional `langchain-openai` died on
  `ModuleNotFoundError` and the operator was told the wrong thing — the refusal
  they had actually earned never fired. Found by the new test, not by reading
  the code. ⚠ The same ordering defect was caught by CI once already, in
  `examples/01_minimal.py`; `tests/test_qualify_provider.py` locks this one, and
  a missing client now produces an instruction rather than a traceback.

### Added, continued

- `tests/test_qualify_provider.py` — 10 tests over the probe's provider switch:
  the host check fires for **both** providers, a missing base URL and a missing
  key are each refused **by name**, an unknown provider is refused naming what
  was set, the key is read from the environment rather than an argument, and the
  real probe driven offline still yields three measured calls plus a control
  record carrying its provider. The suite goes from 121 to **131** collected.
- `langchain-openai>=1.0` in the `dev` extra. 🔴 Never a runtime dependency.

### Measured

- 🔴 **The pinned VM does not expose Ollama on its own loopback**, which is what
  `qualify.py` assumed. Its Ollama container runs inside a pod whose network is
  `none`, publishes no port, and from inside that namespace the measurement API
  is unreachable (`000` against `200` from the host). `llama3.2:3b` **is** there
  with its original digest `a80c4f17acd5` — and a probe still cannot use it,
  because one process needs the model and the API at once. Recorded in
  `LIMITATIONS.md` § 14.1 rather than worked around.


🔴 **No package change.** The LangGraph qualification below added documentation,
tests and a manifest declaration — **not one line** of `src/langchain_neomundi/`.
That is the finding, not an omission: the handler already reached LangGraph
unmodified, so the version stays 0.3.0 and no release is implied.

### Added

- 🟢 **LangGraph qualified as an explicit compatibility, E2.** Measured
  2026-12-31 against the protocol frozen beforehand in
  `docs/EXPERIMENT_PROTOCOL.md`: one real four-step LangGraph 1.3.6 graph,
  three model calls to a local Ollama 0.40.25 (`llama3.2:3b`), **3 observations
  submitted and 3/3 re-read as persisted** under `measurement_version` 3.8.0,
  0.09 CHF. The graph's deterministic step ran (42) and carried no observation.
  Proof: `evidence/langgraph_e2_qualification_20261231T105756Z.json`.

  What made a second package unnecessary, and it was measured rather than
  assumed: a handler passed in `config={"callbacks": [...]}` to `graph.invoke()`
  is delivered by LangGraph to the chat models **inside the nodes**, with the
  provider's own `usage_metadata`, three levels of lineage (graph root → node →
  model call) and no observation attributed to a node that computes. See
  `docs/ARCHITECTURE_DECISION.md`.

- `docs/ARCHITECTURE_DECISION.md` and `docs/EXPERIMENT_PROTOCOL.md`.
- `qualify.py`, the E2 probe for the shared `tools/qualify_e2.py` harness. It
  accepts a `chat_model`, so the offline suite drives the probe's real logic
  with no socket.
- `examples/03_langgraph_recipe.py` — a real graph, no key, no provider, no
  network. 🔴 It **demonstrates** the duplication trap rather than describing
  it: two distinct handler instances, one at compile time and one at invoke
  time, each submit.
- `tests/test_langgraph_compatibility.py` — 21 tests over a real `StateGraph`:
  one observation per model call, none for a deterministic node, none for a
  real `ToolNode`, the provider's own count, an incoherent count refused, a
  model raising inside a node, sampling at zero, **six** distinct API failures
  none of which reach the graph, the duplication trap, and concurrency both
  isolated and shared, and the submitted body confronted field by field with what
  LIMITATIONS.md § 13.2 claims it carries. The suite goes from 98 to **121**
  collected.
- `langgraph>=1.0,<2.0` in the `dev` and `examples` extras. 🔴 Never a runtime
  dependency: the handler needs no adapter, and LangGraph is there only so the
  claim can be falsified.

### Fixed

- Two defects of my own, both found by running the probe rather than reading it,
  and kept here because the second will bite the next integration too:
  - the probe's graph state had no reducer, so each node **replaced** the
    accumulated replies and the control record reported one reply for three
    model calls;
  - `Annotated` in a `TypedDict` under `from __future__ import annotations`
    raised `NameError` inside `StateGraph`. `typing.get_type_hints` resolves a
    deferred annotation against `sys.modules[cls.__module__]`, and a probe
    loaded by `spec_from_file_location` was never registered there. The shared
    harness now registers it.

## 0.3.0 — released 2026-12-27

Le parcours sans cle -- `local.py`, `Outcome.prepared`, `summary()` --
et la lecture du modele SERVI. Deux surfaces publiques nouvelles, donc
une version mineure et non un correctif.

### Changed

- `model_name` is now the model that **served** the call when the
  `LLMResult` handed to `on_llm_end` names it (`model_name` under
  `message.response_metadata`, `generation_info` or `llm_output`), and the
  model you **asked for** otherwise. Before, it was always the asked one, so a
  gateway or alias that rerouted the call produced a measurement attributed
  to the wrong model. Measured on `langchain-openai` 1.8.5, plain and stream.
  Two different served names for one run are not arbitrated: the asked name
  is kept. See `LIMITATIONS.md` §4, rewritten -- its stated reason (*« The API
  does not publish which model actually served a request »*) did not hold for
  this hook.

### Added

- `Outcome.model_source`: `"served"`, `"asked"`, or `None` when no name
  exists. Says where `model_name` came from.

- 🟢 **A real key-free path.** `NeoMundiCallbackHandler(submit=False)` now
  builds with **no client, no `api_key` and no `base_url`**. It captures each
  model call, prepares the payload that *would* be submitted, and opens no
  socket. The mechanism is the one `litellm-neomundi` already proved; nothing
  new was invented.
- **`Outcome.prepared`** — a read-only mapping of what *would* be submitted:
  token count, observed latency, model, mode, source type, RAG context
  **count**, metadata **keys**, and the **lengths** of the prompt and
  response. 🔴 Never their text, which is the SDK's own rule applied here for
  the same reason.
- **`handler.summary()`** — one readable block answering, in order: what did I
  see, what is ready to measure, and what cannot be and why. ⚠ It says *ready
  to measure*, never *measured*: a local capture is not a NeoMundi
  measurement, and the two must never read alike.
- **`examples/00_cinq_minutes_sans_cle.py`** — runs on a bare install, no key,
  no provider, no network. Executed as published.
- 24 acceptance tests (`tests/test_sans_cle.py`), written before the code.

### Fixed

- 🔴 **The published 0.2.1 page promised what the package refused.** It said
  *"Wire it up for free first. `submit=False` measures latency locally and
  opens no socket"* with a `client_or_credentials` placeholder, while all
  three key-free forms raised `ValueError`. Measured in a clean environment
  from PyPI on 2026-12-03. ⚠ The README **on `main`** did disclose it and
  prescribed a placeholder key; that workaround is no longer needed.
- The error raised when a key really is required now **names the way out**,
  as five sibling connectors already did: *"…or submit=False to capture and
  prepare locally, without a key."*

### Unchanged

- 🟢 **Backward compatible.** `client=`, `api_key=`+`base_url=`, and either
  with `submit=True`/`False` behave exactly as before. The only difference is
  that `client=None, submit=False` builds instead of raising.
- 🔴 No measurement engine, no score, no threshold, no local judgement — and
  no new dependency.


## 0.2.1 — released 2026-11-30

### Fixed

- The quickstart notebook stopped at section 8 with an `AttributeError`: it
  still called `_warn_on_version`, which 0.2.0 removed. CI does not execute
  notebooks, so this was found by running it. Section 8 now shows the drift
  through the real path: a mocked response serving an unverified version
  produces exactly one `RuntimeWarning`, emitted by the SDK, and the
  measurement is still submitted.
- `__version__` said `"0.1.0"` in 0.2.0. It now matches `pyproject.toml`.
- `INTEGRATION_CONTRACT["neomundi_min"]`, `verified_against["neomundi"]` and
  `INTEGRATION.yaml`'s `neomundi_sdk` said `2.1.0` under a `>=2.2.0` floor.
  They now say `2.2.0`.
- The README said production ran a measurement version the SDK had not
  qualified, and that the handler warned. Neither has been true since 0.2.0.
- Dead references to `KNOWN_LIMITATIONS.md` and `docs/VALUE.md` (the files
  are `LIMITATIONS.md` and `VALUE.md`).

### Added

- `tests/test_package_metadata.py`: `__version__`, the contract's SDK floor
  and the manifest are confronted with `pyproject.toml`, and the notebook
  builder may not call a handler attribute that does not exist.

## 0.2.0 — released 2026-11-26

### Changed

- 🔴 **Requires `neomundi>=2.2.0`.** The floor rises because the SDK now
  performs the measurement-version comparison itself; below 2.2.0 nothing
  would warn once this handler stopped.
- The handler no longer emits its own measurement-version `RuntimeWarning`.
  On `neomundi` 2.2.0 one version drift produced **two identical warnings**,
  proven by execution. The SDK is the single source of truth, and it warns
  for direct SDK users too, which this handler never could.
  `Outcome.measurement_version` is unchanged: recording the version is still
  this integration's job.

### Fixed

- `LIMITATIONS.md` §1 said production ran a measurement version the SDK had
  not qualified. It has, since 2026-11-26, on live REST and SSE evidence.

## 0.1.1 — never uploaded; its fix shipped in 0.2.0

### Fixed

- Every `[project.urls]` entry pointed at `neomundi-io/langchain-neomundi`,
  the standalone repository this integration lived in before it moved into
  the library. That repository is archived and read-only, so `Issues` was
  functionally dead: an archived repository accepts none. All five links now
  point at the library, where the code and the issue tracker actually are.

  Found by verifying the published package from PyPI rather than from the
  working tree. 0.1.0's metadata is immutable, so it keeps the old links;
  see `LIMITATIONS.md`.

## 0.1.0 — released 2026-11-26

First release. Measures LangChain LLM interactions through the NeoMundi
measurement API.

### Added

- `NeoMundiCallbackHandler`, a `BaseCallbackHandler` that drives the
  `neomundi` SDK's `client.trace()`. Latency, correlation and submission
  discipline are the SDK's; nothing is reimplemented.
- RAG context captured automatically from `on_retriever_end` and attached
  to the measurement as `rag_context`, matched to its LLM run by ancestry.
- `Outcome`, an explicit record of what happened to every run, with seven
  statuses. No decision is silent.
- Deterministic sampling via `sample_rate`, keyed on the run id so a
  sampled trace is reproducible. `sample_rate=0.0` opens no socket.
- `submit=False` to wire the integration up at zero cost.
- A warning, emitted once per handler, when the served
  `measurement_version` is not among those the installed SDK verified.

### Guarantees, each covered by tests

- **No exception reaches the host chain** — verified against a real LCEL
  chain under six distinct API failures, plus an injected defect inside the
  handler itself and a caller's broken `on_outcome` sink.
- **No token count is ever invented.** A provider that reports no usage
  produces no observation.
- **No content in an `Outcome`.** Prompts, responses, keys and exception
  messages are all absent; only the exception class name is kept.

### Verified against

- `neomundi` 2.1.0, `langchain-core` 1.8.5, Python 3.11–3.13.
- 54 offline tests, no network and no credentials required.
- One real-execution proof: 6 observations submitted to
  `https://api.neomundi.io` from a real chain driving a real local LLM, all
  6 read back as persisted. See `evidence/`.

### Known at release

Production serves `measurement_version 3.5.0`, which the SDK has
deliberately not qualified. See `KNOWN_LIMITATIONS.md` §1.

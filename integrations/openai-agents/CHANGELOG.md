# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## 0.1.1 — released 2026-11-30

### Fixed

- 🔴 **The offline suite sent trace metadata to OpenAI when the developer had
  an `OPENAI_API_KEY`.** The Agents SDK's default exporter flushes at
  interpreter shutdown -- *after* every fixture has torn down, so the per-test
  `monkeypatch.delenv` had already been undone. Measured on 2026-11-30: the
  suite printed `46 passed` and then three times
  `[non-fatal] Tracing client error 401`. ⚠ **Nothing failed and nothing
  warned**: the promise at the top of `tests/conftest.py` -- *no network, no
  real key, no cost* -- held only because that key happened to be invalid. The
  key is now removed at **module import**, for the whole process. Verified with
  a key deliberately present in the environment, and with a counter-test
  confirming the shell really exported it: the suite now prints
  `OPENAI_API_KEY is not set, skipping trace export`. No production code
  changed.

- 🔴 **The published 0.1.0 page on PyPI underclaims this integration.** It
  states evidence level **E1**, maturity **experimental** and **zero**
  observations submitted, while the library's generated registry computes
  **e2** from **4** real observations, all four re-read as persisted on
  2026-11-26. The source in this repository has said `e2` and `beta` since
  that qualification; only the index was left behind, and **PyPI metadata for
  a released version is immutable**. This release exists so the index serves
  what the evidence supports. No code changed, and no measurement changed.
- ⚠ The direction matters: this was an **under**claim. The package was never
  presented as better than it is — it was presented as **weaker**, which costs
  catalogue eligibility rather than trust.
- 🔴 **And one claim on that page was not an underclaim but a falsehood**: the
  install section read *"Not on PyPI yet, so `pip install
  openai-agents-neomundi` does not work. Install from this repository:"*,
  followed by a `git+https://` command. ⚠ It was false from the instant the
  upload succeeded on 2026-11-26, and the README was repaired on `main` the
  next day — but **a version's metadata on PyPI is immutable**. Found on
  2026-12-01 by reading pypi.org: **five of the library's ten published
  packages** served the same class of sentence.
- Both READMEs now state what the wheel does **not** ship: `examples/`,
  `notebooks/` and `evidence/` live in the repository, so every path stated
  relative to them is a repository path, not a file an install contains.
  Measured on 2026-12-01 against the eight published wheels.

### Guarded

- `tools/check_pypi_consistency.py --dist` now refuses, in `ci.yml` and in
  `release.yml`, any distribution whose long description denies the index it
  is about to reach. 🟢 **Measured against the artefact really uploaded**: the
  wheel built at `openai-agents-v0.1.0` is refused by it, and the wheel built
  here passes.

## 0.1.0 — released 2026-11-26

First release. Measures the model calls an OpenAI Agents SDK run makes.
Evidence level E1: offline only.

### Added

- `NeoMundiTraceProcessor`, an Agents SDK `TracingProcessor` driving
  `NeoMundiClient.govern`. `install()` appends it with `add_trace_processor`
  and evicts nobody.
- Each `ResponseSpanData` is measured with the provider's
  `response.usage.total_tokens`, taken literally, and the span's
  `ended_at - started_at`.
- Refused with a named status: `GenerationSpanData` (Chat Completions,
  LiteLLM), turn and task aggregates, tool / agent / handoff / guardrail
  spans, a missing or partial provider usage, a run without sensitive data,
  any response span while `AnyLLMModel` is loaded, a failed or incomplete
  call.
- Outcomes name the agent and the tools each model call requested, and
  the tool each tool span ran. Names only, never input or output.
- Submission on a worker thread with a bounded queue: `on_span_end` never
  waits for the network. `flush()` / `force_flush()` / `shutdown()`.
- One active processor per process through `install()`: a second install
  retires the first, so a re-run notebook cell does not bill twice.
- Deterministic sampling in the span id. `submit=False` runs every check
  with no key and no socket. `sample_rate` is settable at runtime as a kill
  switch.
- `qualify.py` for the E2 harness: four billed observations against
  Ollama's `/v1/responses`, two free refusals.

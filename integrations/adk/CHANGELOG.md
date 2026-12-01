# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## 0.1.1 — released 2026-12-01

🔴 **Documentation only.** `git diff adk-v0.1.0..adk-v0.1.1 -- src/` carries
nothing but the version constant. No behaviour changed, nothing was removed,
and 0.1.0 stays installable.

### Fixed

- 🔴 **The page PyPI served for 0.1.0 told the reader this package was not on
  PyPI.** Verbatim, on pypi.org from 2026-11-28 to 2026-12-01: *"Not
  published. This package is not on PyPI, and publication is blocked by a
  `Private :: Do Not Upload` classifier. It also depends on
  `otel-neomundi>=0.2.0`, which is not published either."* — under a heading
  reading *"Install: you cannot, yet"*. ⚠ **All three statements were false
  at the instant of the upload**: the classifier had been removed in the
  activation commit, and `otel-neomundi` 0.2.0 had been published hours
  earlier. The README was repaired on `main` on 2026-11-30, but **a version's
  metadata on PyPI is immutable** — only this release replaces the page.
- 🔴 **The same page declared evidence level E1 and "no real provider call has
  been made".** This integration has been **E2 since 2026-11-30**: four real
  model calls of a real ADK agent, 4/4 re-read from the NeoMundi API as
  persisted, `measurement_version` 3.5.0, 0.12 CHF
  (`evidence/e2_qualification_20261130T113205Z.json`). A published page that
  **underclaims** is a defect too.
- Both READMEs now carry the copyable `pip install adk-neomundi`, and the
  French page carries one at all — ⚠ it had none in any version until
  2026-11-30.

### Guarded

- `tools/check_pypi_consistency.py --dist` now refuses, in `ci.yml` and in
  `release.yml`, any distribution whose long description denies the index it
  is about to reach. 🟢 **Measured against the artefact really uploaded**: the
  wheel built at `adk-v0.1.0` is refused by it, and the wheel built here
  passes.

## 0.1.0 — released 2026-11-28

First shape. 🔴 **Evidence level E1**: offline tests only, **no real provider
call**. ⚠ **Publishing a package does not raise its evidence level**, and this
release does not pretend otherwise.

🟢 **Published after `otel-neomundi` 0.2.0, and in that order** -- the reverse
would have delivered a dependency **nobody can install**, which the CI matrix
proved on ten cells before the floor was corrected.

⚠ **PyPI is immutable for a given version.** What is written below cannot be
corrected afterwards; only a 0.1.1 could.

### Added

- `adk_neomundi.callbacks(processor)` — returns ADK's
  `before_model_callback`, `after_model_callback` and the mailbox that holds the
  interaction between them.
- `adk_neomundi.Mailbox` — **one slot**, and it **refuses** rather than
  overwrites. `mailbox.refused` counts the handovers turned away: ⚠ **a
  non-zero value means model turns ran unmeasured**.

### Measured, and not claimed beyond that

🔴 **`real_observations: 0`.** The chain was exercised end to end against
`google-adk` 2.15.1 with a **stub model** and a **fabricated** ground truth.
**Nothing here says anything about Gemini, about Google Maps, or about any
provider.** E2 needs a real, authorised call.

### 🔴 Deliberately NOT added

No span processor, no `Outcome`, no parentage, no refusal set, no token reading,
no deferred close, no correlation. **All imported from `otel-neomundi` 0.2.0**,
because none of them knows anything about Google.

⚠ **If a future change re-implements an `Outcome` here, it is a regression**,
not a feature.

### Measured

- **23 offline tests**, no credential and no socket;
- the full chain run end to end against `google-adk` **2.15.1** with a **stub
  model**: measurement **and** model-to-tool join both succeeded on the
  **default** telemetry schema, via `gen_ai.tool.call.result`;
- 🟢 **16 lines** of host-side logic, 1 span processor to register.

### What 0.1.0 does not establish

- 🔴 **no real provider call.** Stub model, fabricated ground truth;
- 🔴 **no parallel ADK agent** was exercised;
- **no streaming**;
- ⚠ the join needs `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=SPAN_ONLY`,
  and that switch puts tool content — possibly **personal data** — on spans.

# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## 0.2.0 — reviewed; upload pending

`confirm()` fait passer un score de `queued` a `persisted`, relu par son
identifiant. Surface publique nouvelle.

⚠ **Ce titre deviendra `released <AAAA-MM-JJ>`** quand l'artefact sera
sur PyPI, et pas avant : la porte exige une etiquette, une confirmation
tapee et une approbation humaine, dont la date est inconnue d'ici.

### Added

- **`NeoMundiLangfuseBridge.confirm(outcome)` — `queued` becomes `persisted`,
  or a named reason.** Reads the scores back with `GET /api/public/v3/scores`
  **by the bridge's own deterministic ids** (a same-named score written by
  anything else does not count), polling because Langfuse ingests
  asynchronously. Five outcomes, exported as `CONFIRM_OUTCOMES`: `persisted`,
  `not_persisted` (names the `missing` scores), `divergent` (an id came back
  with another value), `not_confirmed_read_failed` (exception class only),
  `not_confirmable` (never handed to Langfuse; opens no socket). Read-only,
  never raises, never contacts NeoMundi. `write()` is unchanged.
- `qualify_local.py`: the proof against a **self-hosted Langfuse run locally,
  with no account and no cost** — persisted, idempotent rewrite, overwrite
  caught as `divergent`, dropped write never `persisted`.
  `evidence/local_confirm_20261202T042433Z.json`.

### Changed

- LIMITATIONS §2: **Langfuse upserts on the score id** (one score per id, last
  value wins), observed on a self-hosted 4.91.0. Was *« not verified »*.

⚠ A new public API: the next release should be a MINOR (0.2.0). Evidence
level and maturity are unchanged — the local server proves `confirm()`, not a
new E2.

## 0.1.1 — released 2026-12-01

⚠ **Not documentation only**, unlike the three sibling 0.1.1 releases of the
same day: this release carries the behavioural fix that had been merged and
left unreleased since PR #38. It is a bug fix, so a PATCH is the right
number — but read the first entry below before upgrading.

### Fixed

- An observation on which the server attempted **no check**
  (`measurement.status == "not_attempted"` or `checks_attempted == 0`) no
  longer writes any numeric score, even for a signal still listed in
  `measured_signals`, and its summary carries `coverage: null` with a
  `coverage_withheld` reason instead of the conventional `1.0`. See
  `LIMITATIONS.md` §5. 🟢 Merged on `main` before this release and covered by
  the offline suite; 0.1.0 remains installable for anyone who depends on the
  old shape.
- 🔴 **The page PyPI served for 0.1.0 told the reader this package was not on
  PyPI.** Verbatim, on pypi.org from 2026-11-26 to 2026-12-01: *"Not on PyPI
  yet — `pip install langfuse-neomundi` does not work. Install from this
  repository:"*, followed by a `git+https://` command. ⚠ The sentence was
  false from the instant the upload succeeded, and the README was repaired on
  `main` the next day — but **a version's metadata on PyPI is immutable**, so
  the index kept serving it for five days.
- 🔴 **`langfuse_neomundi/__init__.py` still declared "Evidence level E1:
  offline only. No real Langfuse instance and no real measurement were
  used".** The integration has been **E2 since 2026-11-26**: two real
  measurements re-read from the NeoMundi API as persisted, and all six scores
  re-read from the Langfuse server
  (`evidence/e2_qualification_20261126T220436Z.json`,
  `evidence/langfuse_readback_20261126.json`). ⚠ That sentence was inside the
  wheel, so `help(langfuse_neomundi)` served it too.
- Both READMEs now carry the copyable `pip install langfuse-neomundi`.

### Guarded

- `tools/check_pypi_consistency.py --dist` now refuses, in `ci.yml` and in
  `release.yml`, any distribution whose long description denies the index it
  is about to reach. 🟢 **Measured against the artefact really uploaded**: the
  wheel built at `langfuse-v0.1.0` is refused by it, and the wheel built here
  passes.

## 0.1.0 — released 2026-11-26

First release. Writes NeoMundi measurements back into Langfuse as scores
on the trace. Evidence level E2 at release (proof: `evidence/e2_qualification_20261126T220436Z.json`). This line said
"E1: offline only" until 2026-11-27: it was written before the qualification.

### Added

- `NeoMundiLangfuseBridge.write()`, accepting a `neomundi.TraceRecord`, a
  `neomundi.GovernResult`, or a `langchain-neomundi` outcome, and writing:
  - one `NUMERIC` score `neomundi.<signal>` per signal the server declared
    measured, with the server's value unrescaled;
  - one `CATEGORICAL` summary `neomundi.measurement`, always, listing what
    was written and what was withheld and why.
- `request_id`, `measurement_version` and evaluator provenance in every
  score's metadata. Never prompt, response or suspect-phrase text.
- Score ids deterministic in (trace, `request_id`, score name).
- `dry_run=True`: compute the scores, hand nothing to Langfuse.
- `as_outcome_callback()` for `langchain-neomundi`'s `on_outcome`.
- `WriteOutcome` with five explicit statuses. No decision is silent, and no
  exception reaches the host.

### Known

- `queued` is not a delivery receipt; Langfuse drops scores on an API
  error. See LIMITATIONS.md §1.
- Through `langchain-neomundi` 0.1.0 only the summary is written. See §3.

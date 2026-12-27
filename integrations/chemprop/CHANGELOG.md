# Changelog — `chemprop-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-27

First version. Not published to PyPI.

### Evidence at E1, and E2 is not reachable through this design

Offline tests over the artefacts of a **real Chemprop 2.3.1 training run**,
executed on NeoMundi's OVH shared runner on 2026-12-27. No key, no socket, no
cost, and **Chemprop not installed** to run the suite.

🔴 **Nothing is submitted to the NeoMundi API, deliberately.** A Chemprop
artefact contains no textual generation, and the applicability of NeoMundi's
signals to molecular output was **measured and refuted** by the REINVENT 4 study
of 2026-12-26 — coherence does not separate real molecules (median 0.4343) from
character-shuffled nonsense (0.4270). Submitting measurement-free records to
display "E2" is what this library exists not to do. `LIMITATIONS.md` §1.

### Added

- `read_run()` — reads a `--save-dir` into a `RunProvenance`: resolved config,
  split indices, final metrics, per-artefact SHA-256.
- `RunProvenance.gaps` / `.is_reproducible` — the named list of what the run
  does not record about itself, and whether anything is missing.
- `DataReference` — the declared path plus a **SHA-256 computed here**, since
  Chemprop writes no fingerprint; `unreachable_because` when the file is gone.
- `SplitRecord` — sizes, `overlaps` and `is_disjoint`: the split is verified,
  not trusted.
- `read_predictions()` — row count and column names. 🔴 **Values are never read.**
- `installed_chemprop_version()` — the only place a version can come from.
- `docs/NATIVE_CAPABILITIES.md` — what Chemprop 2.3.1 writes, established by
  running it.

### 🟢 What Chemprop does better than most of this field

- `config.toml` records **40+ resolved parameters**, defaults included, and
  **both** seeds — `pytorch-seed` and `data-seed`.
- `splits.json` records the **exact row indices** of each partition, not their
  proportions. That is genuine reproducibility, and it is rare.

### 🔴 And the two absences that annul it

Searched for `version`, `chemprop`, `sha`, `hash`, `md5`, `commit` across
`config.toml`, `splits.json`, `hparams.yaml` and `metrics.csv`, then inspected
the root keys of `best.pt` (`hyper_parameters`, `output_columns`, `state_dict`).
Zero matches.

- **The Chemprop version is recorded nowhere**, the shipped model included.
- **The data is named by a relative path with no fingerprint** —
  `data-path = ["tiny.csv"]` is the whole reference.

⚠ And they combine: the exact split indices only mean something against the
same row order of the same file, which is exactly what is not pinned.

### ⚠ Two format traps, each with a test

- **`config.toml` is not valid TOML.** Chemprop writes bare words unquoted
  (`task-type = regression`); `tomllib.loads` raises. The reader quotes bare
  right-hand sides and parses again — a repair, and documented as one.
- **`metrics.csv` has two rows per epoch.** Lightning writes validation metrics
  and training loss on separate lines, each blank in the other's columns.
  Taking the last row silently drops half the metrics.

### Verified

- `chemprop` **2.3.1** (MIT), installed and run on Ubuntu, 4 vCPU, no GPU.
  ⚠ 81 packages, 6.1 GB — which is why it was not installed on the workstation.
- 🔴 `chemprop` is **not** a required dependency of this package.

### Scope and known limitations

- 🔴 Documentary governance only. No molecule is designed, generated, optimised
  or evaluated, and **NeoMundi claims no biological, chemical, therapeutic or
  clinical validation** of anything Chemprop produces.
- The fixture run used **12 trivial molecules and invented property values**. It
  establishes the artefact format and nothing else.
- `is_reproducible` is a statement about the artefacts, never about the science
  (`LIMITATIONS.md` §4).
- The version reported is the one **installed here**, not necessarily the one
  that produced the run (§3).

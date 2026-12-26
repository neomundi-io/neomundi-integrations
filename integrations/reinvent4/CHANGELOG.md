# Changelog — `reinvent4-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-26

First version. Not published to PyPI. First connector of the
**Molecular AI** category.

### Added

- `ReinventRunRecorder` — the attachment point. Reads a finished REINVENT
  run and turns it into at most one NeoMundi observation. `submit=False`
  by default: no key, no socket, no cost.
- `read_run()` / `read_molecules()` / `read_checkpoint_metadata()` — pure
  readers over REINVENT's own sampling CSV, resolved configuration JSON
  and `.prior` checkpoint metadata. Nothing is re-run and no verdict is
  re-derived.
- `jaccard()` — overlap of two canonical-SMILES sets, the cross-run
  reproducibility measure the framework itself does not compute.
- `MolecularRun` / `Molecule` / `RunProvenance` / `Outcome` — read models
  that keep a molecule in a field that says "molecule".
- RDKit used strictly as an **independent reference**: canonical SMILES,
  parsability, Bemis-Murcko scaffolds. A disagreement with REINVENT's own
  `SMILES_state` is counted and reported, never resolved. Optional: with
  no RDKit every reference field is `None`, never `0`.
- `docs/NATIVE_CAPABILITIES.md` — what REINVENT 4.9.34 does, established
  by execution and confirmed in its source.
- `docs/APPLICABILITY.md` — whether NeoMundi's signals apply to molecular
  output. **They do not, for the two tested**, and the data is there.
- `docs/EXPERIMENT_PROTOCOL.md` — the pre-registered protocol for
  campaign `reinvent-variability-v1`.
- `experiments/reinvent-variability-v1/` — 19 real sampling runs, the
  applicability study, the hash-chained raw records, the dedicated
  temperature probe, and an analyser that verifies the chain before
  reporting a number.
- 42 offline tests, replaying three real REINVENT outputs. No REINVENT,
  no torch, no network.

### Established by running the host

- REINVENT 4 is **byte-exactly reproducible** under a seed declared in the
  TOML: 6/6 pairs identical, Jaccard 1.0 on canonical SMILES. Across 114
  pairs with different or absent seeds, overlap was 0.0000 every time.
- 🔴 A seed passed as `reinvent -s 42` is **not** written into
  `json_out_config` (`"seed": null`), so a reproducible run's own record
  denies its reproducibility.
- 🔴 `temperature` is accepted, validated, echoed into the resolved
  configuration and **never applied** for the de novo RNN generator:
  `0.5` and `2.0` under one seed give byte-identical output. Confirmed in
  `reinvent/runmodes/setup_sampler.py`, which applies it only to
  transformer models. `sample_strategy` has the same shape of defect.

### Known limitations at this version

- Evidence level **E1**: nothing submitted to the hosted API. The campaign
  was measured by the **local** autonomous engine, which is a different
  series (`LIMITATIONS.md` §1 and §2).
- One generator (`Reinvent`) and one run mode (`sampling`) verified;
  the other six generators and three run modes are not
  (`LIMITATIONS.md` §3).
- Three campaign runs failed on host memory and are kept as failures
  (`LIMITATIONS.md` §8).

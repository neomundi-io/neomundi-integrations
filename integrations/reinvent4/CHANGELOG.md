# Changelog — `reinvent4-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-26

First version. Not published to PyPI. First connector of the
**Molecular AI** category.

### Evidence raised to E2, same day

Three real REINVENT runs submitted, **3/3 re-read as persisted** under
`measurement_version` 3.8.0, 0.09 CHF. Proof:
`evidence/e2_qualification_20261226T225643Z.json`.

🔴 **Three observations, not 570.** One observation is one RUN. A proof
that submitted one per molecule would have billed 190x more and
misdescribed the execution.

🔴 **And `treat_smiles_as_text` stayed `False` in the proof.** The
applicability study concluded the text signals carry no chemical
information about SMILES; flipping the flag to obtain richer-looking
signals would have contradicted the connector's own finding. These
observations therefore carry provenance, counts, validity, uniqueness and
NLL statistics, and no semantic signal.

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

- Evidence level **E2** on three runs. It establishes that the path
  reaches the API and persists; it establishes nothing about the API's
  semantic signals on molecules, and `docs/APPLICABILITY.md` is why
  (`LIMITATIONS.md` §1).
- The 19-run campaign was measured by the **local** engine and is a
  separate series from the E2 proof (`LIMITATIONS.md` §2).
- One generator (`Reinvent`) and one run mode (`sampling`) verified;
  the other six generators and three run modes are not
  (`LIMITATIONS.md` §3).
- Three campaign runs failed on host memory and are kept as failures
  (`LIMITATIONS.md` §8).

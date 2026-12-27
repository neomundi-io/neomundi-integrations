# Changelog — `bionemo-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-27

First version. Not published to PyPI.

### Evidence at E1, and E2 is not reachable through this design

Eighteen offline tests over the **real resource registries** `bionemo-core`
2.4.5 publishes, read out of the PyPI wheel on 2026-12-27. No key, no socket,
no cost, **no NGC account**, and **BioNeMo not installed**.

🔴 **Nothing is submitted to the NeoMundi API, deliberately.** A resource
registry contains no textual generation, and the applicability of NeoMundi's
signals to molecular output was **measured and refuted** by the REINVENT 4
study of 2026-12-26. `LIMITATIONS.md` §1.

### Added

- `audit_registries()` — reads every `*.yaml` registry in a directory into a
  `RegistryAudit`: totals, counts per registry, and the two separate gap lists.
- `Resource` — with `integrity_is_verifiable` and
  `is_reachable_outside_nvidia` as **two different properties**, plus `gaps`.
- `read_registry()` — one file; a resource with no tag is skipped rather than
  given an invented identity.
- `installed_bionemo_version()` — the only place a version can come from.
- `docs/NATIVE_CAPABILITIES.md` — what BioNeMo publishes, established by
  reading the wheel.

### ⚠ The hypothesis this started with was refuted

BioNeMo's schema declares `sha256: str | None` and warns that without it *"the
SHA will not be checked on download (not recommended)"*. The expected finding
was: some published artefacts carry no checksum.

**Measured across six registries, 31 resources: 0 without a checksum, 0 without
a description.** 🟢 The registry is disciplined, and reporting that is more
useful than hunting a defect that is not there.

### 🔴 And the finding that survived

All 31 resources name an `s3://` URL on **NVIDIA-internal** storage as
canonical. Thirty have an NGC coordinate alongside. **One does not** —
`7b-8k:0.1` in `evo2_mamba.yaml`, a 7-billion-parameter model: documented
publicly, checksum present, and **nowhere for anyone outside NVIDIA to get it**.

**Verifiable integrity is not reproducible provenance.** A checksum answers *is
this the right file*; it cannot answer *can I obtain the file*. The two
properties are kept separate throughout.

### 🔴 `owner` is never read, and the fixtures are redacted

The schema declares `owner: pydantic.NameEmail` — a real NVIDIA employee's name
and email, **seven distinct people** across 31 entries. The connector records
only `owner_present`; the value is never read into any object, and a test
asserts no `Resource` carries an address.

⚠ All 31 `owner` fields in `tests/fixtures/` are **replaced** with
`Redacted Owner <owner@redacted.invalid>`. Everything else is NVIDIA's own
bytes. `tests/fixtures/README.md` says exactly what changed and how to get the
originals.

### Established by reading the wheel, not the documentation

- 🟢 `bionemo-core` need not be installed: it pulls `torch>=2.2.1` and
  `ngcsdk`, while the registries are plain YAML inside a zip file.
- 🔴 **No registry file records a BioNeMo version.** Read in isolation, a
  registry cannot say which release published it.
- `ngc_registry` values across the 31: `model` ×18, `resource` ×13.

### Verified

- `bionemo-core` **2.4.5** (Apache-2.0), wheel downloaded from PyPI.
- 🔴 `bionemo-core` is **not** a required dependency of this package. The only
  runtime dependency is `PyYAML`.

### Scope and known limitations

- 🔴 Documentary governance only. No model is downloaded, no inference is run,
  no molecule is designed or evaluated, and **NeoMundi claims no biological,
  chemical, therapeutic or clinical validation** of anything BioNeMo produces.
- ⚠ Only `bionemo-core` was examined; other `bionemo-*` packages may publish
  further registries (`LIMITATIONS.md` §2).
- ⚠ **Presence is not correctness**: no checksum was verified and no NGC
  coordinate was resolved (§3, §4).

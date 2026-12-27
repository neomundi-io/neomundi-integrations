# NVIDIA BioNeMo × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md)

**BioNeMo's registry says every artefact can be checked. It does not say every
artefact can be reached.**
This connector reads the resource registries `bionemo-core` publishes and
reports, per artefact, whether its integrity is verifiable and whether anyone
outside NVIDIA can fetch it at all.

---

## Status

| | |
| --- | --- |
| Category | Molecular AI — documentary provenance |
| Maturity | experimental |
| Evidence level | **E1** — offline tests over the real published registries |
| Offline test suite | 18 tests, no key, no socket, no cost, **BioNeMo not installed** |
| Host read | `bionemo-core` **2.4.5**, read from the PyPI wheel, 2026-12-27 |
| Real execution | 🟢 real published data — 🔴 but **no NeoMundi observation**, see below |

🔴 **This connector submits nothing to the NeoMundi API, deliberately, and that
caps it at E1.** A resource registry contains no textual generation, so there is
nothing for a behavioural measurement to measure. And the applicability was
**measured and refuted**, not assumed: the REINVENT 4 study of 2026-12-26 found
that NeoMundi's signals do not separate real molecules from character-shuffled
nonsense. Submitting measurement-free records to display "E2" is what this
library refuses.

---

## 🔴 Scope, fixed before any code was written

Documentary governance only. **No model is downloaded, no inference is run, no
molecule is designed, generated, optimised or evaluated**, and NeoMundi claims
no biological, chemical, therapeutic or clinical validation of anything BioNeMo
produces.

🟢 **Which is also why this works with no NGC account.** Downloading a model
needs credentials and tens of gigabytes; the provenance record needs neither.

---

## ⚠ The hypothesis this started with was wrong, and that is the result

BioNeMo's own schema declares `sha256: str | None`, and its docstring warns
that without it *"the SHA will not be checked on download (not recommended)"*.
So the expected finding was: some published artefacts carry no checksum.

**Measured across the six registries, 31 resources:**

| | |
| --- | --- |
| without `sha256` | **0 / 31** |
| without a description | **0 / 31** |

🟢 **Every single one carries a checksum.** The registry is disciplined, and
saying so is more useful than hunting a defect that is not there.

---

## 🔴 And the finding that survived

All 31 resources name an `s3://` URL on **NVIDIA-internal** storage as their
canonical location. For 30, an NGC coordinate exists alongside. **One does
not** — `7b-8k:0.1`, in `evo2_mamba.yaml`:

```yaml
- tag: 7b-8k:0.1
  ngc: null
  pbss: "s3://bionemo-ci/models/nemo2_evo2_mamba_7b_8k_ns_281892352_...tar.gz"
  sha256: eaf673e49495bfa33f5a40f4bb4db8e39c4e4ad70c13ccc2ddabbeea5bdf3724
```

A 7-billion-parameter model, documented publicly, with a verifiable checksum —
and **nowhere for anyone outside NVIDIA to get it**.

**Verifiable integrity is not reproducible provenance.** A checksum answers *is
this the right file*; it cannot answer *can I obtain the file*.

---

## Five minutes, no key, no cost

```bash
cd integrations/bionemo
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

---

## Against a registry you have

```python
from bionemo_neomundi import audit_registries

audit = audit_registries("path/to/bionemo/core/data/resources", bionemo_version="2.4.5")

print(audit.summary())
print("unverifiable :", [r.tag for r in audit.without_sha256])
print("unreachable  :", [r.tag for r in audit.unreachable_outside_nvidia])
```

---

## 🔴 One field is never read: `owner`

The schema declares `owner: pydantic.NameEmail` — a real NVIDIA employee's name
and email, one per resource, **seven distinct people** across the 31 entries.

This connector reads only **whether** the field was present
(`Resource.owner_present`), never its value, and the fixtures in this
repository are **redacted**. A test asserts no `Resource` object carries an
address.

---

## Refusals

- **A resource with no tag** is skipped: it cannot be addressed, and inventing
  one would invent an identity.
- **An unparseable registry** is named in `audit.unreadable`, never dropped —
  a registry nobody could read is not a registry with nothing in it.
- **No version is invented.** No registry file records one; the caller supplies
  it or it stays `None`.
- **`owner` is never read**, only its presence.
- **Nothing is submitted to the NeoMundi API**, because nothing here is
  measurable.

---

## Installing

```bash
pip install bionemo-neomundi
```

For a source installation, use this command instead.

```bash
python -m pip install -e integrations/bionemo
```

🔴 **`bionemo-core` is deliberately not a required dependency.** It pulls
`torch>=2.2.1` and `ngcsdk`; these registries are plain YAML that needs
neither. A test reads the syntax tree to establish that nothing from `bionemo`,
`torch` or `ngcsdk` is imported.

---

## Reproducing the evidence

```bash
python -m pytest integrations/bionemo/tests -q
```

| claim | where |
| --- | --- |
| the refuted hypothesis — 31/31 have a checksum | `tests/test_registry.py::TestTheHypothesisThatWasRefuted` |
| the one unreachable resource | `tests/test_registry.py::TestTheFindingThatSurvived` |
| no registry records a version | `tests/test_registry.py::TestWhatTheRegistryDoesNotSay` |
| `owner` is never read | `tests/test_registry.py::TestOwnerIsNeverRead` |
| the fixtures, and the redaction | [`tests/fixtures/README.md`](tests/fixtures/README.md) |

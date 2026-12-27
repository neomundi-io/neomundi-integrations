# What NeoMundi adds to BioNeMo's resource registry

The permanent question of this library: *what does NeoMundi add on top of this
infrastructure?* Answered here from the real published registries, not with
adjectives.

---

## The short version

**BioNeMo publishes a genuinely good provenance record. The question it does
not answer is whether you can obtain the thing it describes.**

| across 6 registries, 31 resources | |
| --- | --- |
| without a checksum | **0** 🟢 |
| without a description | **0** 🟢 |
| whose canonical location is NVIDIA-internal `s3://` | **31** |
| with **no way to fetch them from outside NVIDIA** | **1** 🔴 |

---

## 1. ⚠ The first contribution is a refutation, and it is the honest one

BioNeMo's schema declares `sha256: str | None` and warns in its own docstring
that without it *"the SHA will not be checked on download (not recommended)"*.
That is an invitation to go looking for artefacts with no checksum.

**There are none. 31 out of 31 carry one**, and all 31 carry a description too.

🟢 So the first thing this connector contributes is a measured, publishable
*negative* result about a third party: NVIDIA's BioNeMo registry is disciplined
on integrity. A library whose argument is "evidence is computed, not claimed"
has to be able to report that as readily as a defect.

## 2. 🔴 The second is the distinction the registry does not draw

Every resource names an `s3://` URL on NVIDIA-internal storage as canonical. For
30 of them an NGC coordinate sits alongside. For `7b-8k:0.1` it does not:

```yaml
tag: 7b-8k:0.1        # a 7-billion-parameter Evo2-Mamba model
ngc: null             # "If None, the resource is not available on NGC"
pbss: s3://bionemo-ci/models/...   # NVIDIA-internal
sha256: eaf673e4...   # integrity: verifiable
```

Documented publicly. Checksum present. **Unobtainable.**

`Resource.integrity_is_verifiable` and `Resource.is_reachable_outside_nvidia`
are therefore two separate properties, and `gaps` names which one is missing.
Reading the registry naively — "they all have checksums, good" — misses it
entirely.

🔴 **Verifiable integrity is not reproducible provenance.** A checksum answers
*is this the right file*; it cannot answer *can I obtain the file*. For a
scientific lead asking "where did this result come from", the second question
is the one that matters.

## 3. 🟢 It costs nothing and needs no NGC account

Downloading a BioNeMo model needs credentials and tens of gigabytes.
`bionemo-core` itself pulls `torch>=2.2.1` and `ngcsdk`.

The registries are plain YAML inside the wheel, and a wheel is a zip file. This
connector reads them with PyYAML and nothing else — **no account, no download,
no GPU, no cost** — which is what makes it usable by someone auditing a
provenance claim rather than running the models.

## 4. 🔴 And one thing it refuses to carry

`owner` is a real NVIDIA employee's name and email, seven distinct people
across the 31 entries. The connector records only **whether** the field was
present, and the fixtures in this repository are redacted.

That is a *reduction* in what is handled, and it belongs in a value document:
knowing what a connector refuses to touch is part of knowing what it is worth.

---

## What BioNeMo keeps, entirely

Everything. The models, the framework, the registry itself. This connector
reads a published YAML file and imports nothing from `bionemo`, `torch` or
`ngcsdk` — a test reads the syntax tree to establish that.

---

## What this does **not** add

- **No NeoMundi measurement.** A registry contains no textual generation, and
  the applicability to molecular output was **measured and refuted** by the
  REINVENT 4 study of 2026-12-26 (`LIMITATIONS.md` §1). This connector stays at
  **E1**, and submitting measurement-free records to display "E2" is what this
  library exists not to do.
- **No verification.** No file was downloaded and no checksum was checked
  (`LIMITATIONS.md` §3). Presence is not correctness.
- **No reachability test.** An NGC coordinate being declared is not the same as
  it resolving (§4).
- **No scientific judgement.** A well-provenanced resource may be useless,
  superseded, or inappropriate for a given purpose.
- **No completeness claim.** Only `bionemo-core` was read; other `bionemo-*`
  packages may publish more (§2).

---

## The honest state of the evidence

| claim | status |
| --- | --- |
| 31/31 published resources carry a checksum | 🟢 **measured** on the real registries |
| exactly 1 has no NGC coordinate and is unreachable outside NVIDIA | 🟢 **measured** |
| no registry file records a BioNeMo version | 🟢 **measured** |
| `owner` is never read into any object | 🟢 **proven** — dedicated test |
| the checksums are *correct* | 🔴 **unverified** — nothing was downloaded |
| the NGC coordinates *resolve* | 🔴 **unverified** — nothing was fetched |
| this says anything about molecular science | 🔴 **no**, and it never will |
| E2 | 🔴 **not reachable through this design** (`LIMITATIONS.md` §1) |

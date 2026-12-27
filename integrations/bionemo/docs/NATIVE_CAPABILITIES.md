# What NVIDIA BioNeMo publishes — established by reading what it ships

**Step 1 of the DevRel method.** Every claim below was established on
**2026-12-27** by downloading the `bionemo-core` **2.4.5** wheel from PyPI and
reading its contents. Nothing here comes from prose.

🟢 **And nothing here required installing it.** `bionemo-core` pulls
`torch>=2.2.1` and `ngcsdk`. The registries it ships are plain YAML, and a
wheel is a zip file:

```bash
pip download --no-deps bionemo-core==2.4.5
unzip -l bionemo_core-2.4.5-py3-none-any.whl
```

🔴 **Scope, fixed before any code.** Documentary governance only: where a
published artefact comes from, whether its integrity can be verified, and
whether anyone outside NVIDIA can fetch it. **No model is downloaded, no
inference is run**, and NeoMundi claims no biological, chemical, therapeutic or
clinical validation of anything BioNeMo produces.

---

## 1. What it is, and what this connector reads

BioNeMo is NVIDIA's framework for biomolecular AI — ESM-2, Geneformer, Evo2 and
single-cell models. Apache-2.0 for the packages; model weights are under NGC
terms.

This connector reads **one thing**: the resource registry `bionemo-core` ships
at `bionemo/core/data/resources/*.yaml`. Six files, publicly readable, no NGC
account required.

🟢 That choice is the whole design. Downloading a model needs NGC credentials
and tens of gigabytes; the **provenance record** needs neither, and provenance
is what the scope asks about.

## 2. The schema, read from `bionemo/core/data/resource.py`

```python
class Resource(pydantic.BaseModel):
    tag: str  # "filename/tag", the unique id
    ngc: str | None  # NGC URL; None = not on NGC
    ngc_registry: Literal["model", "resource"] | None
    pbss: AnyUrl  # s3:// — NVIDIA-internal
    sha256: str | None  # 🔴 optional
    owner: pydantic.NameEmail  # 🔴 a real person
    description: str | None
```

🟢 **This is a provenance record, and a good one.** A unique tag, a canonical
location, a checksum, a named owner, a description. Most published model
collections offer less.

Two fields deserve attention.

### 2.1 `sha256` is optional, and its own docstring says what that costs

> *"The SHA256 checksum of the resource. If None, the SHA will not be checked
> on download (not recommended)."*

So the schema permits artefacts whose integrity nobody verifies.

### 2.2 `owner` is a `NameEmail` — personal data

A real NVIDIA employee's name and email, one per resource; **seven distinct
people** across the 31 entries. This connector never reads the value, only its
presence, and the fixtures in this repository are **redacted**
([`tests/fixtures/README.md`](../tests/fixtures/README.md)).

## 3. ⚠ The hypothesis this audit started with, and its refutation

Given §2.1, the expected finding was: *some published artefacts carry no
checksum*.

**Measured across the six registries, 31 resources:**

| | |
| --- | --- |
| without `sha256` | **0 / 31** |
| without a description | **0 / 31** |
| `pbss` URLs using `s3://` | 31 / 31 |
| `ngc_registry` values | `model` ×18, `resource` ×13 |

🟢 **Every single one carries a checksum.** The hypothesis is refuted, and
saying so is more useful than hunting a defect that is not there. BioNeMo's
registry is disciplined on integrity.

## 4. 🔴 The finding that survived: reachability, not integrity

All 31 resources name an `s3://` URL on **NVIDIA-internal** storage (`pbss`) as
their canonical location. For 30 of them an NGC coordinate exists alongside, so
an outside reader can fetch them.

**One cannot.** `7b-8k:0.1`, in `evo2_mamba.yaml`:

```yaml
- tag: 7b-8k:0.1
  ngc: null
  ngc_registry: model
  pbss: "s3://bionemo-ci/models/nemo2_evo2_mamba_7b_8k_ns_281892352_...tar.gz"
  sha256: eaf673e49495bfa33f5a40f4bb4db8e39c4e4ad70c13ccc2ddabbeea5bdf3724
```

A 7-billion-parameter model, documented publicly, with a verifiable checksum —
and **nowhere for anyone outside NVIDIA to get it**. The schema's own comment
on `ngc` is explicit: *"If None, the resource is not available on NGC."*

🔴 **Verifiable integrity is not reproducible provenance.** A checksum answers
"is this the right file"; it cannot answer "can I obtain the file".

## 5. 🔴 And what no registry records at all

**No version.** Searched across all six files: nothing names the BioNeMo
release that published them. A registry read in isolation cannot say which
version it belongs to, so this connector takes it from the caller or reports
`None`.

## 6. What this does NOT establish

- ⚠ **Only `bionemo-core` was examined.** Other `bionemo-*` packages may ship
  further registries; they were not read.
- Nothing about the models themselves — their quality, their training data,
  their licence terms beyond the package's Apache-2.0.
- Nothing about whether the checksums are *correct*. They are present; no file
  was downloaded to verify one.

## 7. Reproducing

```bash
pip download --no-deps bionemo-core==2.4.5
python - <<'PY'
import glob, zipfile, yaml, collections
z = zipfile.ZipFile(glob.glob("bionemo_core-*.whl")[0])
rows = [r for n in z.namelist() if "data/resources/" in n and n.endswith(".yaml")
        for r in yaml.safe_load(z.read(n))]
print(len(rows), "resources")
print("sans sha256 :", sum(1 for r in rows if not r.get("sha256")))
print("sans ngc    :", [r["tag"] for r in rows if not r.get("ngc")])
PY
```

| claim | how |
| --- | --- |
| §3 the refuted hypothesis | `tests/test_registry.py::TestTheHypothesisThatWasRefuted` |
| §4 the unreachable resource | `tests/test_registry.py::TestTheFindingThatSurvived` |
| §5 no version anywhere | `tests/test_registry.py::TestWhatTheRegistryDoesNotSay` |
| §2.2 owner never read | `tests/test_registry.py::TestOwnerIsNeverRead` |

# What NeoMundi adds to a Chemprop run

The permanent question of this library: *what does NeoMundi add on top of this
infrastructure?* Answered here from a real run's artefacts, not with adjectives.

---

## The short version

**Chemprop tells you exactly how the run was configured. It does not tell you
what it ran on, or which code ran — and without those two, the first does not
make the run reproducible.**

| | |
| --- | --- |
| parameters recorded in `config.toml` | **40+**, both seeds included |
| split recorded as exact row indices | 🟢 **yes** |
| Chemprop version recorded | 🔴 **nowhere**, `best.pt` included |
| fingerprint of the training data | 🔴 **none** — `data-path = ["tiny.csv"]` |

---

## 1. 🔴 The gap is named, not implied

`run.gaps` returns the list of things the run does not record about itself, and
`run.is_reproducible` is `True` only when that list is empty. For the real run
in this repository it returns `('version_absent_from_artefacts',)`.

That is the whole contribution in one line: a scientific lead can ask *is this
result reproducible?* and get an answer with a reason, instead of a directory
of files that look complete.

⚠ And the answer is about **what was written down**, never about whether the
science is any good (`LIMITATIONS.md` §4).

## 2. 🟢 The two missing fields, computed rather than copied

| Chemprop writes | this connector adds |
| --- | --- |
| a relative data path | the **SHA-256** of that file, computed while it is still reachable |
| nothing about its version | the **installed** version, read from the package |

Neither is read from an artefact, because neither exists in one. ⚠ Both carry
their own caveat — the fingerprint is best-effort, the version is the one
installed *here* — and both caveats are in `LIMITATIONS.md` §2 and §3 rather
than hidden behind a confident field name.

## 3. 🟢 A check nobody runs on their own splits

`splits.json` is trusted because Chemprop wrote it. This connector actually
verifies it: `is_disjoint` reports whether any index appears in two partitions,
and `overlaps` names which ones. On the real run: disjoint, and the three
partitions cover every row of the declared data.

That is cheap, and it is the kind of thing nobody checks until a result is
disputed.

## 4. 🟢 A per-artefact fingerprint

`artefact_sha256` carries the SHA-256 of every file actually read. Six months
later, a reader can verify that the `config.toml` presented is the one the
record describes — which, with loose files in a directory, they otherwise
cannot.

## 5. ⚠ Two format traps handled, which is worth something on its own

- `config.toml` **is not valid TOML** (`task-type = regression`, unquoted).
  `tomllib.loads` raises on it. Anyone writing their own reader loses the file.
- `metrics.csv` has **two rows per epoch** — Lightning writes validation and
  training on separate lines. Taking the last row silently drops half the
  metrics.

Both are in `docs/NATIVE_CAPABILITIES.md` §5 with the real bytes, and both have
a test. That is reusable knowledge whether or not anyone uses this package.

---

## What Chemprop keeps, entirely

Everything. The model, the training, the predictions, the artefacts themselves.
This connector runs **after** the process has exited, reads files, and does not
require Chemprop to be installed — a test reads the syntax tree to establish
that the only import of it is the optional version lookup.

---

## 🔴 What this does **not** add, and will not

- **No NeoMundi measurement.** There is nothing textual in these artefacts to
  measure, and the applicability to molecular output was **measured and
  refuted** by the REINVENT 4 study of 2026-12-26 (`LIMITATIONS.md` §1). This
  connector therefore stays at **E1**, and submitting measurement-free records
  to display "E2" is what this library exists not to do.
- **No scientific validation.** NeoMundi claims no biological, chemical,
  therapeutic or clinical validation of anything Chemprop produces.
- **No reading of predicted values.** Row count and column names only.
- **No judgement of the model.** A run this connector calls reproducible may be
  scientifically worthless.

---

## The honest state of the evidence

| claim | status |
| --- | --- |
| Chemprop records neither its version nor a data fingerprint | 🟢 **proven by execution** — searched across every artefact and `best.pt` |
| the split indices are exact and disjoint | 🟢 **proven** on a real run |
| the two format traps are real | 🟢 **proven** — the real bytes are in the fixtures |
| the fingerprint and version are added correctly | 🟢 **proven offline** |
| any of this says something about molecular science | 🔴 **no**, and it never will |
| E2 | 🔴 **not reachable through this design** (`LIMITATIONS.md` §1) |

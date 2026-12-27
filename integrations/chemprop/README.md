# Chemprop × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md)

**Chemprop records how a run was configured. It does not record what it ran on,
or which code ran.**
This connector reads the artefacts a finished training already wrote and reports,
in one object, under what conditions a result was produced — and what the run
does not record about itself.

---

## Status

| | |
| --- | --- |
| Category | Molecular AI — property prediction, documentary governance |
| Maturity | experimental |
| Evidence level | **E1** — offline tests on a real run's artefacts |
| Offline test suite | no key, no socket, no cost, **Chemprop not installed** |
| Host verified | `chemprop` **2.3.1**, installed and run on NeoMundi's OVH shared runner, 2026-12-27 |
| Real execution | 🟢 a real training run — 🔴 but **no NeoMundi observation**, see below |

🔴 **This connector submits nothing to the NeoMundi API, deliberately, and that
caps it at E1.** A Chemprop artefact contains no textual generation, so there is
nothing for a behavioural measurement to measure. And the applicability was not
assumed — it was **measured and refuted**: the REINVENT 4 study of 2026-12-26
found that coherence does not separate real molecules (median 0.4343) from
character-shuffled nonsense (0.4270), and that moderation flagged **16 of 47
nonsense strings against 0 of 47 real molecules**. Submitting measurement-free
records to display "E2" is exactly what this library refuses.

---

## 🔴 Scope, fixed before any code was written

This package reads reports, versions and metadata. It does **not** design,
generate, optimise or evaluate molecules or biological systems, and **NeoMundi
claims no biological, chemical, therapeutic or clinical validation** of anything
Chemprop produces.

The predictions file is read for its **row count and column names only** — never
for its values. Reading predicted property values would be reading a scientific
result, and this connector makes no scientific claim about any of them.

---

## The one thing to understand first

🟢 **Chemprop documents itself unusually well.** `config.toml` records 40+
resolved parameters including **both** seeds, and `splits.json` records the
**exact row indices** of each partition rather than their proportions. Most
tools in this field do neither.

🔴 **And then two things are missing, both of which annul it.** Searched across
every text artefact and the root keys of `best.pt`:

| missing | consequence |
| --- | --- |
| the Chemprop **version** | a config replayed under another version can produce another model, and nothing says so |
| a **fingerprint of the data** | `data-path = ["tiny.csv"]` is the whole reference; two identical configs may have trained on different files |

⚠ **And the second one undoes the split indices.** They only mean something
against the same row order of the same file — which is exactly what is not
pinned. The partition is recorded with precision against a reference that is not.

So `run.is_reproducible` is `False` for the real run in this repository, and
`run.gaps` names why.

---

## Five minutes, no key, no cost

The example reads a real run's artefacts, so it needs neither Chemprop (81
packages, 6.1 GB) nor a NeoMundi key:

```bash
cd integrations/chemprop
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

---

## Against your own run

```python
from chemprop_neomundi import read_run

run = read_run("path/to/your/save-dir")

print(run.seeds)  # {'pytorch-seed': 42, 'data-seed': 0}
print(run.splits[0].sizes)  # {'train': 7, 'val': 2, 'test': 3}
print(run.data.sha256)  # computed here; Chemprop writes none
print(run.chemprop_version_installed)  # read from the package; no artefact has it
print(run.is_reproducible, run.gaps)  # False, ('version_absent_from_artefacts',)
```

---

## What it adds, concretely

| Chemprop writes | this connector adds |
| --- | --- |
| `data-path = ["tiny.csv"]` | the **SHA-256** of that file, computed when it is still reachable |
| nothing about its own version | the **installed** version, read from the package |
| artefacts in a directory | a **SHA-256 per artefact read** |
| split indices | a check that the partitions are **disjoint** and cover the data |
| — | `gaps`: the named list of what the run does not record about itself |

⚠ The fingerprint is **best-effort by construction**: the config names a relative
path, so it works when the data still sits beside the run and says
`unreachable_because` plainly when it does not. That is a property of the
artefact format, not a shortcut.

---

## Refusals

- **The data file cannot be found**, so no fingerprint is invented and the
  reason is recorded in `DataReference.unreachable_because`.
- **Chemprop is not installed**, so the version is `None` and
  `version_absent_from_artefacts` stays in `gaps`.
- **An artefact is missing**, so it is simply absent: a run interrupted after
  its config was written is still worth what it holds.
- **Predicted values are never read**, by design.
- **Nothing is submitted to the NeoMundi API**, because there is nothing
  measurable in these artefacts.

---

## Installing

```bash
pip install chemprop-neomundi
```

For a source installation, use this command instead.

```bash
python -m pip install -e integrations/chemprop
```

🔴 **`chemprop` is deliberately not a required dependency** — 81 packages,
6.1 GB. It is imported lazily and optionally for exactly one purpose: reading
the installed version, which no artefact records. A test reads the syntax tree
to establish there is no other import of it.

---

## Reproducing the evidence

```bash
python -m pytest integrations/chemprop/tests -q
```

| claim | where |
| --- | --- |
| both seeds, exact split indices | `tests/test_read.py::TestWhatChempropRecordsWell` |
| the two missing fields | `tests/test_read.py::TestTheTwoGapsThatAnnulIt` |
| `config.toml` is not valid TOML | `tests/test_read.py::TestRobustness` |
| `metrics.csv` has two rows per epoch | `tests/test_read.py::TestMetrics` |
| the run really happened | [`tests/fixtures/README.md`](tests/fixtures/README.md) |

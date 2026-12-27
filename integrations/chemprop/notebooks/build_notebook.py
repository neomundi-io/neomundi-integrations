"""Build `quickstart.ipynb` from one readable source, so the notebook is
reviewable as code and regenerable rather than hand-edited JSON.

    python notebooks/build_notebook.py
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

CELLS: list[tuple[str, str]] = [
    (
        "markdown",
        """# Chemprop × NeoMundi — the whole path, no key

This notebook runs end to end on a fresh machine. It needs **no NeoMundi key, no
network**, and **Chemprop is not installed** — it resolves to 81 packages and
6.1 GB, and none of it is needed to read what a run already wrote.

It reads the artefacts of a **real Chemprop 2.3.1 training run**, executed on
NeoMundi's OVH shared runner on 2026-12-27.

🔴 **Scope: documentary governance.** No molecule is designed, generated,
optimised or evaluated here, predicted values are never read, and NeoMundi
claims no biological, chemical, therapeutic or clinical validation of anything
Chemprop produces.""",
    ),
    (
        "code",
        """from pathlib import Path

from chemprop_neomundi import read_predictions, read_run

RUN = Path.cwd().parent / "tests" / "fixtures" / "run01"
if not RUN.is_dir():  # run from the repo root instead
    RUN = Path("integrations/chemprop/tests/fixtures/run01")

run = read_run(RUN)
len(run.config), run.epochs_recorded""",
    ),
    (
        "markdown",
        """## 1. 🟢 What Chemprop does better than most of this field

Two things, and credit is due before the gaps.

**The configuration is resolved and complete** — every parameter as actually
used, defaults included, and **both** seeds. Recording one and not the other is
the common failure.""",
    ),
    (
        "code",
        """print("resolved parameters :", len(run.config))
print("seeds               :", run.seeds)
print()
for key in ("task-type", "split", "split-sizes", "epochs", "batch-size", "init-lr"):
    print(f"  {key:14} = {run.config.get(key)}")""",
    ),
    (
        "markdown",
        """**And the split is recorded as exact row indices**, not proportions. Someone
re-running the experiment can reconstruct the exact partition instead of hoping
the same seed reproduces it.

The connector does not take that on trust — it verifies the partitions are
disjoint and cover the data.""",
    ),
    (
        "code",
        """split = run.splits[0]
print("sizes      :", split.sizes)
print("train      :", list(split.train))
print("val / test :", list(split.val), "/", list(split.test))
print()
print("disjoint   :", split.is_disjoint)
print("overlaps   :", split.overlaps)
print("covers     :", split.total, "rows of", run.data.row_count, "declared")""",
    ),
    (
        "markdown",
        """## 2. 🔴 And the two absences that annul all of it

Searched for `version`, `chemprop`, `sha`, `hash`, `md5` and `commit` across
**every** text artefact — `config.toml`, `splits.json`, `hparams.yaml`,
`metrics.csv` — then across the root keys of `best.pt`. Zero matches.""",
    ),
    (
        "code",
        """haystack = " ".join(f"{k}{v}" for k, v in run.config.items()).lower()
print("the word 'chemprop' anywhere in the config :", "chemprop" in haystack)
print("how the data is named                      :", run.config["data-path"])
print()
print("gaps           :", run.gaps)
print("is_reproducible:", run.is_reproducible)""",
    ),
    (
        "markdown",
        """⚠ **And the second absence undoes the split indices of §1.**

Those indices only mean something against the **same row order of the same
file** — which is exactly what `data-path = ["tiny.csv"]` leaves unpinned. The
partition is recorded with precision against a reference that is not.

A Chemprop run is therefore scrupulously documented **and not reproducible**,
and the gap between those two statements is what this connector measures.""",
    ),
    (
        "markdown",
        """## 3. What the connector adds — computed, never copied

Neither field is read from an artefact, because neither exists in one.""",
    ),
    (
        "code",
        """data = run.data
print("declared path       :", repr(data.declared_path), " <- relative, no fingerprint")
print("SHA-256 computed    :", data.sha256)
print("is_pinned           :", data.is_pinned)
print()
print("installed version   :", run.chemprop_version_installed, " <- from the package")
print()
print("artefacts fingerprinted:")
for name, digest in sorted(run.artefact_sha256.items()):
    print(f"  {name:48} {digest[:16]}...")""",
    ),
    (
        "markdown",
        """⚠ Both carry a caveat, and both are in `LIMITATIONS.md` rather than hidden
behind a confident field name:

- the fingerprint is **best-effort** — the path is relative, so it works while
  the file sits beside the run, and says `unreachable_because` when it does not;
- the version is the one **installed here**, not necessarily the one that ran.
  That is why `version_absent_from_artefacts` stays in `gaps` regardless.""",
    ),
    (
        "code",
        """import tempfile

with tempfile.TemporaryDirectory() as tmp:
    orphan = Path(tmp) / "run"
    orphan.mkdir()
    (orphan / "config.toml").write_text('data-path = ["gone.csv"]\\n', encoding="utf-8")
    lost = read_run(orphan)
    print("sha256             :", lost.data.sha256)
    print("unreachable_because:", lost.data.unreachable_because)
    print("gaps               :", lost.gaps)""",
    ),
    (
        "markdown",
        """## 4. ⚠ Two format traps, each worth knowing on its own

**`config.toml` is not valid TOML.** Chemprop writes bare words unquoted, and
`tomllib.loads` raises on it. Anyone writing their own reader loses the file.""",
    ),
    (
        "code",
        """import tomllib

raw = (RUN / "config.toml").read_text(encoding="utf-8")
print("the offending line:", [ln for ln in raw.splitlines() if ln.startswith("task-type")][0])
try:
    tomllib.loads(raw)
except tomllib.TOMLDecodeError as exc:
    print("tomllib says      :", exc)
print()
print("read anyway       :", run.config["task-type"])""",
    ),
    (
        "markdown",
        """**`metrics.csv` has two rows per epoch.** Lightning writes validation metrics
and training loss on separate lines, each blank in the other's columns. Taking
the last row silently drops half the metrics.""",
    ),
    (
        "code",
        """import csv

rows = list(csv.DictReader((RUN / "model_0/trainer_logs/version_0/metrics.csv").open()))
print("last row of the file:", rows[-1])
print()
print("read correctly      :", run.final_metrics)""",
    ),
    (
        "markdown",
        """## 5. 🔴 What is not here, and will not be

**Nothing is submitted to the NeoMundi API**, and that caps this connector at
**E1** on purpose.

A Chemprop artefact contains no textual generation, so there is nothing for a
behavioural measurement to measure. And the applicability was not assumed — it
was **measured and refuted**: the REINVENT 4 study of 2026-12-26 found that
coherence does not separate real molecules (median 0.4343) from
character-shuffled nonsense (0.4270), and that moderation flagged **16 of 47
nonsense strings against 0 of 47 real molecules**.

Submitting measurement-free records to make the catalogue print "E2" is exactly
what this library exists not to do.

The predictions file is read for shape only:""",
    ),
    (
        "code",
        """summary = read_predictions(RUN)
print("rows    :", summary.row_count)
print("columns :", summary.columns)
print("sha256  :", summary.sha256[:16], "...")
print()
print("values  : deliberately not read -- that would be reading a scientific result")""",
    ),
    (
        "markdown",
        """---

**Next:** [`README.md`](../README.md) · [`LIMITATIONS.md`](../LIMITATIONS.md) ·
[`docs/NATIVE_CAPABILITIES.md`](../docs/NATIVE_CAPABILITIES.md)""",
    ),
]


def build() -> dict:
    cells = []
    for index, (kind, source) in enumerate(CELLS, start=1):
        lines = source.split("\n")
        body = [line + "\n" for line in lines[:-1]] + [lines[-1]]
        cell = {"cell_type": kind, "id": f"cell-{index:02d}", "metadata": {}, "source": body}
        if kind == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
        cells.append(cell)
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {
                "codemirror_mode": {"name": "ipython", "version": 3},
                "file_extension": ".py",
                "mimetype": "text/x-python",
                "name": "python",
                "nbconvert_exporter": "python",
                "pygments_lexer": "ipython3",
                "version": "3.12.10",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


if __name__ == "__main__":
    target = HERE / "quickstart.ipynb"
    target.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {target} ({len(CELLS)} cells)")

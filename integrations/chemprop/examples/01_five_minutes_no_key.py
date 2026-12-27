"""Five minutes with Chemprop × NeoMundi — no key, no socket, no cost.

    python examples/01_five_minutes_no_key.py

It reads the artefacts of a REAL Chemprop 2.3.1 training run, captured on
2026-12-27. Chemprop itself is not needed and is not installed: it resolves
to 81 packages and 6.1 GB, and none of it is required to read what a run
already wrote.

🔴 Scope: documentary governance. No molecule is designed, generated,
optimised or evaluated here, and predicted values are never read.
"""

from __future__ import annotations

from pathlib import Path

from chemprop_neomundi import read_predictions, read_run

HERE = Path(__file__).resolve().parent
RUN = HERE.parent / "tests" / "fixtures" / "run01"


def main() -> None:
    run = read_run(RUN)

    print("=" * 74)
    print("  What Chemprop recorded about this run")
    print("=" * 74)
    print(f"  resolved parameters : {len(run.config)}")
    print(f"  seeds               : {run.seeds}")
    print(f"  task / split        : {run.config.get('task-type')} / {run.config.get('split')}")
    print(f"  epochs recorded     : {run.epochs_recorded}")
    print(f"  final metrics       : {', '.join(sorted(run.final_metrics))}")
    print()

    split = run.splits[0]
    print("  split, as exact row indices -- not proportions:")
    print(f"    sizes      : {split.sizes}")
    print(f"    disjoint   : {split.is_disjoint}")
    print(f"    train      : {list(split.train)}")
    print()

    print("=" * 74)
    print("  What it did NOT record, and what this connector adds")
    print("=" * 74)
    data = run.data
    assert data is not None
    print(f"  data, as Chemprop names it : {data.declared_path!r}   <- a relative path")
    print(f"  SHA-256, computed here     : {data.sha256}")
    print(f"  rows in that file          : {data.row_count}")
    print(f"  chemprop version installed : {run.chemprop_version_installed}  <- no artefact has it")
    print()
    print(f"  artefacts fingerprinted    : {len(run.artefact_sha256)}")
    for name, digest in sorted(run.artefact_sha256.items()):
        print(f"    {name:48} {digest[:16]}...")
    print()

    print("=" * 74)
    print("  The verdict")
    print("=" * 74)
    print(f"  reproducible : {run.is_reproducible}")
    print(f"  gaps         : {run.gaps or '-'}")
    print()

    summary = read_predictions(RUN)
    if summary is not None:
        # 🔴 Shape only. Reading predicted property values would be reading
        # a scientific result, and this connector makes no claim about any.
        print(f"  predictions  : {summary.row_count} rows, columns {list(summary.columns)}")
        print("                 (values deliberately not read)")
    print()
    print("Chemprop documents its configuration unusually well -- both seeds, and the")
    print("exact split indices. But those indices only mean something against the same")
    print("row order of the same file, and no artefact pins which file that was.")


if __name__ == "__main__":
    main()

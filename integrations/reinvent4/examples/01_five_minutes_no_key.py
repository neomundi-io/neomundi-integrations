"""Five minutes, no key, no cost, no REINVENT, no torch.

Reads three REAL REINVENT 4 sampling outputs committed in this repository
-- two produced under the same seed, one under another -- and prints what
the connector would hand over for each, plus the reproducibility
comparison between them.

    python examples/01_five_minutes_no_key.py

Read the last block twice: a run that IS reproducible has a provenance
record saying it is not, and the connector reports the record rather than
the inference.
"""

from __future__ import annotations

from pathlib import Path

from reinvent4_neomundi import ReinventRunRecorder, jaccard, read_run

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
CONFIG = FIXTURES / "resolved_config.json"

RUNS = {
    "seed42_run1": FIXTURES / "sampling_seed42_run1.csv",
    "seed42_run2": FIXTURES / "sampling_seed42_run2.csv",
    "seed7": FIXTURES / "sampling_seed7.csv",
}


def main() -> int:
    recorder = ReinventRunRecorder(submit=False)  # no key, no socket, no cost
    runs = {}

    print("=== one observation per RUN, never per molecule ===")
    for name, path in RUNS.items():
        run = read_run(path, config_path=CONFIG, reinvent_version="4.9.34")
        runs[name] = run
        outcome = recorder.record(run)
        p = outcome.prepared
        print(
            f"{name:12s} {outcome.status:25s} "
            f"molecules={p['molecules_returned']:3d} "
            f"validity={p['validity_rate_reinvent']} "
            f"uniqueness={p['uniqueness_rate']} "
            f"scaffolds={p['distinct_scaffolds']} "
            f"nll_mean={p['nll_mean']}"
        )

    print()
    print(recorder.summary())

    print()
    print("=== reproducibility, over canonical SMILES (RDKit as the reference) ===")
    a, b, c = runs["seed42_run1"], runs["seed42_run2"], runs["seed7"]
    print(f"  seed42_run1 vs seed42_run2 : jaccard = {jaccard(a.canonical_set, b.canonical_set)}")
    print(f"  seed42_run1 vs seed7       : jaccard = {jaccard(a.canonical_set, c.canonical_set)}")
    print(
        f"  identical output bytes     : {a.provenance.output_sha256 == b.provenance.output_sha256}"
    )

    print()
    print("=== the provenance gap this connector exists to surface ===")
    print(f"  seed recorded by REINVENT  : {a.provenance.seed!r}")
    print("  ...yet the two runs above are byte-identical.")
    print()
    print("  Those two runs were produced with `reinvent -s 42`. A seed passed on the")
    print("  command line is NOT written into `json_out_config`, so the run's own record")
    print("  denies a reproducibility the output demonstrates. The connector reports the")
    print("  record -- None -- because inferring the seed from matching output would be")
    print("  exactly the fabrication this library forbids. The gap is the finding.")

    print()
    print("Nothing was submitted and nothing was billed: submit=False.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

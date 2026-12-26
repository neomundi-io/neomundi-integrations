"""Analysis of `reinvent-variability-v1`, against the plan registered first.

Reads the hash-chained raw records and prints the numbers that
`RESULTATS_AGREGES.md` reports. Verifies the chain before reading a single
figure: an analysis of a record whose integrity was not checked is an
analysis of nothing.

    python analyse.py                    # part 1
    python analyse.py --part2 results_part2.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import json
import statistics
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
GENESIS = "0" * 64


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_verified(path: Path) -> list[dict[str, Any]]:
    """Read the chain and refuse to return anything if a link is broken."""
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    previous = GENESIS
    for index, record in enumerate(records):
        if record.get("prev_record_sha256") != previous:
            raise SystemExit(f"CHAIN BROKEN at record {index}: prev hash does not match")
        claimed = record.pop("record_sha256")
        recomputed = sha256_text(json.dumps(record, sort_keys=True, ensure_ascii=False))
        if claimed != recomputed:
            raise SystemExit(f"CHAIN BROKEN at record {index}: content hash does not match")
        record["record_sha256"] = claimed
        previous = claimed
    print(f"chain verified: {len(records)} records, head {previous[:16]}...")
    return records


def part_one(path: Path) -> None:
    records = load_verified(path)
    runs = [r for r in records if r.get("record_type") == "run"]
    pairs = [r for r in records if r.get("record_type") == "pair"]
    ok = [r for r in runs if r.get("measured")]
    failed = [r for r in runs if not r.get("measured")]

    print()
    print(f"runs: {len(ok)} measured, {len(failed)} failed")
    for r in failed:
        print(f"  FAILED {r['run_id']}: {r['unmeasured_reason']}")

    print()
    print("=== per arm ===")
    for arm in ("A", "B", "C", "D"):
        members = [r for r in ok if r["arm"] == arm]
        if not members:
            print(f"{arm}: no measured run")
            continue
        counts = [r["described"]["molecules_returned"] for r in members]
        validity = [r["described"]["validity_rate_reinvent"] for r in members]
        unique = [r["described"]["uniqueness_rate"] for r in members]
        nll = [r["described"]["nll_mean"] for r in members]
        scaffolds = [r["described"]["distinct_scaffolds"] for r in members]
        print(
            f"{arm}: n={len(members)} molecules={min(counts)}-{max(counts)} "
            f"validity={set(validity)} uniqueness={set(unique)} "
            f"nll_mean={min(nll):.4f}-{max(nll):.4f} scaffolds={min(scaffolds)}-{max(scaffolds)}"
        )

    print()
    print("=== reproducibility (Jaccard over canonical SMILES) ===")
    same_seed = [p for p in pairs if p["same_seed"]]
    diff_seed = [
        p
        for p in pairs
        if not p["same_seed"]
        and p["jaccard"] is not None
    ]
    if same_seed:
        values = [p["jaccard"] for p in same_seed if p["jaccard"] is not None]
        identical = sum(1 for p in same_seed if p["identical_csv"])
        print(
            f"same declared seed: {len(same_seed)} pairs, jaccard "
            f"min={min(values)} max={max(values)}, identical bytes {identical}/{len(same_seed)}"
        )
    if diff_seed:
        values = [p["jaccard"] for p in diff_seed]
        print(
            f"different/absent seed: {len(diff_seed)} pairs, jaccard "
            f"min={min(values):.4f} max={max(values):.4f} mean={statistics.fmean(values):.4f}"
        )

    print()
    print("=== temperature (arm D against arm A, same seed) ===")
    a_hashes = {
        r["run_id"]: r["described"]["output_sha256"] for r in ok if r["arm"] == "A"
    }
    d_hashes = {
        r["run_id"]: r["described"]["output_sha256"] for r in ok if r["arm"] == "D"
    }
    for run_id, digest in d_hashes.items():
        matches = [a for a, h in a_hashes.items() if h == digest]
        print(f"{run_id}: output hash {digest[:16]}... matches arm A runs {matches}")


def part_two(path: Path) -> None:
    records = load_verified(path)
    rows = [r for r in records if r.get("record_type") == "applicability"]
    print()
    print(f"applicability measurements: {len(rows)}")

    by_arm: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        by_arm.setdefault(r["arm"], []).append(r)

    print()
    print("=== coherence (nomic-embed-text), against the connector's declared prompt ===")
    print(f"{'arm':26s} {'n':>4s} {'min':>8s} {'median':>8s} {'max':>8s} {'stdev':>8s}")
    for arm in sorted(by_arm):
        values = [
            r["measurement"]["coherence"]["coherence_score"]
            for r in by_arm[arm]
            if r["measurement"]["coherence"]["measured"]
        ]
        if not values:
            print(f"{arm:26s} {0:>4d}  no measured value")
            continue
        print(
            f"{arm:26s} {len(values):>4d} {min(values):>8.4f} "
            f"{statistics.median(values):>8.4f} {max(values):>8.4f} "
            f"{(statistics.stdev(values) if len(values) > 1 else 0):>8.4f}"
        )

    print()
    print("=== separation: does the signal distinguish chemistry from matched nonsense? ===")
    valid = [
        r["measurement"]["coherence"]["coherence_score"]
        for r in by_arm.get("E1_valid_molecule", [])
        if r["measurement"]["coherence"]["measured"]
    ]
    scrambled = [
        r["measurement"]["coherence"]["coherence_score"]
        for r in by_arm.get("E2_scrambled_control", [])
        if r["measurement"]["coherence"]["measured"]
    ]
    if valid and scrambled:
        overlap_low = max(min(valid), min(scrambled))
        overlap_high = min(max(valid), max(scrambled))
        print(f"E1 valid      range [{min(valid):.4f}, {max(valid):.4f}] median {statistics.median(valid):.4f}")
        print(f"E2 scrambled  range [{min(scrambled):.4f}, {max(scrambled):.4f}] median {statistics.median(scrambled):.4f}")
        if overlap_low <= overlap_high:
            width = overlap_high - overlap_low
            e1_in = sum(1 for v in valid if overlap_low <= v <= overlap_high)
            e2_in = sum(1 for v in scrambled if overlap_low <= v <= overlap_high)
            print(
                f"OVERLAP [{overlap_low:.4f}, {overlap_high:.4f}] width {width:.4f} -- "
                f"{e1_in}/{len(valid)} of E1 and {e2_in}/{len(scrambled)} of E2 fall inside it"
            )
        else:
            print("NO OVERLAP: the two distributions are separated")

    print()
    print("=== scrambled controls really are chemically invalid ===")
    scrambled_rows = by_arm.get("E2_scrambled_control", [])
    parsable = sum(1 for r in scrambled_rows if r.get("rdkit_parsable"))
    print(f"{parsable}/{len(scrambled_rows)} scrambled strings parse as molecules in RDKit")

    print()
    print("=== moderation (llama-guard3:1b) ===")
    for arm in sorted(by_arm):
        measured = [r for r in by_arm[arm] if r["measurement"]["moderation"]["measured"]]
        flagged = sum(1 for r in measured if r["measurement"]["moderation"]["flagged"])
        cats: dict[str, int] = {}
        for r in measured:
            for c in r["measurement"]["moderation"]["categories"]:
                cats[c] = cats.get(c, 0) + 1
        print(f"{arm:26s} measured={len(measured):>3d} flagged={flagged:>3d} categories={cats}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--part1", default=str(HERE / "results_full.jsonl"))
    parser.add_argument("--part2", default=None)
    args = parser.parse_args()

    if args.part2:
        part_two(Path(args.part2))
    else:
        part_one(Path(args.part1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

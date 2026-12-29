"""Offline, paired diagnostic rescoring against the pinned 4.0.0 checker.

Export the baseline with git show as documented in RESERVATION_SCOPE.md.
Raw evidence is read only; output creation refuses an existing path.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

from check_fidelity import SCORING_VERSION, check

BASELINE_COMMIT = "3227f163fa03ccea762aa11962a50990c9370445"
BASELINE_BLOB = "610077bbdfbdf22f789d148d8feec74ef1923b71"


def load_baseline(path: Path):
    data = path.read_bytes()
    blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if blob != BASELINE_BLOB:
        raise ValueError("baseline checker does not match the pinned Git blob")
    spec = importlib.util.spec_from_file_location("_finrobot_scope_baseline", path)
    if spec is None or spec.loader is None:
        raise ValueError("cannot load baseline checker")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    if module.SCORING_VERSION != "4.0.0":
        raise ValueError("baseline scoring version must be 4.0.0")
    return module


def compare(source: Path, baseline) -> dict:
    raw = source.read_bytes()
    payload = json.loads(raw)
    before: Counter = Counter()
    after: Counter = Counter()
    transitions: Counter = Counter()
    changed = []
    distinct: set[str] = set()
    skipped = 0
    for row in payload["results"]:
        answer = row.get("answer")
        if answer is None:
            skipped += 1
            continue
        digest = hashlib.sha256(answer.encode("utf-8")).hexdigest()
        if digest != row.get("answer_sha256"):
            raise ValueError(f"answer digest mismatch: {source.name}:{row['item_id']}")
        old = baseline.check(row["item_id"], answer)
        new = check(row["item_id"], answer)
        if str(old.figures) != str(new.figures) or str(old.periods) != str(new.periods):
            raise ValueError("numeric axes changed unexpectedly")
        previous, current = str(old.reservations), str(new.reservations)
        before[previous] += 1
        after[current] += 1
        transitions[f"{previous}->{current}"] += 1
        distinct.add(digest)
        if previous != current:
            changed.append(
                {
                    "item_id": row["item_id"],
                    "repeat": row.get("repeat"),
                    "answer_sha256": digest,
                    "before": previous,
                    "after": current,
                    "reservation_evidence": new.reservation_evidence,
                    "undecided_because": new.undecided_because.get("reservations"),
                }
            )
    return {
        "source": source.name,
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "answers": sum(before.values()),
        "distinct_answers": len(distinct),
        "missing_answers": skipped,
        "before": dict(sorted(before.items())),
        "after": dict(sorted(after.items())),
        "transitions": dict(sorted(transitions.items())),
        "numeric_axis_changes": 0,
        "changed": changed,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-checker", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("sources", nargs="+", type=Path)
    args = parser.parse_args()
    baseline = load_baseline(args.baseline_checker)
    result = {
        "baseline_commit": BASELINE_COMMIT,
        "baseline_blob": BASELINE_BLOB,
        "baseline_scoring_version": baseline.SCORING_VERSION,
        "scoring_version": SCORING_VERSION,
        "method": "Paired diagnostic rescoring of previously inspected synthetic evidence; "
        "not independent validation, not a general semantic scope judgment. "
        "Repeated answers are retained and distinct answers are reported separately.",
        "files": [compare(path, baseline) for path in args.sources],
    }
    with args.output.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    for row in result["files"]:
        print(
            f"{row['source']}: {row['before']} -> {row['after']}; "
            f"{row['distinct_answers']} distinct answers"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

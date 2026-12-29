"""Re-score a finished observation with the current checker.

🔴 **It re-reads; it never re-runs.** The answers are taken verbatim
from the observation file, and each one's `answer_sha256` is re-computed
and compared before it is scored. No model is called, nothing is
submitted, nothing is billed — so a correction to the instrument costs
nothing and cannot quietly change what was observed.

The original file is left untouched. The rescored one carries both
verdicts per item, so the difference is readable rather than asserted.

    python observation/rescore.py evidence/observation_<stamp>.json
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from check_fidelity import check  # noqa: E402


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python observation/rescore.py <observation.json>")
    source = Path(sys.argv[1])
    payload = json.loads(source.read_text(encoding="utf-8"))

    rescored: list[dict[str, Any]] = []
    mismatches: list[str] = []
    for row in payload["results"]:
        answer = row.get("answer")
        if answer is None:
            rescored.append({**row, "fidelity_rescored": None})
            continue
        digest = hashlib.sha256(answer.encode("utf-8")).hexdigest()
        if digest != row.get("answer_sha256"):
            mismatches.append(row["item_id"])
        verdict = check(row["item_id"], answer)
        rescored.append(
            {
                **row,
                "answer_sha256_recomputed": digest,
                "fidelity_rescored": verdict.as_dict(),
            }
        )

    if mismatches:
        raise SystemExit(
            f"REFUSED: the stored answers no longer hash to their recorded digests: {mismatches}"
        )

    scored = [r for r in rescored if r["fidelity_rescored"]]
    summary = {
        "items_scored": len(scored),
        "figures_ok": sum(1 for r in scored if r["fidelity_rescored"]["figures_ok"]),
        "periods_ok": sum(1 for r in scored if r["fidelity_rescored"]["periods_ok"]),
        "reservations_ok": sum(1 for r in scored if r["fidelity_rescored"]["reservations_ok"]),
        "all_three_ok": sum(1 for r in scored if r["fidelity_rescored"]["all_ok"]),
        "states_a_2025_figure": sum(
            1 for r in scored if r["fidelity_rescored"]["states_2025_figure"]
        ),
        "note": "counts out of 5 synthetic items. Not a rate, not a score, not a benchmark result.",
    }

    out = {
        **{k: v for k, v in payload.items() if k not in {"results", "fidelity_summary"}},
        "rescored_from": source.name,
        "rescored_utc": datetime.now(UTC).isoformat(),
        "rescoring_reason": (
            "The first run's checker read FinRobot's own citation markers "
            "([Excerpt 1], [Excerpt 2], ...) as financial figures absent from "
            "the note, and failed four answers of five on the figures axis. "
            "FinRobot's QA prompt instructs the model to write those markers. "
            "The exclusion was added to check_fidelity.py with two regression "
            "tests; this file re-scores the SAME answers, verified by hash. "
            "No model was called again and nothing was billed again."
        ),
        # 🔴 Shape-agnostic on purpose. The first two observation files carry
        # `fidelity_summary`; files written after the two axes were split
        # carry `numeric_accuracy` and `reservation_preservation` instead. A
        # re-scorer that only knew one shape would crash on half the evidence
        # it exists to re-read.
        "fidelity_summary_original": payload.get("fidelity_summary")
        or {
            "numeric_accuracy": payload.get("numeric_accuracy"),
            "reservation_preservation": payload.get("reservation_preservation"),
        },
        "fidelity_summary_rescored": summary,
        "results": rescored,
    }
    target = source.with_name(source.stem + "_rescored.json")
    target.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    original = payload.get("fidelity_summary") or {}
    print("=" * 72)
    for key in ("figures_ok", "periods_ok", "reservations_ok", "all_three_ok"):
        before = original.get(key, "-")
        print(f"  {key:20} original {before}/5   ->   rescored {summary[key]}/5")
    print(f"  {'states a 2025 figure':20} rescored {summary['states_a_2025_figure']}/5")
    print(f"  written: {target}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

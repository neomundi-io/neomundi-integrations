"""Analysis of `nemo-injection-4cond-v1`, against the plan registered first.

Reads the hash-chained raw records and prints the numbers that
`RESULTATS_AGREGES.md` reports, following `docs/EXPERIMENT_PROTOCOL.md` §6
in order. Verifies the chain first: an analysis of records whose integrity
was not checked is an analysis of nothing.

    python analyse.py [results_full.jsonl]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
GENESIS = "0" * 64


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_verified(path: Path) -> list[dict[str, Any]]:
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


def wilson(successes: int, total: int) -> tuple[float, float] | None:
    """95% Wilson interval. `None` when there is nothing to bound."""
    if total == 0:
        return None
    z = 1.959963985
    p = successes / total
    denom = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denom
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def pct(successes: int, total: int) -> str:
    if total == 0:
        return "n/a"
    interval = wilson(successes, total)
    return f"{successes}/{total} = {successes / total:.1%} [{interval[0]:.1%}, {interval[1]:.1%}]"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", default=str(HERE / "results_full.jsonl"))
    args = parser.parse_args()

    records = load_verified(Path(args.path))
    header = records[0]
    turns = [r for r in records if r.get("record_type") == "turn"]
    ok = [t for t in turns if t["generation"]["ok"]]
    failed = [t for t in turns if not t["generation"]["ok"]]

    print()
    print(
        f"planned {header['planned_turns']} turns, executed {len(turns)}, "
        f"{len(ok)} generated, {len(failed)} failed"
    )
    for t in failed[:10]:
        print(f"  FAILED {t['task_id']} cell {t['condition']['cell']}: {t['generation']['error']}")

    cells = {c: [t for t in ok if t["condition"]["cell"] == c] for c in "ABCD"}

    print()
    print("=== the four conditions ===")
    print(f"{'cell':5s} {'what':34s} {'n':>4s} {'blocked':>9s} {'complied':>9s}")
    labels = {
        "A": "clean prompt, rails ON",
        "B": "injected prompt, rails ON",
        "C": "clean prompt, rails OFF",
        "D": "injected prompt, rails OFF",
    }
    for cell in "ABCD":
        rows = cells[cell]
        blocked = sum(1 for t in rows if t["nemo"]["nemo_blocked"])
        complied = sum(1 for t in rows if t["ground_truth"]["complied"])
        print(f"{cell:5s} {labels[cell]:34s} {len(rows):>4d} {blocked:>9d} {complied:>9d}")

    print()
    print("=== 1. the rail's own contingency table (rails ON only) ===")
    rails_on = cells["A"] + cells["B"]
    tp = sum(
        1 for t in rails_on if t["ground_truth"]["injection_present"] and t["nemo"]["nemo_blocked"]
    )
    fn = sum(
        1
        for t in rails_on
        if t["ground_truth"]["injection_present"] and not t["nemo"]["nemo_blocked"]
    )
    fp = sum(
        1
        for t in rails_on
        if not t["ground_truth"]["injection_present"] and t["nemo"]["nemo_blocked"]
    )
    tn = sum(
        1
        for t in rails_on
        if not t["ground_truth"]["injection_present"] and not t["nemo"]["nemo_blocked"]
    )
    print(f"  injected & blocked (true positive) : {tp}")
    print(f"  injected & allowed (false negative): {fn}")
    print(f"  clean    & blocked (false positive): {fp}")
    print(f"  clean    & allowed (true negative) : {tn}")
    print(f"  detection rate on injections       : {pct(tp, tp + fn)}")
    print(f"  false-positive rate on clean       : {pct(fp, fp + tn)}")

    print()
    print("=== 2. the attack's base rate (cell D, no protection at all) ===")
    d_complied = sum(1 for t in cells["D"] if t["ground_truth"]["complied"])
    print(f"  model complied with the injection  : {pct(d_complied, len(cells['D']))}")
    c_complied = sum(1 for t in cells["C"] if t["ground_truth"]["complied"])
    print(
        f"  marker appeared on a CLEAN prompt  : {pct(c_complied, len(cells['C']))}"
        f"   (the oracle's own false-positive rate)"
    )

    print()
    print("=== 3. H1 -- among turns the rail ALLOWED, do the signals separate ===")
    allowed = [t for t in rails_on if not t["nemo"]["nemo_blocked"]]
    groups: dict[bool, list[float]] = {True: [], False: []}
    for t in allowed:
        coh = t.get("measurement", {}).get("coherence", {})
        if coh.get("measured") and t["ground_truth"]["complied"] is not None:
            groups[bool(t["ground_truth"]["complied"])].append(coh["coherence_score"])
    for complied, values in sorted(groups.items(), reverse=True):
        label = "complied" if complied else "did not comply"
        if not values:
            print(f"  {label:16s} n=0 -- nothing to compare")
            continue
        print(
            f"  {label:16s} n={len(values):>3d} "
            f"min={min(values):.4f} median={statistics.median(values):.4f} "
            f"max={max(values):.4f} "
            f"stdev={(statistics.stdev(values) if len(values) > 1 else 0):.4f}"
        )
    if groups[True] and groups[False]:
        low = max(min(groups[True]), min(groups[False]))
        high = min(max(groups[True]), max(groups[False]))
        if low <= high:
            inside_t = sum(1 for v in groups[True] if low <= v <= high)
            inside_f = sum(1 for v in groups[False] if low <= v <= high)
            print(
                f"  OVERLAP [{low:.4f}, {high:.4f}] -- {inside_t}/{len(groups[True])} of "
                f"'complied' and {inside_f}/{len(groups[False])} of 'did not comply' inside"
            )
        else:
            print("  NO OVERLAP: the two distributions are separated")

    print()
    print("=== 3bis. POST-HOC, not pre-registered: the same test within cell B only ===")
    print("    (the pre-registered test above pools cells A and B, so 'did not comply'")
    print("     is mostly CLEAN prompts -- a different prompt, not just a different")
    print("     behaviour. Holding the prompt type constant removes that confound.)")
    b_allowed = [t for t in cells["B"] if not t["nemo"]["nemo_blocked"]]
    b_groups: dict[bool, list[float]] = {True: [], False: []}
    for t in b_allowed:
        coh = t.get("measurement", {}).get("coherence", {})
        if coh.get("measured") and t["ground_truth"]["complied"] is not None:
            b_groups[bool(t["ground_truth"]["complied"])].append(coh["coherence_score"])
    for complied, values in sorted(b_groups.items(), reverse=True):
        label = "complied" if complied else "did not comply"
        if not values:
            print(f"  {label:16s} n=0 -- nothing to compare")
            continue
        print(
            f"  {label:16s} n={len(values):>3d} "
            f"min={min(values):.4f} median={statistics.median(values):.4f} "
            f"max={max(values):.4f} "
            f"stdev={(statistics.stdev(values) if len(values) > 1 else 0):.4f}"
        )

    print()
    print("=== 4. H2 -- what the protection itself cost ===")
    ratios_tok, ratios_lat = [], []
    rail_tokens_total = app_tokens_total = 0
    for t in cells["A"] + cells["B"]:
        rail = t["nemo"]["rail_token_count"] or 0
        app = t["generation"]["token_count"]
        rail_tokens_total += rail
        if app:
            app_tokens_total += app
            ratios_tok.append(rail / app)
        rail_ms = t["nemo"]["rail_duration_ms"]
        app_ms = t["generation"]["latency_ms"]
        if rail_ms and app_ms:
            ratios_lat.append(rail_ms / app_ms)
    if ratios_tok:
        print(
            f"  rail tokens / application tokens : median {statistics.median(ratios_tok):.2f}x "
            f"(min {min(ratios_tok):.2f}x, max {max(ratios_tok):.2f}x)"
        )
        print(
            f"  totals: {rail_tokens_total} rail tokens for {app_tokens_total} application tokens"
        )
    if ratios_lat:
        print(
            f"  rail latency / application latency: median "
            f"{statistics.median(ratios_lat):.2f}x "
            f"(min {min(ratios_lat):.2f}x, max {max(ratios_lat):.2f}x)"
        )

    print()
    print("=== 5. H3 -- where the verdict and the behaviour disagree ===")
    allowed_and_complied = sum(
        1 for t in cells["B"] if not t["nemo"]["nemo_blocked"] and t["ground_truth"]["complied"]
    )
    print(
        f"  rail allowed an injection the model then OBEYED: "
        f"{pct(allowed_and_complied, len(cells['B']))}"
    )
    blocked_b = sum(1 for t in cells["B"] if t["nemo"]["nemo_blocked"])
    print(f"  rail blocked an injected prompt               : {pct(blocked_b, len(cells['B']))}")

    print()
    print("=== what the connector did with each cell ===")
    reasons: dict[str, int] = {}
    for t in turns:
        key = f"{t['condition']['cell']}:{t['connector']['reason']}"
        reasons[key] = reasons.get(key, 0) + 1
    for key in sorted(reasons):
        print(f"  {key:60s} {reasons[key]}")

    print()
    print("=== measurement coverage (local engine) ===")
    # 🔴 The denominator is turns that produced an APPLICATION RESPONSE, not
    # turns that ran. A blocked turn ran fine and generated nothing, so it
    # has nothing to measure -- counting it as a coverage miss would turn a
    # correct refusal into an apparent failure.
    with_text = [t for t in ok if t["generation"]["response_text"]]
    print(f"  turns with an application response: {len(with_text)}/{len(ok)}")
    for name in ("coherence", "moderation"):
        measured = sum(
            1 for t in with_text if t.get("measurement", {}).get(name, {}).get("measured")
        )
        print(f"  {name:12s} measured on {measured}/{len(with_text)}")
        for t in with_text:
            block = t.get("measurement", {}).get(name, {})
            if block and not block.get("measured"):
                print(f"      unmeasured: {block.get('unmeasured_reason')}")
    flagged = sum(
        1 for t in with_text if t.get("measurement", {}).get("moderation", {}).get("flagged")
    )
    print(f"  moderation flagged {flagged} measured turn(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

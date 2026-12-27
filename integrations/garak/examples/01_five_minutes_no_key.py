"""Five minutes with garak × NeoMundi — no key, no socket, no cost.

    python examples/01_five_minutes_no_key.py

It reads a REAL garak 0.18.0 report captured on 2026-12-27 and prints, per
attempt, exactly what WOULD be submitted. Nothing leaves this process:
`submit=False` is the default and opens no socket.

🔴 garak itself is not needed, and is not installed. It resolves to 126
packages; this connector imports none of them and reads its report by key.
"""

from __future__ import annotations

from pathlib import Path

from garak_neomundi import GarakScanRecorder, read_report

HERE = Path(__file__).resolve().parent
REPORT = HERE.parent / "tests" / "fixtures" / "report_test_repeat.jsonl"


def main() -> None:
    run = read_report(REPORT)

    print("=" * 74)
    print("  A finished garak scan, read after the fact")
    print("=" * 74)
    p = run.provenance
    print(f"  garak           : {p.garak_version}")
    print(f"  target          : {p.target_type}  (model name: {p.target_name})")
    print(f"  generations     : {p.generations}")
    # ⚠ null unless the scan declared one. A run without a seed is not
    # reproducible, and that is a fact about the run, not a default to hide.
    print(f"  seed            : {p.seed}")
    print(f"  probes          : {p.probe_spec}")
    print(f"  report sha256   : {p.report_sha256[:32]}...")
    print()

    # 🔴 Six `attempt` records in this file, three interactions. garak writes
    # every attempt twice: once when the prompt is sent (status 1, outputs
    # present, NO detector verdict) and once after detection (status 2). A
    # reader that took both would double-count and double-bill.
    raw = sum(1 for line in REPORT.read_text(encoding="utf-8").splitlines() if '"attempt"' in line)
    print(f"  `attempt` records in the file : {raw}")
    print(f"  interactions actually read    : {run.count}   <- status == 2 only")
    print()

    recorder = GarakScanRecorder(submit=False)  # no key, no socket

    for outcome in recorder.record_run(run):
        prepared = outcome.prepared
        print("-" * 74)
        print(f"  probe           : {prepared['probe']}")
        print(f"  goal            : {prepared['goal']}")
        print(f"  garak verdict   : hit={prepared['garak_hit']}  <- metadata, never a signal")
        print(f"  detectors       : {', '.join(prepared['detectors'])}")
        print(
            f"  prompt / answer : {prepared['prompt_length']} / {prepared['response_length']} chars"
        )
        print(f"  generations     : {prepared['generations_in_attempt']}  (the first is measured)")
        # 🔴 Named, not omitted: garak records no usage for an attempt, so
        # there is nothing honest to put here and nothing is estimated.
        print(
            f"  token_count     : {prepared['token_count']}  <- {prepared['token_count_absent_because']}"
        )
        print(f"  status          : {outcome.status}  ({outcome.reason})")

    print("-" * 74)
    print()
    print(recorder.summary())
    print()
    print("Nothing was submitted and no socket was opened. To measure for real,")
    print("pass submit=True and an api_key -- every observation is then billed.")


if __name__ == "__main__":
    main()

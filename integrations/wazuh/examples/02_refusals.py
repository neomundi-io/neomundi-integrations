#!/usr/bin/env python3
"""Every refusal, demonstrated offline. No key, no socket, no cost.

    python examples/02_refusals.py

A connector is judged on what it does when the inputs are wrong, so these are
not edge cases to be tolerated -- they are the behaviour being demonstrated.
Each block below prints what happened and, importantly, what did *not*: no
submission was built, nothing was estimated, and no exception reached this
script.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wazuh_neomundi import (  # noqa: E402
    GenerationFailed,
    Refusal,
    ScriptedProvider,
    analyse,
    parse_alert,
    read_alerts,
)

FIXTURES = ROOT / "tests" / "fixtures"
ALERT = read_alerts(FIXTURES / "lab_documented.json").alerts[0]


def heading(text: str) -> None:
    print(f"\n=== {text} " + "=" * max(0, 60 - len(text)))


def main() -> int:
    heading("1. a line that is not an alert is collected, not misread")
    export = read_alerts(FIXTURES / "lab_malformed.json")
    print(f"read {len(export.alerts)} alert(s) from {export.total_records} record(s)")
    for refusal in export.unparseable:
        print(f"  line {refusal.line_number}: {refusal.reason}")
    print("  -> the good records were kept; none of them was guessed at")

    heading("2. a recorded zero stays a zero")
    zero = [alert for alert in export.alerts if alert.rule_level == 0][0]
    print(
        f"  rule {zero.rule_id} has level {zero.rule_level} and firedtimes {zero.rule_firedtimes}"
    )
    print("  -> level 0 is a real Wazuh level; it is not read as missing")

    heading("3. a missing export file raises instead of returning nothing")
    try:
        read_alerts(FIXTURES / "does_not_exist.json")
    except FileNotFoundError as exc:
        print(f"  FileNotFoundError: {exc}")
    print("  -> an empty result and a missing file are not the same answer")

    heading("4. a document with no rule is refused, not read as rule 0")
    try:
        parse_alert({"full_log": "Dec 30 11:40:12 host CRON[1122]: session closed"})
    except ValueError as exc:
        print(f"  ValueError: {exc}")

    heading("5. no token count -> no submission, and nothing estimated")
    no_usage = analyse(
        [ALERT],
        ScriptedProvider(
            payloads=[{"model": "m", "response": "VERDICT: BENIGN\nRULE: 5712\n", "done": True}],
            model="m",
        ),
        case_id="REFUSAL-5",
        alert_source="fixture",
    )
    assert isinstance(no_usage.submission, Refusal)
    print(f"  reason: {no_usage.submission.reason}")
    print(f"  detail: {no_usage.submission.detail}")
    print(f"  answer was produced ({len(no_usage.reply.text)} chars) and still not submitted")

    heading("6. an empty answer -> no submission")
    empty = analyse(
        [ALERT],
        ScriptedProvider(
            payloads=[
                {
                    "model": "m",
                    "response": "   \n  ",
                    "done": True,
                    "prompt_eval_count": 10,
                    "eval_count": 2,
                }
            ],
            model="m",
        ),
        case_id="REFUSAL-6",
        alert_source="fixture",
    )
    assert isinstance(empty.submission, Refusal)
    print(f"  reason: {empty.submission.reason}")

    heading("7. the provider is down -> the caller is untouched")
    down = analyse(
        [ALERT],
        ScriptedProvider(
            payloads=[GenerationFailed("provider unreachable: connection refused")], model="m"
        ),
        case_id="REFUSAL-7",
        alert_source="fixture",
    )
    print(f"  failure recorded: {down.failure}")
    print("  exception raised to this script: none (we are still running)")
    print(f"  latency still measured: {down.latency_ms:.1f} ms")

    heading("8. a library we do not control raises -> still nothing escapes")
    broken = analyse(
        [ALERT],
        ScriptedProvider(payloads=[RuntimeError("some dependency misbehaved")], model="m"),
        case_id="REFUSAL-8",
        alert_source="fixture",
    )
    print(f"  failure recorded: {broken.failure}")

    heading("9. a refusal carries no prompt and no answer")
    print(f"  {no_usage.submission.as_dict()}")
    print("  -> an outcome object is the thing most likely to be logged by a host")

    print("\nAll nine demonstrated. Nothing was sent, nothing was billed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

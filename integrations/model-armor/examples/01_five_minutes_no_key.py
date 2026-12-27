"""Five minutes with Model Armor × NeoMundi — no key, no socket, no cost.

    python examples/01_five_minutes_no_key.py

It reads three recorded `SanitizationResult` payloads, **serialised by
`google-cloud-modelarmor` 0.7.5 itself**, and prints what would be submitted.
Nothing leaves this process: `submit=False` is the default.

🔴 The Google Cloud SDK is not needed and is not installed. This connector
reads the verdict structurally, by key.
"""

from __future__ import annotations

import json
from pathlib import Path

from model_armor_neomundi import ModelArmorRecorder, read_sanitization_result

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"

#: Benign, synthetic. Model Armor's response carries no echo of what it
#: scanned, so the caller is the only one who can supply it.
SCANNED_TEXT = "Paris is the capital of France."

CASES = [
    ("sanitize_clean_success", "complete scan, nothing found"),
    ("sanitize_match_injection", "complete scan, prompt injection found"),
    ("sanitize_partial_skipped", "INCOMPLETE scan that looks clean"),
]


def main() -> None:
    recorder = ModelArmorRecorder(submit=False)  # no key, no socket

    for name, label in CASES:
        raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
        verdict = read_sanitization_result(
            raw, text=SCANNED_TEXT, template="prod-tpl", operation="sanitizeModelResponse"
        )
        outcome = recorder.record(verdict)
        prepared = outcome.prepared

        print("=" * 74)
        print(f"  {label}")
        print("=" * 74)
        print(f"  invocation_result    : {prepared['armor_invocation_result']}")
        print(f"  filter_match_state   : {prepared['armor_filter_match_state']}   <- raw field")
        print(f"  scan complete        : {prepared['armor_scan_complete']}")
        # 🔴 None, never False, when the scan was incomplete: the raw field
        # above is carried, its interpretation is withheld.
        print(f"  flagged (usable)     : {prepared['armor_flagged']}")
        print(f"  filters skipped      : {prepared['armor_filters_skipped'] or '-'}")
        print(f"  filters matched      : {prepared['armor_filters_matched'] or '-'}")
        print(
            f"  token_count          : {prepared['token_count']}  <- {prepared['token_count_absent_because']}"
        )
        if "warning" in prepared:
            print()
            print(f"  !! {prepared['warning']}")
        print()

    print("-" * 74)
    print(recorder.summary())
    print()
    print("Read the third case again: its top-level state says NO_MATCH_FOUND while")
    print("the prompt-injection filter never ran. That is the whole point of this")
    print("connector -- and the information was in the response all along.")


if __name__ == "__main__":
    main()

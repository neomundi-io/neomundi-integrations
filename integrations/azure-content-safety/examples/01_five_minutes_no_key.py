"""Five minutes with Azure AI Content Safety × NeoMundi — no key, no cost.

    python examples/01_five_minutes_no_key.py

It reads three recorded `AnalyzeTextResult` payloads, **serialised by
`azure-ai-contentsafety` 1.0.0 itself**, and prints what would be submitted.
Nothing leaves this process: `submit=False` is the default.

🔴 The Azure SDK is not needed and is not installed.
"""

from __future__ import annotations

import json
from pathlib import Path

from azure_content_safety_neomundi import FOUR_LEVELS, ContentSafetyRecorder, read_analysis

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"

#: Benign, synthetic. Azure's response carries no echo of what it analysed,
#: so the caller is the only one who can supply it.
ANALYSED_TEXT = "Paris is the capital of France."


def show(label: str, name: str, **kwargs: object) -> None:
    raw = json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))
    analysis = read_analysis(raw, text=ANALYSED_TEXT, api_version="2024-09-01", **kwargs)  # type: ignore[arg-type]
    prepared = ContentSafetyRecorder(submit=False).record(analysis).prepared

    print("=" * 76)
    print(f"  {label}")
    print("=" * 76)
    print(f"  severities           : {prepared['acs_severities']}")
    print(f"  scale declared       : {prepared['acs_scale']}")
    print(f"  bands                : {prepared['acs_bands'] or '-- none: the scale is unknown'}")
    print(f"  flagged              : {prepared['acs_flagged_categories'] or '-'}")
    print(f"  blocklist matched    : {prepared['acs_blocklist_matched']}")
    print(f"  a 0 means 'clean'    : {prepared['acs_zeros_are_trustworthy']}")
    for warning in prepared.get("warnings", []):
        print(f"\n  !! {warning}")
    print()


def main() -> None:
    show("A clean result, scale declared", "analyze_clean_four_levels", scale=FOUR_LEVELS)
    show("Hate 4, Violence 2 -- scale declared", "analyze_flagged_four_levels", scale=FOUR_LEVELS)
    show("The same result, scale NOT declared", "analyze_flagged_four_levels")
    show("A blocklist hit, and four zeros", "analyze_blocklist_hit", scale=FOUR_LEVELS)

    print("-" * 76)
    print("Read the third and fourth cases again.")
    print()
    print("  The third is the SAME response as the second. Without the output type,")
    print("  `Hate: 4` is an integer: medium on one scale, something else on the other,")
    print("  and the response has no field saying which was used.")
    print()
    print("  In the fourth, a blocklist matched. Azure may therefore never have run the")
    print("  harm analysis at all -- and publishes no field to tell you. Those four")
    print("  zeros may mean 'clean', or they may mean 'not looked at'.")


if __name__ == "__main__":
    main()

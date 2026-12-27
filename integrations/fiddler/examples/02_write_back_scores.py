"""The write-back, and the rule that makes it worth trusting.

NeoMundi measures a Fiddler span; the result goes back onto that same span as
Fiddler scores, beside Fiddler's own evaluator scores. The example shows two
measurements of the SAME shape, and the only thing that differs is what the
NeoMundi server declared measured:

* a COMPLETE measurement -- five signals declared measured, five numeric
  scores planned, plus a categorical summary;
* a PARTIAL one -- two signals NOT declared measured, and so **no numeric
  score for them**, even though the payload still carries a number for each.

🔴 That second case is the whole point. Transporting a coherence score of 1.0
for a check that never ran would put a reassuring number on someone's
dashboard that no measurement supports. The withholding rule refuses it, and
the summary says which signals were withheld and why.

Nothing is sent: `dry_run=True` builds every row and posts none. What is real
is the connector, the SDK's parsing of a real captured production response,
and the planning. What is simulated is the Fiddler tenant.

    pip install -e ".[dev]"
    python examples/02_write_back_scores.py

Exit code 0 means the expected pattern held.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
from neomundi import COVERAGE_SIGNALS, NeoMundiClient

from fiddler_neomundi import FiddlerScoreWriter, plan_scores

FIXTURES = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
APPLICATION_ID = "550e8400-e29b-41d4-a716-446655440000"
SPAN_ID = "a1b2c3d4e5f60718"


def measurement(fixture: str):
    """A real GovernResult, parsed by the real SDK from a stored payload."""
    payload = json.loads((FIXTURES / fixture).read_text(encoding="utf-8"))
    note = payload.get("_fixture_origin", "unknown")
    payload = {k: v for k, v in payload.items() if not k.startswith("_fixture_")}
    client = NeoMundiClient(
        api_key="ct_test_fiddler",
        base_url="https://example.invalid",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )
    return client.govern(token_count=14, latency_ms=412.0), note


def report(title: str, fixture: str) -> tuple[int, int]:
    result, origin = measurement(fixture)
    scores, written, withheld = plan_scores(result, SPAN_ID)

    print(f"## {title}")
    print(f"fixture origin        : {origin}")
    print(f"measurement.status    : {result.measurement.status if result.measurement else None}")
    print(f"server declared       : {sorted(result.measured_signals or [])}")
    print()
    print("rows that WOULD be written to the Fiddler span:")
    for score in scores:
        if score.score_type == "numeric":
            print(f"  numeric      {score.name:<48} {score.value}")
        else:
            print(f"  categorical  {score.name:<48} {score.label}")
    if withheld:
        print()
        print("rows DELIBERATELY NOT written, and why:")
        for signal, reason in withheld.items():
            published = getattr(result.quality, signal, None)
            print(f"  withheld     neomundi.{signal}")
            print(f"               reason        : {reason}")
            print(f"               NOT WRITTEN   : the payload still carries {published!r}")
    print()
    return len(written), len(withheld)


def main() -> int:
    complete_written, complete_withheld = report(
        "a COMPLETE measurement", "govern_complete_allow.json"
    )
    partial_written, partial_withheld = report(
        "a PARTIAL measurement", "govern_partial_derived.json"
    )

    # And the writer itself, in dry run: every row built, none sent.
    result, _ = measurement("govern_complete_allow.json")
    writer = FiddlerScoreWriter(
        base_url="https://tenant.example.invalid",
        api_key="fks_not_a_real_key",
        application_id=APPLICATION_ID,
        dry_run=True,
    )
    outcome = writer.write(result, SPAN_ID)
    writer.close()

    print("## the writer, dry_run=True")
    print(f"status                : {outcome.status}")
    print(f"rows planned          : {len(outcome.planned)}")
    print("rows sent             : 0")
    print(f"reason                : {outcome.reason}")
    print()
    print("one planned row, in full, as it would reach POST /v3/scores/bulk:")
    print(json.dumps(outcome.planned[0].as_payload(), indent=2, ensure_ascii=False))
    print()

    held = (
        complete_written == len(COVERAGE_SIGNALS)
        and complete_withheld == 0
        and partial_written == len(COVERAGE_SIGNALS) - 2
        and partial_withheld == 2
        and outcome.status == "not_written_dry_run"
        and len(outcome.planned) == len(COVERAGE_SIGNALS) + 1
    )
    print(
        "expected pattern (complete: 5 written 0 withheld; partial: 3 written "
        f"2 withheld; nothing sent): {held}"
    )
    return 0 if held else 1


if __name__ == "__main__":
    sys.exit(main())

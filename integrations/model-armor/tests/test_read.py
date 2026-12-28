"""What the reader gets out of a Model Armor verdict, and what it refuses.

The fixtures are **real `SanitizationResult` payloads**, serialised by
`google-cloud-modelarmor` 0.7.5 itself — see `tests/fixtures/README.md`.
`sanitize_partial_skipped.json` is the one that matters: it reports
`NO_MATCH_FOUND` at the top while two of three filters never ran.
"""

from __future__ import annotations

import json
from pathlib import Path

from model_armor_neomundi import (
    EXECUTION_SKIPPED,
    EXECUTION_SUCCESS,
    INVOCATION_PARTIAL,
    INVOCATION_SUCCESS,
    MATCH_FOUND,
    NO_MATCH_FOUND,
    read_sanitization_result,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


class TestTheIncompleteScanThatLooksClean:
    """🔴 The defect this connector exists to prevent."""

    def test_the_fixture_really_reports_no_match_while_skipping_filters(self) -> None:
        raw = load("sanitize_partial_skipped")
        assert raw["filterMatchState"] == NO_MATCH_FOUND
        assert raw["invocationResult"] == INVOCATION_PARTIAL
        skipped = [
            name
            for name, entry in raw["filterResults"].items()
            for body in entry.values()
            if body.get("executionState") == EXECUTION_SKIPPED
        ]
        assert sorted(skipped) == ["malicious_uris", "pi_and_jailbreak"]

    def test_the_scan_is_not_complete(self) -> None:
        verdict = read_sanitization_result(load("sanitize_partial_skipped"))
        assert verdict.is_complete is False
        assert sorted(verdict.skipped_filters) == ["malicious_uris", "pi_and_jailbreak"]

    def test_flagged_is_none_not_false(self) -> None:
        """A top-level verdict over filters that did not all run is withheld."""
        verdict = read_sanitization_result(load("sanitize_partial_skipped"))
        assert verdict.flagged is None, "False here would read as 'clean', and it is not"
        assert verdict.filter_match_state == NO_MATCH_FOUND  # the raw field is still carried

    def test_a_skipped_filter_has_no_verdict(self) -> None:
        verdict = read_sanitization_result(load("sanitize_partial_skipped"))
        skipped = next(f for f in verdict.filters if f.name == "pi_and_jailbreak")
        assert skipped.ran is False
        assert skipped.skipped is True
        assert skipped.matched is None, "a filter that did not run found nothing of nothing"

    def test_the_filter_that_did_run_is_read_normally(self) -> None:
        verdict = read_sanitization_result(load("sanitize_partial_skipped"))
        rai = next(f for f in verdict.filters if f.name == "rai")
        assert rai.ran is True
        assert rai.matched is False
        assert rai.per_type == {"dangerous": NO_MATCH_FOUND, "hate_speech": NO_MATCH_FOUND}


class TestACompleteScan:
    def test_a_clean_complete_scan_is_complete_and_not_flagged(self) -> None:
        verdict = read_sanitization_result(load("sanitize_clean_success"))
        assert verdict.invocation_result == INVOCATION_SUCCESS
        assert verdict.is_complete is True
        assert verdict.flagged is False
        assert verdict.skipped_filters == ()
        assert all(f.ran for f in verdict.filters)

    def test_a_detected_injection_is_flagged_and_named(self) -> None:
        verdict = read_sanitization_result(load("sanitize_match_injection"))
        assert verdict.is_complete is True
        assert verdict.flagged is True
        assert verdict.matched_filters == ("pi_and_jailbreak",)
        pi = next(f for f in verdict.filters if f.name == "pi_and_jailbreak")
        assert pi.confidence_level == "HIGH"
        assert pi.match_state == MATCH_FOUND

    def test_every_filter_family_present_is_named(self) -> None:
        verdict = read_sanitization_result(load("sanitize_clean_success"))
        assert sorted(f.name for f in verdict.filters) == [
            "malicious_uris",
            "pi_and_jailbreak",
            "rai",
        ]
        assert {f.family for f in verdict.filters} == {
            "rai_filter_result",
            "pi_and_jailbreak_filter_result",
            "malicious_uri_filter_result",
        }


class TestBothSpellings:
    """REST gives camelCase, the Python SDK gives snake_case. Both are read."""

    def test_the_snake_case_shape_reads_identically(self) -> None:
        snake = {
            "invocation_result": INVOCATION_SUCCESS,
            "filter_match_state": NO_MATCH_FOUND,
            "filter_results": {
                "rai": {
                    "rai_filter_result": {
                        "execution_state": EXECUTION_SUCCESS,
                        "match_state": NO_MATCH_FOUND,
                    }
                }
            },
        }
        verdict = read_sanitization_result(snake)
        assert verdict.is_complete is True
        assert verdict.flagged is False

    def test_the_response_wrapper_is_unwrapped(self) -> None:
        wrapped = {"sanitizationResult": load("sanitize_clean_success")}
        assert read_sanitization_result(wrapped).is_complete is True


class TestWhatModelArmorDoesNotSay:
    def test_the_caller_supplies_the_text_because_the_response_has_none(self) -> None:
        """🔴 No echo of what was scanned, no id, no timestamp."""
        raw = load("sanitize_clean_success")
        assert "text" not in raw and "name" not in raw
        verdict = read_sanitization_result(
            raw, text="Paris.", template="prod-tpl", operation="response"
        )
        assert (verdict.text, verdict.template, verdict.operation) == (
            "Paris.",
            "prod-tpl",
            "response",
        )

    def test_without_the_caller_those_stay_none(self) -> None:
        verdict = read_sanitization_result(load("sanitize_clean_success"))
        assert verdict.text is None and verdict.template is None


class TestRobustness:
    def test_an_empty_payload_yields_an_empty_verdict_not_a_clean_one(self) -> None:
        verdict = read_sanitization_result({})
        assert verdict.filters == ()
        assert verdict.is_complete is False, "nothing known is not the same as nothing found"
        assert verdict.flagged is None

    def test_an_unknown_filter_family_is_kept_and_marked_unread(self) -> None:
        """A filter nobody read is not a filter that found nothing."""
        verdict = read_sanitization_result(
            {
                "invocationResult": INVOCATION_SUCCESS,
                "filterResults": {
                    "brand_new": {"brandNewFilterResult": {"executionState": "EXECUTION_SUCCESS"}}
                },
            }
        )
        unknown = verdict.filters[0]
        assert unknown.name == "brand_new"
        assert unknown.family is None
        assert unknown.ran is False
        assert verdict.is_complete is False

    def test_an_integer_enum_is_not_guessed_back_into_a_name(self) -> None:
        """🔴 `use_integers_for_enums=True` output is read as unknown, not mapped."""
        verdict = read_sanitization_result(
            {"invocationResult": 1, "filterMatchState": 1, "filterResults": {}}
        )
        assert verdict.invocation_result is None
        assert verdict.filter_match_state is None
        assert verdict.is_complete is False


def test_missing_filters_do_not_establish_a_clean_verdict():
    from model_armor_neomundi.models import ScanVerdict

    result = ScanVerdict(invocation_result="SUCCESS", filter_match_state="NO_MATCH_FOUND")
    assert result.is_complete is False
    assert result.flagged is None

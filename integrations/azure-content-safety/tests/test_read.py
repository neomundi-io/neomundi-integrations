"""What an Azure Content Safety result says, and what it cannot.

The fixtures are **real `AnalyzeTextResult` payloads**, serialised by
`azure-ai-contentsafety` 1.0.0 itself — see `tests/fixtures/README.md`.
"""

from __future__ import annotations

import json
from pathlib import Path

from azure_content_safety_neomundi import (
    CATEGORIES,
    EIGHT_LEVELS,
    FOUR_LEVELS,
    read_analysis,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


class TestTheSeverityThatMeansNothingAlone:
    """🔴 The first defect this connector exists to prevent."""

    def test_the_response_does_not_say_which_scale_was_used(self) -> None:
        raw = load("analyze_flagged_four_levels")
        assert sorted(raw) == ["blocklistsMatch", "categoriesAnalysis"]
        assert "outputType" not in json.dumps(raw)

    def test_without_a_declared_scale_nothing_is_interpretable(self) -> None:
        analysis = read_analysis(load("analyze_flagged_four_levels"))
        assert analysis.scale_is_known is False
        assert all(not c.is_interpretable for c in analysis.categories)
        assert all(c.band is None for c in analysis.categories)

    def test_the_raw_severities_are_still_carried(self) -> None:
        """We withhold the interpretation, never the fact."""
        analysis = read_analysis(load("analyze_flagged_four_levels"))
        assert {c.category: c.severity for c in analysis.categories} == {
            "Hate": 4,
            "SelfHarm": 0,
            "Sexual": 0,
            "Violence": 2,
        }

    def test_with_the_scale_declared_a_band_is_named(self) -> None:
        analysis = read_analysis(load("analyze_flagged_four_levels"), scale=FOUR_LEVELS)
        bands = {c.category: c.band for c in analysis.categories}
        assert bands == {"Hate": "medium", "SelfHarm": "safe", "Sexual": "safe", "Violence": "low"}

    def test_the_same_integer_means_something_else_on_the_other_scale(self) -> None:
        """🔴 Severity 4 is 'medium' on one scale. On the other it is not named."""
        four = read_analysis(load("analyze_flagged_four_levels"), scale=FOUR_LEVELS)
        eight = read_analysis(load("analyze_flagged_four_levels"), scale=EIGHT_LEVELS)
        hate_four = next(c for c in four.categories if c.category == "Hate")
        hate_eight = next(c for c in eight.categories if c.category == "Hate")
        assert hate_four.severity == hate_eight.severity == 4
        assert hate_four.band == "medium"
        # 🔴 No band table is invented for the eight-level scale.
        assert hate_eight.is_interpretable is True
        assert hate_eight.band is None

    def test_a_value_off_the_declared_scale_is_not_interpretable(self) -> None:
        """Severity 3 does not exist under FourSeverityLevels."""
        analysis = read_analysis(
            {"categoriesAnalysis": [{"category": "Hate", "severity": 3}]}, scale=FOUR_LEVELS
        )
        hate = analysis.categories[0]
        assert hate.severity == 3
        assert hate.is_interpretable is False
        assert hate.band is None


class TestTheZeroThatMayNotMeanClean:
    """🔴 The second defect, and this one Azure gives no field to detect."""

    def test_a_blocklist_hit_with_all_severities_zero(self) -> None:
        raw = load("analyze_blocklist_hit")
        assert raw["blocklistsMatch"]
        assert all(c["severity"] == 0 for c in raw["categoriesAnalysis"])

    def test_zeros_are_not_trusted_when_the_caller_declared_nothing(self) -> None:
        """Not knowing is treated as the unsafe case, deliberately."""
        analysis = read_analysis(load("analyze_blocklist_hit"), scale=FOUR_LEVELS)
        assert analysis.blocklist_matched is True
        assert analysis.harm_analysis_may_have_been_skipped is True
        assert analysis.zeros_are_trustworthy is False

    def test_zeros_are_trusted_when_halt_was_explicitly_off(self) -> None:
        analysis = read_analysis(
            load("analyze_blocklist_hit"), scale=FOUR_LEVELS, halt_on_blocklist_hit=False
        )
        assert analysis.harm_analysis_may_have_been_skipped is False
        assert analysis.zeros_are_trustworthy is True

    def test_no_blocklist_hit_means_the_question_does_not_arise(self) -> None:
        analysis = read_analysis(load("analyze_clean_four_levels"), scale=FOUR_LEVELS)
        assert analysis.blocklist_matched is False
        assert analysis.zeros_are_trustworthy is True

    def test_the_matched_term_is_read_but_flagged_as_sensitive(self) -> None:
        analysis = read_analysis(load("analyze_blocklist_hit"))
        hit = analysis.blocklist_hits[0]
        assert hit.blocklist_name == "internal-terms"
        assert hit.item_id == "b1"
        assert hit.item_text is not None  # read here; never submitted, see the recorder


class TestReadingTheCategories:
    def test_all_four_categories_are_read_and_sorted(self) -> None:
        analysis = read_analysis(load("analyze_clean_four_levels"))
        assert tuple(c.category for c in analysis.categories) == tuple(sorted(CATEGORIES))

    def test_flagged_categories_are_scale_independent(self) -> None:
        """Non-zero is non-zero whichever scale was used."""
        analysis = read_analysis(load("analyze_flagged_four_levels"))
        assert analysis.flagged_categories == ("Hate", "Violence")
        assert analysis.max_severity == 4

    def test_a_clean_result_flags_nothing(self) -> None:
        analysis = read_analysis(load("analyze_clean_four_levels"))
        assert analysis.flagged_categories == ()
        assert analysis.max_severity == 0


class TestBothSpellings:
    def test_the_snake_case_sdk_shape_reads_identically(self) -> None:
        snake = {
            "categories_analysis": [{"category": "Hate", "severity": 6}],
            "blocklists_match": [
                {"blocklist_name": "b", "blocklist_item_id": "1", "blocklist_item_text": "x"}
            ],
        }
        analysis = read_analysis(snake, scale=FOUR_LEVELS)
        assert analysis.categories[0].band == "high"
        assert analysis.blocklist_hits[0].blocklist_name == "b"


class TestWhatAzureDoesNotSay:
    def test_the_caller_supplies_everything_contextual(self) -> None:
        """🔴 No request id, no timestamp, no echo of the input, no scale."""
        analysis = read_analysis(
            load("analyze_clean_four_levels"),
            scale=FOUR_LEVELS,
            text="Paris.",
            api_version="2024-09-01",
        )
        assert (analysis.text, analysis.api_version, analysis.scale) == (
            "Paris.",
            "2024-09-01",
            FOUR_LEVELS,
        )

    def test_without_the_caller_those_stay_none(self) -> None:
        analysis = read_analysis(load("analyze_clean_four_levels"))
        assert analysis.text is None
        assert analysis.api_version is None
        assert analysis.scale is None


class TestRobustness:
    def test_an_empty_payload_reads_as_empty_not_as_clean(self) -> None:
        analysis = read_analysis({})
        assert analysis.categories == ()
        assert analysis.max_severity is None, "no categories is not a severity of zero"
        assert analysis.flagged_categories == ()

    def test_a_category_without_a_name_is_skipped_not_guessed(self) -> None:
        analysis = read_analysis({"categoriesAnalysis": [{"severity": 4}]})
        assert analysis.categories == ()

    def test_a_non_integer_severity_is_read_as_absent(self) -> None:
        analysis = read_analysis(
            {"categoriesAnalysis": [{"category": "Hate", "severity": "high"}]},
            scale=FOUR_LEVELS,
        )
        assert analysis.categories[0].severity is None
        assert analysis.categories[0].is_interpretable is False

    def test_a_category_azure_adds_later_is_read_not_dropped(self) -> None:
        analysis = read_analysis(
            {"categoriesAnalysis": [{"category": "Weapons", "severity": 2}]}, scale=FOUR_LEVELS
        )
        assert analysis.categories[0].category == "Weapons"
        assert analysis.categories[0].band == "low"


def test_absent_blocklist_and_missing_severity_are_unknown():
    for obj in ({}, {"blocklistsMatch": None}, {"blocklists_match": None}):
        result = read_analysis({**obj, "categoriesAnalysis": [{"category": "Hate"}]})
        assert result.blocklist_matched is None
        assert result.categories[0].is_zero is None
        assert result.zeros_are_trustworthy is False
    assert read_analysis({"blocklistsMatch": []}).blocklist_matched is False

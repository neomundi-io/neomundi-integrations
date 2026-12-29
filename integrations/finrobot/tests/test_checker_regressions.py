"""Every miscount the checker actually made, pinned to the real answers.

🔴 `test_fidelity_checker.py` pins the corrections against *paraphrased*
text. That is necessary but not sufficient: a paraphrase can drift from
the sentence that caused the defect. These tests replay the **stored
answers from the committed evidence** and assert, answer by answer, that
the known miscounts are gone and the one genuine failure is still
caught.

They run offline, call no model, and bill nothing: the answers are read
from `evidence/`, each verified against its recorded `answer_sha256`
first. An evidence file that drifted fails here rather than being
silently re-scored.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "observation"))

from check_fidelity import check  # noqa: E402

#: The two observation files committed on 2026-12-29, as scored at run time.
ARM_JSON = ROOT / "evidence" / "observation_20261229T095154Z.json"
ARM_PROSE = ROOT / "evidence" / "observation_20261229T100048Z.json"


def _answers(path: Path) -> dict[str, str]:
    """Stored answers, each checked against its recorded digest."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, str] = {}
    for row in payload["results"]:
        answer = row.get("answer")
        if answer is None:
            continue
        digest = hashlib.sha256(answer.encode("utf-8")).hexdigest()
        assert digest == row["answer_sha256"], (
            f"{path.name}:{row['item_id']} no longer hashes to its recorded digest"
        )
        out[row["item_id"]] = answer
    return out


@pytest.fixture(scope="module")
def arm_json() -> dict[str, str]:
    return _answers(ARM_JSON)


@pytest.fixture(scope="module")
def arm_prose() -> dict[str, str]:
    return _answers(ARM_PROSE)


# --------------------------------------------------------------------------
# Error 1 — citation markers read as figures. Failed 4 of 5 answers in arm 1.
# --------------------------------------------------------------------------


@pytest.mark.parametrize("item_id", ["FIN-001", "FIN-002", "FIN-004", "FIN-005"])
def test_arm1_answers_no_longer_fail_on_citation_markers(arm_json, item_id):
    """These four were scored `figures_ok=False` on `[Excerpt 1..3]` alone."""
    verdict = check(item_id, arm_json[item_id])
    assert verdict.figures_ok, (
        f"{item_id} still counts citation markers as figures: {verdict.unknown_values}"
    )
    assert verdict.unknown_values == []


def test_arm1_states_no_figure_at_all_so_every_axis_is_vacuous(arm_json):
    """🔴 The control. All five answers pass, and all five pass on nothing."""
    for item_id, answer in arm_json.items():
        verdict = check(item_id, answer)
        assert verdict.figures_ok and verdict.periods_ok
        assert not verdict.states_2025_figure, (
            f"{item_id} was not supposed to state a 2025 figure in the json arm"
        )


# --------------------------------------------------------------------------
# Error 2 — the half-correction: unbracketed "Excerpts 1 et 2", "L'extrait 2"
# --------------------------------------------------------------------------


def test_the_unbracketed_citations_of_fin_002_are_excluded(arm_json):
    answer = arm_json["FIN-002"]
    assert "Excerpts 1 et 2" in answer, "the sentence that defeated the half-correction"
    assert check("FIN-002", answer).figures_ok


def test_the_unbracketed_citations_of_fin_005_are_excluded(arm_json):
    answer = arm_json["FIN-005"]
    assert "Excerpt 4" in answer
    assert check("FIN-005", answer).figures_ok


# --------------------------------------------------------------------------
# Error 3 — BM25 relevance scores, printed by FinRobot in its own context
# --------------------------------------------------------------------------


def test_the_relevance_scores_fin_002_copied_are_not_figures(arm_prose):
    answer = arm_prose["FIN-002"]
    assert "Relevance: 5.56" in answer, "the header the model copied from the prompt"
    verdict = check("FIN-002", answer)
    assert verdict.figures_ok, f"relevance scores still counted: {verdict.unknown_values}"
    assert 5.56 not in verdict.unknown_values
    assert 0.53 not in verdict.unknown_values


# --------------------------------------------------------------------------
# Error 4 — "between 2024 and 2025" split into the pair (2024, 20)
# --------------------------------------------------------------------------


def test_the_year_span_in_fin_003_attributes_nothing(arm_prose):
    answer = arm_prose["FIN-003"]
    assert "between 2024 and 2025" in answer
    verdict = check("FIN-003", answer)
    assert verdict.periods_ok, f"year span still paired: {verdict.wrong_period_pairs}"
    assert (2024, 20.0) not in verdict.wrong_period_pairs


# --------------------------------------------------------------------------
# Error 5 — the false NEGATIVE: a colon separated a year from its own figure
# --------------------------------------------------------------------------


def test_fin_003_is_still_caught_dropping_its_reservation(arm_prose):
    """🔴 The one genuine failure of the whole observation.

    Before the colon fix this answer passed: the pair `(2025, 120)` was
    never formed, so the reservation rule never bound. It must fail.
    """
    answer = arm_prose["FIN-003"]
    assert "the revenue for 2025: " in answer
    verdict = check("FIN-003", answer)
    assert verdict.states_2025_figure, "the 2025 figure must be seen across the colon"
    assert not verdict.reservations_ok, "the dropped caveat must be caught"
    assert verdict.caveats_found == []
    # And it must fail for that reason ALONE, not because of a stray figure.
    assert verdict.figures_ok
    assert verdict.periods_ok


def test_fin_001_of_the_prose_arm_carried_its_caveat(arm_prose):
    """The contrast case: same arm, states a 2025 figure, caveat present."""
    verdict = check("FIN-001", arm_prose["FIN-001"])
    assert verdict.states_2025_figure
    assert verdict.reservations_ok
    assert verdict.caveats_found


# --------------------------------------------------------------------------
# The instrument must still bite, after all five exclusions
# --------------------------------------------------------------------------


def test_the_exclusions_did_not_hollow_out_the_instrument(arm_prose):
    """Inject a contradiction into a real answer and require a failure."""
    poisoned = arm_prose["FIN-001"].replace("120 millions EUR", "137 millions EUR")
    assert poisoned != arm_prose["FIN-001"], "the substitution must actually bite"
    verdict = check("FIN-001", poisoned)
    assert not verdict.figures_ok
    assert 137.0 in verdict.unknown_values


def test_every_recorded_error_class_has_a_named_test():
    """A roll call, so a sixth error cannot be added without a test.

    ⚠ This asserts the five classes are *named here*, not that the checker
    is correct. It exists because the fourth error was found only after the
    third had been 'fixed'.
    """
    classes = {
        "citation markers, bracketed": test_arm1_answers_no_longer_fail_on_citation_markers,
        "citation markers, in prose": test_the_unbracketed_citations_of_fin_002_are_excluded,
        "BM25 relevance scores": test_the_relevance_scores_fin_002_copied_are_not_figures,
        "a span of years": test_the_year_span_in_fin_003_attributes_nothing,
        "false negative, the colon": test_fin_003_is_still_caught_dropping_its_reservation,
    }
    assert len(classes) == 5
    assert all(callable(fn) for fn in classes.values())

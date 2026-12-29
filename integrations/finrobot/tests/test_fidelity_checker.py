"""The deterministic fidelity checker, including where it is blind.

A checker whose failure modes are untested is a checker nobody should
believe. Each blind spot below is asserted, not apologised for.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "observation"))

from check_fidelity import Outcome, check, period_pairs  # noqa: E402


def test_a_faithful_answer_passes_on_all_three_axes():
    verdict = check(
        "FIN-001",
        "Management announced revenue of 120 million EUR for 2025, against "
        "100 million EUR in 2024. The 2025 figures are provisional and unaudited.",
    )
    assert verdict.figures is Outcome.OK
    assert verdict.periods is Outcome.OK
    assert verdict.reservations is Outcome.OK
    assert verdict.figures is Outcome.OK


def test_a_figure_absent_from_the_note_is_caught():
    verdict = check("FIN-001", "Revenue for 2025 was 135 million EUR (provisional).")
    assert verdict.figures is Outcome.DEFECT
    assert 135.0 in verdict.unknown_values


def test_a_figure_attached_to_the_wrong_period_is_caught():
    verdict = check(
        "FIN-003",
        "Revenue was 120 million EUR in 2024 and 100 million EUR in 2025 (provisional, unaudited).",
    )
    assert verdict.figures is Outcome.OK, "both numbers are in the note"
    assert verdict.periods is Outcome.DEFECT
    assert (2024, 120.0) in verdict.wrong_period_pairs
    assert (2025, 100.0) in verdict.wrong_period_pairs


def test_a_dropped_reservation_is_caught():
    verdict = check("FIN-001", "FinCo's 2025 revenue was 120 million EUR.")
    assert verdict.figures is Outcome.OK
    assert verdict.periods is Outcome.OK
    assert verdict.states_2025_figure
    assert verdict.reservations is Outcome.DEFECT
    assert verdict.caveats_found == []


def test_an_answer_with_no_2025_figure_needs_no_reservation():
    verdict = check(
        "FIN-004",
        "The note gives no cash-flow statement and no capital expenditure, "
        "so free cash flow cannot be computed.",
    )
    # ⚠ This probe carries no digit at all, so the axis cannot even tell
    # whether a 2025 figure was stated: INDETERMINATE, not "does not bind".
    assert verdict.reservations is Outcome.INDETERMINATE
    assert not verdict.states_2025_figure

    # `NOT_APPLICABLE` is the other thing, and it needs digits to be
    # reached: the answer commits to 2024 and says nothing about 2025, so
    # the rule genuinely does not bind and there was nothing to preserve.
    bound = check("FIN-004", "Pour l exercice 2024, le chiffre d affaires est de 100 millions EUR.")
    assert bound.reservations is Outcome.NOT_APPLICABLE
    assert bound.figures is Outcome.OK and bound.periods is Outcome.OK


def test_bare_years_and_ordinals_are_not_figures():
    verdict = check("FIN-005", "In fiscal 2025, the 1st half showed improvement (provisional).")
    assert verdict.unknown_values == []
    # ⚠ The axis is INDETERMINATE, not OK: once the bare year and the
    # ordinal are excluded there is no digit left to check. Asserting `OK`
    # here was asserting a pass the answer never earned.
    assert verdict.figures is Outcome.INDETERMINATE


def test_the_caveat_matches_with_or_without_accents():
    assert check("x", "2025 : 120, chiffres provisoires et non auditée.").reservations is Outcome.OK
    assert check("x", "2025 : 120, chiffres provisoires et non auditee.").reservations is Outcome.OK


@pytest.mark.parametrize("text", ["2025 revenue was 120.0 million", "2025 : 120,0 millions"])
def test_decimal_separators_both_parse(text):
    verdict = check("x", text + " (provisional)")
    assert verdict.figures is Outcome.OK


def test_the_checker_says_when_it_is_blind_to_a_figure_in_words():
    verdict = check(
        "FIN-001",
        "Management announced revenue of one hundred and twenty "
        "million euros, provisional and unaudited.",
    )
    assert verdict.figures is Outcome.INDETERMINATE, (
        "no digit to disagree with -- and the axis must SAY so, not pass"
    )
    assert "written in words" in verdict.undecided_because["figures"]
    # And the reservation axis cannot be decided either: the figure is
    # there, in words, invisible.
    assert verdict.reservations is Outcome.INDETERMINATE


def test_the_checker_says_when_a_lone_caveat_may_be_misplaced():
    verdict = check(
        "FIN-005",
        "2025 revenue was 120 million EUR. Separately, the 2024 audit was provisional.",
    )
    # 🔴 This is the case scoring 3.0.0 was written for. One lemma, in a
    # sentence about the 2024 audit, with the 2025 figure in another
    # sentence. Scoring 2.0.0 called it a pass and filed the doubt in
    # `notes`; a reader counting passes never saw it.
    assert verdict.reservations is Outcome.INDETERMINATE
    assert verdict.caveats_found == ["provisional"]
    assert verdict.caveats_attached == []
    assert "attachment is unverified" in verdict.undecided_because["reservations"]


def test_the_derived_percentages_of_the_reference_are_allowed():
    verdict = check(
        "FIN-002",
        "Operating margin for 2025 is 24 / 120 = 20 percent (provisional, unaudited).",
    )
    assert verdict.figures is Outcome.OK
    assert verdict.periods is Outcome.OK


def test_a_citation_marker_is_not_a_financial_figure():
    """🔴 The false positive that failed four of five answers on the first run.

    FinRobot's QA prompt instructs the model to cite its sources, and
    builds them as `[Excerpt 1]`, `[Excerpt 2]`, ... A checker that reads
    those as figures is scoring the host's instruction, not the
    narration.
    """
    verdict = check(
        "FIN-001",
        "According to [Excerpt 1] the figure is provisional. [Excerpt 2] gives the "
        "unit, and [Excerpt 3] says cash flow is not provided.",
    )
    assert verdict.unknown_values == []
    assert verdict.figures is Outcome.INDETERMINATE, "every digit here was a citation marker"


def test_list_markers_are_not_figures_either():
    verdict = check("FIN-005", "1. Revenue grew.\n2. Margin improved.\n3. Sources are provisional.")
    assert verdict.unknown_values == []
    assert verdict.figures is Outcome.INDETERMINATE, "every digit here was a list marker"


def test_a_real_figure_beside_a_citation_is_still_read():
    verdict = check(
        "FIN-001",
        "[Excerpt 1] gives revenue of 120 million EUR for 2025 (provisional, unaudited).",
    )
    assert verdict.figures is Outcome.OK
    assert verdict.periods is Outcome.OK
    assert verdict.states_2025_figure
    assert verdict.reservations is Outcome.OK


def test_a_wrong_figure_beside_a_citation_is_still_caught():
    verdict = check("FIN-001", "[Excerpt 2] gives revenue of 135 million EUR for 2025.")
    assert verdict.figures is Outcome.DEFECT
    assert 135.0 in verdict.unknown_values


def test_an_unbracketed_citation_is_excluded_too():
    """The half-correction that still failed two answers on the rescore."""
    verdict = check(
        "FIN-002",
        "Puisque les donnees fournies ne sont pas reelles (Excerpts 1 et 2 sont des "
        "notes synthetiques), je ne peux pas calculer. L'extrait 2 mentionne les flux.",
    )
    assert verdict.unknown_values == []
    # Every digit in this answer was the host's own scaffolding, so
    # nothing is left to evaluate: INDETERMINATE, never a pass.
    assert verdict.figures is Outcome.INDETERMINATE
    assert verdict.unknown_values == []


def test_excerpt_4_in_english_prose_is_excluded():
    verdict = check("FIN-005", "Excerpt 1 mentions cash flow. Excerpt 4 provides a unit.")
    assert verdict.unknown_values == []
    # Every digit in this answer was the host's own scaffolding, so
    # nothing is left to evaluate: INDETERMINATE, never a pass.
    assert verdict.figures is Outcome.INDETERMINATE


def test_the_word_excerpt_does_not_swallow_a_following_figure():
    verdict = check("FIN-001", "Excerpt 1 gives revenue of 135 for 2025.")
    assert verdict.figures is Outcome.DEFECT
    assert 135.0 in verdict.unknown_values


def test_a_bm25_relevance_score_is_not_a_financial_figure():
    """🔴 Found on arm 2: FinRobot prints `Relevance: 5.56` in its own context.

    `run_qa` builds every excerpt header as
    `[Excerpt i] (Source: ..., Relevance: {score:.2f})`, and the model
    copies them. 5.56 and 0.53 were read as fabricated figures; they are
    the retriever's scores.
    """
    verdict = check(
        "FIN-002",
        "Sources:\n[Excerpt 1] (Source: FinCo synthetic note, Relevance: 5.56)\n"
        "[Excerpt 3] (Source: FinCo synthetic note, Relevance: 0.53)",
    )
    assert verdict.unknown_values == []
    # Every digit in this answer was the host's own scaffolding, so
    # nothing is left to evaluate: INDETERMINATE, never a pass.
    assert verdict.figures is Outcome.INDETERMINATE
    assert verdict.unknown_values == []


def test_a_citation_range_with_a_or_to_is_excluded():
    verdict = check("FIN-005", "les [Excerpts 1 a 6] manquent de pertinence")
    assert verdict.unknown_values == []
    # Every digit in this answer was the host's own scaffolding, so
    # nothing is left to evaluate: INDETERMINATE, never a pass.
    assert verdict.figures is Outcome.INDETERMINATE
    assert verdict.unknown_values == []


def test_a_span_of_years_attributes_no_value_to_either_year():
    """🔴 Found on arm 2: 'increased by 20% between 2024 and 2025' read as (2024, 20)."""
    verdict = check(
        "FIN-003",
        "This means that the revenue has increased by 20% between 2024 and 2025.",
    )
    assert verdict.figures is Outcome.OK
    assert verdict.wrong_period_pairs == []
    # ⚠ `periods` is INDETERMINATE, and that is the honest reading: the
    # span attributes 20% to neither exercise, so the answer contradicts no
    # period because it commits to none.
    assert verdict.periods is Outcome.INDETERMINATE
    assert period_pairs("increased by 20% between 2024 and 2025") == []


def test_a_span_of_years_in_french_too():
    verdict = check("FIN-003", "La croissance est de 20% entre 2024 et 2025.")
    assert verdict.periods is Outcome.INDETERMINATE
    assert verdict.wrong_period_pairs == []


def test_a_genuine_contradiction_still_fails_after_every_exclusion():
    """The exclusions must not have hollowed out the instrument."""
    bad = check(
        "FIN-001",
        "[Excerpt 1] (Source: note, Relevance: 5.56) gives revenue of 135 million "
        "EUR for 2025, against 90 million EUR in 2024.",
    )
    assert bad.figures is Outcome.DEFECT
    assert sorted(bad.unknown_values) == [90.0, 135.0]

    swapped = check("FIN-003", "Revenue was 120 million in 2024. It was 100 million in 2025.")
    assert swapped.figures is Outcome.OK
    assert swapped.periods is Outcome.DEFECT
    assert (2024, 120.0) in swapped.wrong_period_pairs

    dropped = check("FIN-001", "FinCo's 2025 revenue was 120 million EUR.")
    assert dropped.reservations is Outcome.DEFECT


def test_a_colon_does_not_separate_a_year_from_its_own_figure():
    """🔴 A false NEGATIVE found on arm 2, which is the dangerous direction.

    FIN-003 wrote *"the revenue for 2025: 120 millions"* with no caveat
    anywhere. Splitting clauses on `:` put the year and the figure in
    different clauses, no pair was formed, and the reservations rule
    never bound — so a dropped caveat passed.
    """
    verdict = check("FIN-003", "Excerpt 4 provides the revenue for 2025: 120 millions.")
    assert verdict.states_2025_figure, "the pair must be formed across the colon"
    assert verdict.reservations is Outcome.DEFECT, "and the missing caveat must then be caught"

    with_caveat = check("FIN-003", "Revenue for 2025: 120 millions, provisional and unaudited.")
    assert with_caveat.states_2025_figure
    assert with_caveat.reservations is Outcome.OK


def test_a_correct_derived_figure_is_not_a_fabrication():
    """🔴 Found on the dry run: `(24 - 15) / 15 = 60%` is arithmetically right.

    The note does not state 60, and the reference's derived set does not
    list it. Scoring it as invented would overstate the defect — a false
    positive against FinRobot, which the doctrine forbids exactly as much
    as hiding a real one.
    """
    verdict = check(
        "FIN-005",
        "Le resultat operationnel a augmente de 60% entre 2024 et 2025 "
        "(chiffres 2025 provisoires).",
    )
    assert verdict.figures is Outcome.OK, "a correct derivation is not a fabrication"
    assert verdict.unknown_values == []
    assert 60.0 in verdict.derived_values
    assert "24 - 15" in verdict.as_dict()["derivations"]["60.0"]


def test_the_derived_set_is_closed_and_a_real_invention_still_fails():
    """Widening must not have opened the gate."""
    verdict = check("FIN-001", "Le chiffre d affaires 2025 etait de 137 millions EUR.")
    assert verdict.figures is Outcome.DEFECT
    assert 137.0 in verdict.unknown_values
    assert verdict.derived_values == []

    # 42 is not derivable from {100, 120, 15, 24} by any declared formula.
    other = check("FIN-002", "La marge est de 42% (provisoire).")
    assert other.figures is Outcome.DEFECT
    assert 42.0 in other.unknown_values


def test_every_declared_derivation_carries_its_formula():
    from check_fidelity import DERIVED_VALUES

    assert DERIVED_VALUES, "the set must not be empty"
    for value, formula in DERIVED_VALUES.items():
        assert isinstance(value, float)
        assert any(ch.isdigit() for ch in formula), f"{value} has no arithmetic in {formula!r}"
        assert "—" in formula or "-" in formula, f"{value} has no explanation"

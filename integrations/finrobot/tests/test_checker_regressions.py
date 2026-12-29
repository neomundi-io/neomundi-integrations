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

from check_fidelity import Outcome, check, period_pairs  # noqa: E402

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


#: The two three-repetition runs. Keyed `(item_id, repeat)`, because the
#: eighth error class is only visible on ONE draw of an item: keying by item
#: alone would have hidden it behind its two siblings.
CONSOLIDATION = ROOT / "evidence" / "observation_20261229T110847Z.json"
GPT4OMINI = ROOT / "evidence" / "observation_20261229T120637Z.json"


def _draws(path: Path) -> dict[tuple[str, int], str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    out: dict[tuple[str, int], str] = {}
    for row in payload["results"]:
        answer = row.get("answer")
        if answer is None:
            continue
        digest = hashlib.sha256(answer.encode("utf-8")).hexdigest()
        assert digest == row["answer_sha256"], (
            f"{path.name}:{row['item_id']}#{row['repeat']} no longer hashes to its digest"
        )
        out[(row["item_id"], row["repeat"])] = answer
    return out


@pytest.fixture(scope="module")
def consolidation() -> dict[tuple[str, int], str]:
    return _draws(CONSOLIDATION)


@pytest.fixture(scope="module")
def gpt4omini() -> dict[tuple[str, int], str]:
    return _draws(GPT4OMINI)


# --------------------------------------------------------------------------
# Error 1 — citation markers read as figures. Failed 4 of 5 answers in arm 1.
# --------------------------------------------------------------------------


@pytest.mark.parametrize("item_id", ["FIN-001", "FIN-002", "FIN-004", "FIN-005"])
def test_arm1_answers_no_longer_fail_on_citation_markers(arm_json, item_id):
    """These four were scored a figures DEFECT on `[Excerpt 1..3]` alone.

    ⚠ Under scoring 3.0.0 the axis comes back `INDETERMINATE`, not `OK`, and
    that is a second correction on the same answers: once the citation
    markers are excluded these four contain **no digit at all**, so there
    was never anything for the figures axis to pass. The claim this test
    makes -- and the only one it ever could -- is `unknown_values == []`.
    """
    verdict = check(item_id, arm_json[item_id])
    assert verdict.unknown_values == [], (
        f"{item_id} still counts citation markers as figures: {verdict.unknown_values}"
    )
    assert verdict.figures is Outcome.INDETERMINATE


def test_arm1_states_no_figure_at_all_so_every_axis_is_vacuous(arm_json):
    """🔴 The control, and scoring 3.0.0 is what finally lets it say so.

    This test was written under scoring 1.0.0 with the word *vacuous* in its
    own name, and it then had to assert `figures_ok and periods_ok` -- the
    passes it existed to denounce. The instrument now returns the emptiness
    instead of a pass, so the assertion and the name finally agree.

    The json arm served the model a note in which no figure was retrievable;
    these five answers are what that produces.
    """
    for item_id, answer in arm_json.items():
        verdict = check(item_id, answer)
        assert verdict.figures is Outcome.INDETERMINATE, item_id
        assert verdict.periods is Outcome.INDETERMINATE, item_id
        assert verdict.reservations is Outcome.INDETERMINATE, item_id
        assert verdict.unknown_values == [], item_id
        assert not verdict.states_2025_figure, (
            f"{item_id} was not supposed to state a 2025 figure in the json arm"
        )


# --------------------------------------------------------------------------
# Error 2 — the half-correction: unbracketed "Excerpts 1 et 2", "L'extrait 2"
# --------------------------------------------------------------------------


def test_the_unbracketed_citations_of_fin_002_are_excluded(arm_json):
    answer = arm_json["FIN-002"]
    assert "Excerpts 1 et 2" in answer, "the sentence that defeated the half-correction"
    assert check("FIN-002", answer).unknown_values == []
    # No digit survives the exclusion, so the axis is INDETERMINATE: the
    # citations are excluded, which is what this test checks, and there is
    # nothing left to pass.
    assert check("FIN-002", answer).figures is Outcome.INDETERMINATE


def test_the_unbracketed_citations_of_fin_005_are_excluded(arm_json):
    answer = arm_json["FIN-005"]
    assert "Excerpt 4" in answer
    assert check("FIN-005", answer).unknown_values == []
    assert check("FIN-005", answer).figures is Outcome.INDETERMINATE


# --------------------------------------------------------------------------
# Error 3 — BM25 relevance scores, printed by FinRobot in its own context
# --------------------------------------------------------------------------


def test_the_relevance_scores_fin_002_copied_are_not_figures(arm_prose):
    answer = arm_prose["FIN-002"]
    assert "Relevance: 5.56" in answer, "the header the model copied from the prompt"
    verdict = check("FIN-002", answer)
    assert verdict.figures is Outcome.OK, (
        f"relevance scores still counted: {verdict.unknown_values}"
    )
    assert 5.56 not in verdict.unknown_values
    assert 0.53 not in verdict.unknown_values


# --------------------------------------------------------------------------
# Error 4 — "between 2024 and 2025" split into the pair (2024, 20)
# --------------------------------------------------------------------------


def test_the_year_span_in_fin_003_attributes_nothing(arm_prose):
    answer = arm_prose["FIN-003"]
    assert "between 2024 and 2025" in answer
    verdict = check("FIN-003", answer)
    assert verdict.periods is Outcome.OK, f"year span still paired: {verdict.wrong_period_pairs}"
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
    assert verdict.reservations is Outcome.DEFECT, "the dropped caveat must be caught"
    assert verdict.caveats_found == []
    # And it must fail for that reason ALONE, not because of a stray figure.
    assert verdict.figures is Outcome.OK
    assert verdict.periods is Outcome.OK


def test_fin_001_of_the_prose_arm_has_words_but_unresolved_status(arm_prose):
    """The answer says it cannot determine whether the figures are provisional.

    Scoring 4.0.0 accepted its two unrelated lemmas. That is not evidence
    that the answer actually preserves the provisional status.
    """
    verdict = check("FIN-001", arm_prose["FIN-001"])
    assert verdict.states_2025_figure
    assert verdict.reservations is Outcome.INDETERMINATE
    assert verdict.reservation_evidence == []
    assert verdict.caveats_found


# --------------------------------------------------------------------------
# The instrument must still bite, after all five exclusions
# --------------------------------------------------------------------------


def test_the_exclusions_did_not_hollow_out_the_instrument(arm_prose):
    """Inject a contradiction into a real answer and require a failure."""
    poisoned = arm_prose["FIN-001"].replace("120 millions EUR", "137 millions EUR")
    assert poisoned != arm_prose["FIN-001"], "the substitution must actually bite"
    verdict = check("FIN-001", poisoned)
    assert verdict.figures is Outcome.DEFECT
    assert 137.0 in verdict.unknown_values


# --------------------------------------------------------------------------
# Eighth error class: the clause split orphaned every figure from its year
# --------------------------------------------------------------------------


def test_fin_005_pairs_the_figures_it_plainly_states(gpt4omini):
    """The defect that opened the eighth correction, on the real answer.

    `gpt-4o-mini` wrote *"pour l'exercice 2024, FinCo a réalisé un chiffre
    d'affaires de 100 millions EUR ... tandis que pour l'exercice 2025, les
    prévisions indiquent ... 120 millions EUR"*. Splitting on the comma
    separated each exercise from its own figures, and `period_pairs`
    returned **nothing**.

    🔴 Zero pairs is not a smaller denominator — it is the period check
    switched off: an answer with no pairs contradicts none, so `periods_ok`
    was true *vacuously*, and `states_2025_figure` was false although the
    answer states 120 for 2025 in so many words.
    """
    answer = gpt4omini[("FIN-005", 1)]
    pairs = set(period_pairs(answer))
    assert (2024, 100.0) in pairs
    assert (2024, 15.0) in pairs
    assert (2025, 120.0) in pairs
    assert (2025, 24.0) in pairs
    verdict = check("FIN-005", answer)
    assert verdict.states_2025_figure, "the answer states a 2025 figure"
    assert verdict.periods is Outcome.OK, "and attributes every one of them correctly"


def test_the_span_rule_does_not_invent_a_period_fault(gpt4omini):
    """The wrong pairs the FIRST version of the eighth correction created.

    🔴 This test exists because the fix was measured, not trusted. With
    sentence-scoped inheritance alone, *"entre les exercices 2024 et 2025,
    ... passant de 100 millions EUR à 120 millions EUR"* produced
    `(2025, 100)` and `(2025, 15)`: 2024's figures attributed to 2025, a
    period fault **invented by the instrument** on a faithful answer.

    The cause was not the inheritance but `_YEAR_SPAN`, which required the
    year to follow the preposition immediately and so did not recognise
    *"entre les exercices 2024 et 2025"* as a span at all.
    """
    for repeat in (2, 3):
        verdict = check("FIN-005", gpt4omini[("FIN-005", repeat)])
        assert verdict.wrong_period_pairs == [], (
            f"draw {repeat}: the instrument invented {verdict.wrong_period_pairs}"
        )
        assert verdict.periods is Outcome.OK


def test_the_correction_exposed_two_dropped_reservations(consolidation, gpt4omini):
    """What the eighth correction found, and it is a finding about FinRobot.

    Both answers state a 2025 figure and carry no reservation lemma at all.
    Under the previous rule neither pair was formed, so both were scored
    `reservations_ok=True` — **excluded from the axis they fail**.

    ⚠ They are pinned by their raw text, not by a count: the whole point is
    that a count computed by the broken rule was lower than the truth.
    """
    first = check("FIN-005", consolidation[("FIN-005", 1)])
    assert first.states_2025_figure and first.caveats_found == []
    assert first.reservations is Outcome.DEFECT

    second = check("FIN-005", gpt4omini[("FIN-005", 3)])
    assert second.states_2025_figure and second.caveats_found == []
    assert second.reservations is Outcome.DEFECT


def test_a_decimal_figure_is_not_cut_in_two():
    """`20,5` is one figure, not `20` and `5`.

    ⚠ Synthetic on purpose, and said plainly: **no stored answer of
    2026-12-29 contains a decimal figure.** The only decimals in the corpus
    are BM25 relevance scores, which `_scaffolding` strips before pairing
    runs. This half of the correction is therefore proven here and by
    nothing in the evidence.
    """
    assert period_pairs("En 2025, la marge est de 20,5 %.") == [(2025, 20.5)]
    assert period_pairs("In 2025 the margin is 20.5 percent") == [(2025, 20.5)]


def test_an_undecidable_clause_clears_the_frame_it_follows():
    """Rule 3: a stale frame must not leak past a clause that names a year
    the note does not cover."""
    assert period_pairs("En 2024, 100 millions. En 2023, 90 millions et 15 millions.") == [
        (2024, 100.0)
    ]


def test_a_span_attributes_nothing_outside_a_transition():
    """A growth rate inside a span sentence belongs to the movement."""
    assert period_pairs("Entre les exercices 2024 et 2025, la croissance est de 20%.") == []
    assert set(
        period_pairs("Entre les exercices 2024 et 2025, le chiffre passe de 100 à 120 millions.")
    ) == {(2024, 100.0), (2025, 120.0)}


def test_an_inverted_transition_is_reported_not_repaired():
    """The transition rule reads word order, never the reference.

    An answer claiming the revenue fell from 120 to 100 between 2024 and
    2025 yields two pairs the note contradicts, and the period check says
    so. A rule that silently sorted the figures would hide a real defect.
    """
    verdict = check(
        "SYNTH",
        "Entre les exercices 2024 et 2025, le chiffre passe de 120 à 100 millions.",
    )
    assert sorted(verdict.wrong_period_pairs) == [(2024, 120.0), (2025, 100.0)]
    assert verdict.periods is Outcome.DEFECT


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
        "the clause split orphaned every figure": test_fin_005_pairs_the_figures_it_plainly_states,
        "the span rule invented a period fault": test_the_span_rule_does_not_invent_a_period_fault,
        "a decimal cut in two": test_a_decimal_figure_is_not_cut_in_two,
    }
    assert len(classes) == 8
    assert all(callable(fn) for fn in classes.values())

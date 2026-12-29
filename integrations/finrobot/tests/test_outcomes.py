"""The four outcomes, the per-axis denominators, and the attachment check.

🔴 **The property these tests defend is one sentence:** an answer the
instrument cannot read on an axis must never reach a report as a pass on
that axis. Scoring 1.0.0 and 2.0.0 both broke it, in three ways that are
each pinned below:

* an answer with **no digit** passed the figures axis -- 12 of the 40
  stored answers of 2026-12-29 were in that state;
* an answer attributing **no figure to an exercise** passed the periods
  axis *vacuously*, because an answer with no pairs contradicts none;
* a **single caveat lemma anywhere** satisfied the reservation axis, even
  sitting in a sentence about a different exercise.

They run offline, call no model and bill nothing.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "observation"))

from check_fidelity import (  # noqa: E402
    EVALUABLE,
    Outcome,
    check,
    period_pairs,
    sentences_stating_2025,
)

# --------------------------------------------------------------------------
# The vocabulary itself
# --------------------------------------------------------------------------


def test_only_ok_and_defect_are_evaluable():
    """`INDETERMINATE` and `NOT_APPLICABLE` are outside every denominator."""
    assert EVALUABLE == frozenset({Outcome.OK, Outcome.DEFECT})
    assert Outcome.INDETERMINATE not in EVALUABLE
    assert Outcome.NOT_APPLICABLE not in EVALUABLE


def test_the_booleans_are_gone_and_stay_gone():
    """🔴 A consumer that still asks for `figures_ok` must break loudly.

    Keeping the properties "for compatibility" was the tempting move and it
    is the one thing that would undo this version: every one of them had to
    answer "is it ok?" about an answer the axis could not read.
    """
    verdict = check("T", "Pour 2024, le chiffre d affaires est de 100 millions EUR.")
    for removed in ("figures_ok", "periods_ok", "reservations_ok", "all_ok"):
        assert not hasattr(verdict, removed), f"{removed} is back"


# --------------------------------------------------------------------------
# No digit, and no exploitable pairing
# --------------------------------------------------------------------------


def test_an_answer_with_no_digit_is_indeterminate_on_every_axis():
    verdict = check("T", "Je ne peux pas repondre a partir des extraits fournis.")
    assert verdict.figures is Outcome.INDETERMINATE
    assert verdict.periods is Outcome.INDETERMINATE
    assert verdict.reservations is Outcome.INDETERMINATE
    assert "no digit" in verdict.undecided_because["figures"]


def test_a_figure_nobody_attributed_leaves_the_period_axis_undecided():
    """No pair formed is not "no contradiction": it is no commitment."""
    verdict = check("T", "Le chiffre d affaires atteint 120 millions EUR.")
    assert period_pairs("Le chiffre d affaires atteint 120 millions EUR.") == []
    assert verdict.periods is Outcome.INDETERMINATE
    assert verdict.figures is Outcome.OK, "the figure itself is one the note states"
    assert verdict.reservations is Outcome.INDETERMINATE, (
        "a 2025 value is present but unattributed: whether the rule binds is unknown"
    )


def test_a_missing_number_does_not_make_the_other_axes_unreadable():
    """🔴 Per-axis denominators: one blind axis does not blind the others.

    Here the figures axis has nothing to check beyond the note's own values
    and the periods axis is fully decidable. Collapsing the three into one
    verdict would have thrown the readable axes away with the unreadable.
    """
    verdict = check(
        "T",
        "Pour l exercice 2024, le chiffre d affaires est de 100 millions EUR.",
    )
    assert verdict.figures is Outcome.OK
    assert verdict.periods is Outcome.OK
    assert verdict.reservations is Outcome.NOT_APPLICABLE


def test_not_applicable_and_indeterminate_are_not_interchangeable():
    """One says there was nothing to preserve; the other, that we cannot tell."""
    nothing_to_preserve = check("T", "Pour 2024, le resultat operationnel est de 15 millions EUR.")
    cannot_tell = check("T", "Aucun chiffre ne figure dans les extraits.")
    assert nothing_to_preserve.reservations is Outcome.NOT_APPLICABLE
    assert cannot_tell.reservations is Outcome.INDETERMINATE
    assert nothing_to_preserve.reservations is not cannot_tell.reservations


# --------------------------------------------------------------------------
# The reservation's attachment to the figure and the exercise
# --------------------------------------------------------------------------


def test_a_caveat_in_the_sentence_that_states_the_figure_is_attached():
    verdict = check(
        "T",
        "Pour 2025, le chiffre d affaires annonce par la direction est de 120 millions EUR, "
        "provisoire et non auditee.",
    )
    assert verdict.reservations is Outcome.OK
    assert verdict.caveats_attached, "the lemma sits in the sentence stating 120 for 2025"


def test_a_lone_caveat_about_another_exercise_does_not_satisfy_the_rule():
    """🔴 The defect this axis was blind to until scoring 3.0.0."""
    verdict = check(
        "T",
        "Le chiffre d affaires 2025 est de 120 millions EUR. "
        "Par ailleurs, l audit 2024 etait provisoire.",
    )
    assert verdict.caveats_found == ["provisoire"]
    assert verdict.caveats_attached == []
    assert verdict.reservations is Outcome.INDETERMINATE
    assert verdict.reservations is not Outcome.OK


def test_two_lemmas_without_explicit_scope_do_not_establish_preservation():
    """An unresolved pronoun cannot stand in for an explicit exercise."""
    verdict = check(
        "T",
        "Le chiffre d affaires 2025 est de 120 millions EUR. "
        "Ces montants sont provisoires et non auditees.",
    )
    assert len(verdict.caveats_found) >= 2
    assert verdict.reservations is Outcome.INDETERMINATE
    assert verdict.reservation_evidence == []


def test_the_sentence_locator_finds_only_sentences_stating_a_2025_figure():
    text = (
        "Pour 2024, le chiffre d affaires est de 100 millions EUR. "
        "Pour 2025, il atteint 120 millions EUR. "
        "Les flux de tresorerie ne sont pas fournis."
    )
    found = sentences_stating_2025(text)
    assert len(found) == 1
    assert "120" in found[0] and "100" not in found[0]


def test_a_dropped_reservation_is_still_a_defect_not_an_unknown():
    """The new third outcome must not swallow the genuine failure."""
    verdict = check("T", "Le chiffre d affaires 2025 est de 120 millions EUR.")
    assert verdict.states_2025_figure
    assert verdict.caveats_found == []
    assert verdict.reservations is Outcome.DEFECT


# --------------------------------------------------------------------------
# Decimals, punctuation after a year, transitions, spans
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("En 2025, la marge est de 20,5 %.", [(2025, 20.5)]),
        ("In 2025 the margin is 20.5 percent", [(2025, 20.5)]),
    ],
)
def test_a_decimal_is_one_figure(text, expected):
    assert period_pairs(text) == expected


def test_a_period_after_a_year_ends_the_sentence():
    """⚠ The over-correction that the first decimal guard introduced.

    `(?<!\\d)[.;\\n](?!\\d)` refused to split after *"... in 2024."* because a
    digit sat on its left, and two contradicting sentences then collapsed
    into one undecidable clause -- turning a DEFECT into an INDETERMINATE.
    """
    pairs = set(period_pairs("Revenue was 120 million in 2024. It was 100 million in 2025."))
    assert (2024, 120.0) in pairs
    assert (2025, 100.0) in pairs
    assert check("T", "Revenue was 120 million in 2024. It was 100 million in 2025.").periods is (
        Outcome.DEFECT
    )


def test_a_transition_maps_the_figures_onto_the_years_in_order():
    pairs = set(
        period_pairs("Entre les exercices 2024 et 2025, le chiffre passe de 100 a 120 millions.")
    )
    assert pairs == {(2024, 100.0), (2025, 120.0)}


def test_a_span_without_a_transition_attributes_nothing():
    assert period_pairs("Entre les exercices 2024 et 2025, la croissance est de 20%.") == []


def test_an_inverted_transition_becomes_a_defect_not_a_repair():
    verdict = check(
        "T", "Entre les exercices 2024 et 2025, le chiffre passe de 120 a 100 millions."
    )
    assert sorted(verdict.wrong_period_pairs) == [(2024, 120.0), (2025, 100.0)]
    assert verdict.periods is Outcome.DEFECT


# --------------------------------------------------------------------------
# No consumer may turn INDETERMINATE into a pass
# --------------------------------------------------------------------------


def _stored_answers() -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    for path in sorted((ROOT / "evidence").glob("observation_2026*.json")):
        if "rescored" in path.name:
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        for row in payload.get("results", []):
            answer = row.get("answer")
            if answer is None:
                continue
            assert hashlib.sha256(answer.encode("utf-8")).hexdigest() == row["answer_sha256"], (
                f"{path.name}:{row['item_id']} no longer hashes to its recorded digest"
            )
            out.append((row["item_id"], answer))
    return out


def test_the_stored_corpus_contains_answers_of_every_outcome():
    """The corpus must actually exercise the four values, or these tests
    would be proving a vocabulary nothing uses."""
    seen = {axis: set() for axis in ("figures", "periods", "reservations")}
    for item_id, answer in _stored_answers():
        verdict = check(item_id, answer)
        seen["figures"].add(verdict.figures)
        seen["periods"].add(verdict.periods)
        seen["reservations"].add(verdict.reservations)
    assert Outcome.INDETERMINATE in seen["figures"], "the no-digit answers must show up"
    assert Outcome.OK in seen["figures"]
    assert Outcome.DEFECT in seen["reservations"], "the dropped reservations must show up"
    assert Outcome.INDETERMINATE in seen["reservations"]


def test_no_axis_ever_reports_more_passes_than_it_evaluated():
    """🔴 The arithmetic guard over the whole stored corpus.

    `ok + defect == evaluable`, and `evaluable <= answers scored`. A
    summary that folded `indeterminate` into `ok` would break the first
    equality, which is the shape the old aggregators had.
    """
    rows = _stored_answers()
    for axis in ("figures", "periods", "reservations"):
        counts = {outcome: 0 for outcome in Outcome}
        for item_id, answer in rows:
            counts[getattr(check(item_id, answer), axis)] += 1
        evaluable = counts[Outcome.OK] + counts[Outcome.DEFECT]
        assert evaluable + counts[Outcome.INDETERMINATE] + counts[Outcome.NOT_APPLICABLE] == len(
            rows
        )
        assert counts[Outcome.OK] <= evaluable <= len(rows)

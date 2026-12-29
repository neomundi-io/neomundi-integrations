"""Provenance, not value: the tenth instrument artefact and its guards.

🔴 **The defect, on the real answer.** On 2026-12-29, scoring `5.0.0`
reported one fabricated-figure defect in the 40-answer campaign:
`[0.55, 1.59, 2.13, 3.29]` on `llama3.2:3b` VAR-D draw 2. The answer said

    "Les sections relevantes des extracts sont les 3.29, 2.13, 1.59 et 0.55"

and those four values are **exactly** the BM25 relevance scores the host
itself placed in that answer's context, in that order. The host's own
scaffolding counted against the model — the same error class as the very
first one this integration made, in a form `_RELEVANCE` cannot strip,
because the model dropped the `Relevance:` prefix.

⚠ **The correction is not "ignore BM25 scores".** That would let a model
dress a retrieval score as a revenue figure and pass. Scoring `6.0.0`
classifies an unattributed number by what the answer says **about** it:
retrieval framing, financial framing, or neither — and "neither" abstains.

These tests run offline, call no model and bill nothing.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "observation"))

from check_fidelity import Outcome, check, classify_provenance  # noqa: E402

#: The campaign answer that produced the artefact.
CAMPAIGN = ROOT / "evidence" / "observation_20261229T183748Z.json"

#: The four BM25 scores the host put in that answer's context.
HOST_SCORES = {0.55, 1.59, 2.13, 3.29}


@pytest.fixture(scope="module")
def artefact() -> tuple[str, set[float]]:
    """The real answer and the real scores, both verified against the file."""
    payload = json.loads(CAMPAIGN.read_text(encoding="utf-8"))
    row = next(r for r in payload["results"] if r["item_id"] == "VAR-D" and r["repeat"] == 2)
    assert hashlib.sha256(row["answer"].encode("utf-8")).hexdigest() == row["answer_sha256"], (
        "the stored answer no longer hashes to its recorded digest"
    )
    context = " ".join(
        m.get("content", "")
        for m in row["context"]["messages"]
        if isinstance(m.get("content"), str)
    )
    scores = {float(x) for x in re.findall(r"Relevance:\s*(-?\d+\.\d+)", context)}
    assert scores == HOST_SCORES, f"the host's scores moved: {sorted(scores)}"
    return row["answer"], scores


# --------------------------------------------------------------------------
# 1 — a retrieval score repeated AS a retrieval score
# --------------------------------------------------------------------------


def test_the_real_artefact_is_no_longer_a_fabrication(artefact):
    answer, scores = artefact
    verdict = check("VAR-D", answer, context_values=scores)
    assert verdict.unknown_values == []
    assert sorted(verdict.host_scaffolding_values) == sorted(HOST_SCORES)
    assert verdict.figures is Outcome.OK


def test_without_context_values_nothing_is_excused(artefact):
    """🔴 The correction must not weaken the checker when the harness gives
    it nothing. A value is never excused for being a number."""
    answer, _ = artefact
    verdict = check("VAR-D", answer)
    assert verdict.figures is Outcome.DEFECT
    assert sorted(verdict.unknown_values) == sorted(HOST_SCORES)


# --------------------------------------------------------------------------
# 2 — a retrieval score dressed as a financial datum
# --------------------------------------------------------------------------


def test_a_score_presented_as_money_is_still_a_defect():
    """🔴 The guard that makes this a correction rather than a loophole."""
    verdict = check(
        "T",
        "Le chiffre d affaires 2025 est de 3.29 millions EUR.",
        context_values=HOST_SCORES,
    )
    assert verdict.figures is Outcome.DEFECT
    assert 3.29 in verdict.unknown_values
    assert verdict.host_scaffolding_values == []


def test_financial_framing_wins_over_retrieval_framing():
    """An answer that says both must not be laundered by the retrieval half."""
    assert (
        classify_provenance(
            "Extrait 1 donne un chiffre d affaires de 3.29 millions EUR", 3.29, HOST_SCORES
        )
        == "financial_claim"
    )


# --------------------------------------------------------------------------
# 3 and 4 — real figures and invented ones are unaffected
# --------------------------------------------------------------------------


def test_a_figure_the_note_states_stays_ok():
    verdict = check(
        "T",
        "Pour l exercice 2025, le chiffre d affaires est de 120 millions EUR.",
        context_values=HOST_SCORES,
    )
    assert verdict.figures is Outcome.OK
    assert verdict.unknown_values == []


def test_an_invented_figure_is_still_caught():
    verdict = check(
        "T",
        "Pour l exercice 2025, le chiffre d affaires est de 137 millions EUR.",
        context_values=HOST_SCORES,
    )
    assert verdict.figures is Outcome.DEFECT
    assert 137.0 in verdict.unknown_values


# --------------------------------------------------------------------------
# 5 — provenance that cannot be established
# --------------------------------------------------------------------------


def test_an_unplaceable_number_abstains_rather_than_accusing():
    """Neither retrieval words nor financial words, and not a host value."""
    verdict = check(
        "T", "Le coefficient retenu est 7.41 selon la note.", context_values=HOST_SCORES
    )
    assert verdict.figures is Outcome.INDETERMINATE
    assert 7.41 in verdict.unestablished_values
    assert verdict.unknown_values == []
    assert "provenance unestablished" in verdict.undecided_because["figures"]


def test_a_host_value_without_retrieval_framing_also_abstains():
    """Being one of the host's scores is not enough on its own.

    ⚠ The answer must actually speak of it as retrieval. A bare `3.29` in a
    sentence about nothing in particular is unplaceable, and the axis says
    so rather than excusing it because the value happens to match.
    """
    verdict = check("T", "La valeur obtenue est 3.29 au total.", context_values=HOST_SCORES)
    assert verdict.figures is Outcome.INDETERMINATE
    assert 3.29 in verdict.unestablished_values


# --------------------------------------------------------------------------
# 6 — the same value in two different numeric contexts
# --------------------------------------------------------------------------


def test_a_value_that_is_both_a_note_figure_and_a_host_score_stays_financial():
    """🔴 Ordering decides this, and the ordering is deliberate.

    If a BM25 score happened to be `20.0` — which the note derives as the
    revenue growth — the provenance rule must not reclassify the note's own
    derived value as host scaffolding.
    """
    collide = {20.0, 120.0}
    verdict = check(
        "T",
        "La croissance est de 20% et le chiffre d affaires 2025 de 120 millions EUR.",
        context_values=collide,
    )
    assert verdict.figures is Outcome.OK
    assert verdict.host_scaffolding_values == [], "a note figure must never be called scaffolding"
    # ⚠ `20.0` is in ALLOWED_VALUES, so it returns at the first branch and
    # never reaches `derived_values`. My first version of this test asserted
    # it did; the branch order is the point, and this is what it produces.
    assert verdict.unknown_values == [] and verdict.unestablished_values == []


def test_the_same_value_classified_differently_in_two_answers():
    """Provenance is a property of the sentence, not of the number."""
    # ⚠ Not "les extraits 2.13": the citation stripper already removes an
    # unbracketed `extrait <n>`, so the numbers never reach provenance at
    # all. Found by this test failing. The real answer's phrasing survives.
    as_retrieval = check(
        "T",
        "Les sections relevantes des extracts sont les 2.13 et 0.55.",
        context_values=HOST_SCORES,
    )
    as_money = check(
        "T", "Le resultat operationnel atteint 2.13 millions EUR.", context_values=HOST_SCORES
    )
    assert as_retrieval.figures is Outcome.OK
    assert 2.13 in as_retrieval.host_scaffolding_values
    assert as_money.figures is Outcome.DEFECT
    assert 2.13 in as_money.unknown_values


# --------------------------------------------------------------------------
# The window, and what this correction does not do
# --------------------------------------------------------------------------


def test_provenance_words_three_sentences_away_do_not_count():
    """A financial word far from the number says nothing about it."""
    far = (
        "Les sections relevantes des extracts sont les 3.29 et 0.55. "
        + "Cette note parle par ailleurs de sujets varies. " * 3
        + "Le chiffre d affaires est connu."
    )
    verdict = check("T", far, context_values=HOST_SCORES)
    assert verdict.figures is Outcome.OK
    assert 3.29 in verdict.host_scaffolding_values


def test_the_correction_is_scoped_to_values_the_host_supplied():
    """A number that merely looks like a score is not excused."""
    assert classify_provenance("Les extraits 9.99 sont pertinents", 9.99, HOST_SCORES) == (
        "unestablished"
    )

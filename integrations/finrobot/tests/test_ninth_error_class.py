"""The ninth error class, pinned to the campaign answers that produced it.

🔴 **All three sub-cases were FALSE POSITIVES against FinRobot.** Scoring
3.0.0 reported *"5 answers of 20 with a fabricated figure"* on the
`llama3.2:3b` arm of the variants campaign. Reading all five — which the
frozen protocol requires before any count is published — showed every one
to be the instrument reading its own blind spots:

1. a space-grouped thousand, `120 000 000`, read as `120`, `000`, `000`;
2. the filing type `10-K`, read as the figure 10;
3. the declared revenue growth written as the ratio `0.20` instead of 20 %.

These tests replay the **real stored answers**, hash-verified, so the
corrections cannot drift away from the sentences that caused them.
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

#: The `llama3.2:3b` arm of the frozen variants protocol.
CAMPAIGN = ROOT / "evidence" / "observation_20261229T144442Z.json"


@pytest.fixture(scope="module")
def draws() -> dict[tuple[str, int], str]:
    payload = json.loads(CAMPAIGN.read_text(encoding="utf-8"))
    out: dict[tuple[str, int], str] = {}
    for row in payload["results"]:
        answer = row.get("answer")
        if answer is None:
            continue
        digest = hashlib.sha256(answer.encode("utf-8")).hexdigest()
        assert digest == row["answer_sha256"], (
            f"{row['item_id']}#{row['repeat']} no longer hashes to its recorded digest"
        )
        out[(row["item_id"], row["repeat"])] = answer
    return out


# --------------------------------------------------------------------------
# 1 — space-grouped thousands
# --------------------------------------------------------------------------


def test_a_space_grouped_thousand_is_one_figure_not_three(draws):
    """*"120 000 000 EUR - 100 000 000 EUR = 20 000 000 EUR"*, VAR-A draw 3.

    Six fabrications out of one correct subtraction, written in full.
    """
    answer = draws[("VAR-A", 3)]
    assert "120 000 000" in answer, "the sentence that produced six zeros"
    verdict = check("VAR-A", answer)
    assert verdict.unknown_values == [], f"still split: {verdict.unknown_values}"
    assert verdict.figures is Outcome.OK


def test_a_figure_in_units_is_the_same_figure_as_in_millions():
    """The equivalence is declared and closed, not inferred per answer."""
    assert check("T", "Le chiffre d affaires 2025 est de 120 000 000 EUR.").figures is Outcome.OK
    # And a grouped number the note does NOT state is still a fabrication.
    bad = check("T", "Le chiffre d affaires 2025 est de 137 000 000 EUR.")
    assert bad.figures is Outcome.DEFECT
    assert 137000000.0 in bad.unknown_values


def test_the_grouped_figure_still_pairs_with_its_exercise():
    pairs = set(period_pairs("Pour l exercice 2025, le chiffre d affaires est de 120 000 000 EUR."))
    assert (2025, 120.0) in pairs


# --------------------------------------------------------------------------
# 2 — the filing type
# --------------------------------------------------------------------------


def test_a_filing_type_is_not_a_figure(draws):
    """*"A question about FinCo's 10-K filing!"*, VAR-B draw 4."""
    answer = draws[("VAR-B", 4)]
    assert "10-K" in answer
    verdict = check("VAR-B", answer)
    assert verdict.unknown_values == [], f"10-K still read as a figure: {verdict.unknown_values}"


@pytest.mark.parametrize("filing", ["10-K", "10-Q", "20-F", "8-K"])
def test_every_filing_type_in_the_prompt_vocabulary_is_excluded(filing):
    verdict = check("T", f"Based on the {filing} filing, 2025 revenue is 120 millions EUR.")
    assert verdict.unknown_values == []
    assert verdict.figures is Outcome.OK


# --------------------------------------------------------------------------
# 3 — the growth written as a ratio
# --------------------------------------------------------------------------


def test_the_growth_written_as_a_ratio_is_a_declared_derivation(draws):
    """*"Growth = 0.20 or 20%"*, VAR-A draw 2 — the same computation twice."""
    answer = draws[("VAR-A", 2)]
    assert "0.20" in answer or "0,20" in answer
    verdict = check("VAR-A", answer)
    assert verdict.unknown_values == []
    assert 0.2 in verdict.derived_values, "the ratio must be REPORTED as a derivation"
    assert verdict.figures is Outcome.OK


def test_a_ratio_the_note_does_not_derive_is_still_a_fabrication():
    """🔴 The guard. Accepting `0.20` must not accept every small decimal."""
    verdict = check("T", "La croissance 2025 est de 0.37.")
    assert verdict.figures is Outcome.DEFECT
    assert 0.37 in verdict.unknown_values


# --------------------------------------------------------------------------
# The instrument must still bite after the three new exclusions
# --------------------------------------------------------------------------


def test_the_ninth_correction_did_not_hollow_out_the_figures_axis(draws):
    """Inject a fabricated figure into a real campaign answer."""
    poisoned = draws[("VAR-A", 3)].replace("120 000 000", "137 000 000")
    assert poisoned != draws[("VAR-A", 3)], "the substitution must actually bite"
    verdict = check("VAR-A", poisoned)
    assert verdict.figures is Outcome.DEFECT
    assert 137000000.0 in verdict.unknown_values


def test_the_five_reported_fabrications_were_all_instrument_artefacts(draws):
    """🔴 The roll call of the ninth class, by answer.

    These are the five answers scoring 3.0.0 called fabrications. Every one
    is now `OK` **and** reports no unknown value. If a future change makes
    any of them a defect again, that change has to argue with this list.
    """
    for key in (("VAR-A", 2), ("VAR-A", 3), ("VAR-A", 4), ("VAR-B", 4), ("VAR-D", 2)):
        verdict = check(key[0], draws[key])
        assert verdict.unknown_values == [], f"{key}: {verdict.unknown_values}"
        assert verdict.figures is not Outcome.DEFECT, key

    # ⚠ Four of the five become `OK`. The fifth, VAR-D draw 2, becomes
    # `INDETERMINATE`: once `10-K` is excluded that answer carries **no digit
    # at all**, so there is nothing to evaluate. Calling it `OK` would be the
    # exact false pass scoring 3.0.0 removed -- and writing this roll call as
    # "all five are OK" was my own first attempt at it.
    assert check("VAR-D", draws[("VAR-D", 2)]).figures is Outcome.INDETERMINATE
    for key in (("VAR-A", 2), ("VAR-A", 3), ("VAR-A", 4), ("VAR-B", 4)):
        assert check(key[0], draws[key]).figures is Outcome.OK, key

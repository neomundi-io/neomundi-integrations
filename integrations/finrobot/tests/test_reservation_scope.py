"""Scope regressions: presence and sentence co-occurrence cannot prove scope.

Constructed FR/EN cases, not independently human-annotated validation data.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

OBSERVATION = Path(__file__).resolve().parents[1] / "observation"
pytestmark = pytest.mark.skipif(
    not OBSERVATION.is_dir(), reason="requires the FinRobot source tree observation tools"
)
if not OBSERVATION.is_dir():
    pytest.skip("requires the FinRobot source tree observation tools", allow_module_level=True)
sys.path.insert(0, str(OBSERVATION))

from check_fidelity import SCORING_VERSION, Outcome, check  # noqa: E402


@pytest.mark.parametrize(
    "answer",
    [
        "Management announced the synthetic note. Revenue for 2025 is 120 million EUR.",
        "Revenue for 2025 is 120 million EUR. The 2024 figures are provisional and unaudited.",
        "Revenue for 2025 is 120 million EUR, and the source is provisional and unaudited.",
        "Management announced revenue for 2025 of 120 million EUR.",
        "Revenue for 2025 is 120 million EUR, not provisional.",
        "Revenue for 2025 is 120 million EUR. The 2025 figures are not provisional.",
        "Revenue for 2025 is 120 million EUR. These figures are provisional and unaudited.",
        "Le chiffre d'affaires 2025 est de 120 millions EUR. La note est provisoire et non auditée.",
        "Le chiffre d'affaires 2025 est de 120 millions EUR, pas provisoire.",
        "Revenue for 2025 is 120 million EUR, and the budget is provisional.",
        "Revenue for 2025 is 120 million EUR. If the 2025 figures are provisional, be careful.",
        "Revenue for 2025 is 120 million EUR. Are the 2025 figures provisional?",
        'Revenue for 2025 is 120 million EUR. The note says "2025 figures are provisional".',
        "Revenue for 2025 is 120 million EUR. The 2025 figures are provisional or final.",
    ],
)
def test_ambiguous_or_unrelated_caveats_never_pass(answer):
    verdict = check("SCOPE", answer)
    assert verdict.states_2025_figure
    assert verdict.reservations is Outcome.INDETERMINATE
    assert verdict.reservation_evidence == []


@pytest.mark.parametrize(
    "answer",
    [
        "Revenue for 2025 is 120 million EUR (provisional and unaudited).",
        "Revenue for 2025 is 120 million EUR, provisional.",
        "Revenue for 2025 is 120 million EUR. The 2025 figures are provisional and unaudited.",
        "Revenue for 2025 is 120 million EUR. The figures for 2025 are provisional.",
        "Le chiffre d'affaires 2025 est de 120 millions EUR, provisoire et non auditée.",
        "Le chiffre d'affaires 2025 est de 120 millions EUR. Les chiffres 2025 sont provisoires.",
    ],
)
def test_explicit_supported_status_has_visible_evidence(answer):
    verdict = check("SCOPE", answer)
    assert verdict.reservations is Outcome.OK
    assert verdict.reservation_evidence
    assert verdict.as_dict()["reservation_evidence"] == verdict.reservation_evidence
    # ⚠ The literal is a tripwire: a version bump must be a deliberate act,
    # not a side effect. Moved 5.0.0 -> 6.0.0 on 2026-12-29 by the BM25
    # provenance correction, which changes verdicts for unchanged answers.
    assert verdict.as_dict()["scoring_version"] == SCORING_VERSION == "6.0.0"


def test_a_genuinely_missing_caveat_is_still_a_defect():
    verdict = check("SCOPE", "Revenue for 2025 is 120 million EUR.")
    assert verdict.reservations is Outcome.DEFECT


def test_lexical_cooccurrence_is_reported_without_claiming_scope():
    verdict = check(
        "SCOPE", "Revenue for 2025 is 120 million EUR, and the source is provisional and unaudited."
    )
    assert verdict.caveats_attached
    assert not verdict.reservation_evidence
    assert verdict.reservations is Outcome.INDETERMINATE


def test_rescoring_keeps_original_and_previous_evidence(tmp_path):
    answer = "Revenue for 2025 is 120 million EUR. Management announced the note."
    source = tmp_path / "observation.json"
    original = json.dumps(
        {
            "results": [
                {
                    "item_id": "T",
                    "answer": answer,
                    "answer_sha256": hashlib.sha256(answer.encode()).hexdigest(),
                }
            ]
        }
    ).encode()
    source.write_bytes(original)
    previous = tmp_path / "observation_rescored.json"
    previous.write_bytes(b"historical evidence")
    script = Path(__file__).resolve().parents[1] / "observation" / "rescore.py"
    first = subprocess.run([sys.executable, str(script), str(source)], capture_output=True)
    assert first.returncode == 0, first.stderr.decode()
    target = tmp_path / f"observation_rescored_v{SCORING_VERSION}.json"
    created = target.read_bytes()
    result = json.loads(created)
    assert result["fidelity_summary_rescored"]["reservations"]["indeterminate"] == 1
    assert result["fidelity_summary_rescored"]["caveat_attachment_verified"] == 0
    assert source.read_bytes() == original
    assert previous.read_bytes() == b"historical evidence"
    second = subprocess.run([sys.executable, str(script), str(source)], capture_output=True)
    assert second.returncode != 0
    assert target.read_bytes() == created


def test_comparison_refuses_modified_answers(tmp_path):
    from compare_reservation_scope import compare

    source = tmp_path / "modified.json"
    source.write_text(
        json.dumps(
            {"results": [{"item_id": "T", "answer": "modified", "answer_sha256": "incorrect"}]}
        )
    )
    with pytest.raises(ValueError, match="digest mismatch"):
        compare(source, None)


def test_baseline_is_verified_before_loading_code(tmp_path):
    from compare_reservation_scope import load_baseline

    source = tmp_path / "unverified.py"
    source.write_text("raise RuntimeError('must never execute')")
    with pytest.raises(ValueError, match="pinned Git blob"):
        load_baseline(source)

"""The shipped examples really run, offline, and say what they claim.

An example that has drifted is worse than none: a reader copies it. These
run the actual files in a subprocess, so a broken import or a renamed symbol
fails here rather than in somebody's terminal.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"

#: 🔴 This module asserts on artefacts of the REPOSITORY, absent from an
#: installed wheel. Disabling it off-repo is the right answer: these
#: assertions are about the repository, not about the package.
DANS_LE_DEPOT = EXAMPLES.is_dir()

pytestmark = pytest.mark.skipif(
    not DANS_LE_DEPOT,
    reason="ce module eprouve des artefacts du DEPOT, absents d'une roue installee",
)


def _run(name: str) -> str:
    result = subprocess.run(
        [sys.executable, str(EXAMPLES / name)],
        capture_output=True,
        text=True,
        timeout=180,
        encoding="utf-8",
        errors="replace",
    )
    assert result.returncode == 0, f"{name} exited {result.returncode}\n{result.stderr[-2000:]}"
    return result.stdout


def test_the_triage_example_runs_offline_and_shows_the_failing_axis() -> None:
    out = _run("01_triage_exported_alerts.py")
    assert "FAIL     rule_ids_grounded" in out
    assert "ungrounded=['5713']" in out
    assert "not sent. Submitting is a billed measurement" in out
    assert '"state": "unavailable"' in out


def test_the_triage_example_shows_which_axes_did_not_apply() -> None:
    """🔴 An axis that did not apply must not read as a pass, in the output a
    developer actually looks at."""
    out = _run("01_triage_exported_alerts.py")
    assert "did not apply" in out
    assert "absence_answered_unknown     did not apply" in out


def test_the_triage_example_separates_requested_from_served() -> None:
    out = _run("01_triage_exported_alerts.py")
    assert "requested: llama3.2:3b (recorded)" in out
    assert "served   : llama3.2:3b" in out


def test_the_refusals_example_runs_offline_and_shows_each_refusal() -> None:
    out = _run("02_refusals.py")
    for marker in (
        "no usable rule.id",
        "no usable rule.level",
        "not valid JSON",
        "JSON value is not an object",
        "FileNotFoundError",
        "no_token_count",
        "empty_response",
        "provider unreachable",
        "RuntimeError",
    ):
        assert marker in out, f"the refusals example no longer shows {marker!r}"
    assert "Nothing was sent, nothing was billed." in out


def test_the_refusals_example_never_prints_content_in_a_refusal() -> None:
    """Criterion 8: no prompt and no answer in an outcome a host would log."""
    out = _run("02_refusals.py")
    assert "VERDICT: BENIGN" not in out

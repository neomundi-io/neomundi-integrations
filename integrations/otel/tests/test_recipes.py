"""The Fiddler, ValidMind and Credo AI recipes must run, and show what they claim.

All three are E1 offline: every backend is an HTTP stub on 127.0.0.1. These
tests read what the recipes print, the same way ``test_examples.py`` does.

⚠ ``validmind`` and ``pycredoai`` are not in any extra of this package -- both
are heavy, and nothing here depends on either -- so their recipe tests SKIP
unless the package is installed. CI does not install either: those recipes
are replayed by hand (each README names the command), and a skip is reported
as a skip, never as a pass.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def _run(name: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(EXAMPLES / name)],
        capture_output=True,
        text=True,
        timeout=300,
    )


def test_fiddler_recipe_shows_the_gap_then_closes_it():
    result = _run("03_fiddler_recipe.py")
    assert result.returncode == 0, result.stdout + result.stderr
    published, adapted = result.stdout.split("## ")[1:]

    # As published: everything Fiddler needs travels, except the span type.
    assert "status        : submitted" in published
    for criterion in ("F1", "F2", "F3", "F4", "F5", "F6", "F7"):
        assert f"PASS  {criterion} " in published, criterion
    assert "FAIL  F8 " in published
    assert "('neomundi.interaction', None)" in published

    # With the ten-line application-side processor: all eight hold.
    assert "FAIL" not in adapted
    assert "('chat llama3.2:3b', 'llm')" in adapted
    assert "('neomundi.interaction', 'chain')" in adapted
    assert "expected pattern (A fails F8 only, B passes all): True" in adapted


def test_fiddler_recipe_never_prints_the_authorization_header():
    result = _run("03_fiddler_recipe.py")
    assert "not-a-token" not in result.stdout
    assert "Bearer" not in result.stdout


def test_validmind_recipe_attaches_the_outcome_to_the_right_model():
    pytest.importorskip("validmind")
    result = _run("04_validmind_recipe.py")
    assert result.returncode == 0, result.stdout + result.stderr
    out = result.stdout
    assert "8/8 criteria held." in out
    assert "FAIL" not in out
    assert "X-MODEL-CUID          : cm-example-0001" in out
    assert "X-MODEL-CUID          : cm-example-0002" in out
    # The references come from the Outcome, not from a hand-typed record.
    assert "request_id          : 00000000-0000-4000-8000-000000000331" in out
    assert "params.request_id     : 00000000-0000-4000-8000-000000000331" in out


def test_credoai_recipe_attaches_the_reference_to_use_case_and_model():
    pytest.importorskip("credoai")
    result = _run("05_credoai_recipe.py")
    assert result.returncode == 0, result.stdout + result.stderr
    out = result.stdout
    assert "13/13 criteria held." in out
    assert "FAIL" not in out
    # The reference comes from the shared fixture, not a hand-typed record.
    assert '"request_id": "00000000-0000-4000-8000-000000000331"' in out


def test_credoai_recipe_never_prints_the_api_key():
    pytest.importorskip("credoai")
    result = _run("05_credoai_recipe.py")
    assert "cle-fictive" not in result.stdout

"""The Fiddler, ValidMind, Credo AI and Pydantic AI recipes must run, and show what they claim.

All four are E1 offline: every backend is an HTTP stub on 127.0.0.1, or in
the Pydantic AI case, the agent's own model is a local function -- no
network at all. These tests read what the recipes print, the same way
``test_examples.py`` does.

⚠ ``validmind`` and ``pycredoai`` are not in any extra of this package -- both
are heavy, and nothing here depends on either -- so their recipe tests SKIP
unless the package is installed. CI does not install either: those recipes
are replayed by hand (each README names the command), and a skip is reported
as a skip, never as a pass. ``pydantic-ai`` IS in the ``examples`` extra --
light enough, and the whole point of the recipe is that it needs no
adaptation code from this package -- so its test runs in CI.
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


def test_pydantic_ai_recipe_refuses_an_estimate_then_measures_the_real_call():
    pytest.importorskip("pydantic_ai")
    result = _run("06_pydantic_ai_recipe.py")
    assert result.returncode == 0, result.stdout + result.stderr
    out = result.stdout
    held, measured = out.split("## configuration B")
    # Configuration A: an offline-estimate model, refused honestly.
    assert "status        : not_submitted_no_token_count" in held
    for criterion in ("A1", "A2", "A3"):
        assert f"PASS  {criterion} " in held, criterion
    # Configuration B: pydantic-ai's own instrumentation, no adapter, measured.
    assert "status        : submitted" in measured
    for criterion in ("B1", "B2", "B3"):
        assert f"PASS  {criterion} " in measured, criterion
    assert "FAIL" not in out
    assert "expected pattern (A refuses honestly, B measures): True" in out


def test_semantic_kernel_recipe_refuses_an_omission_then_measures_the_real_call():
    pytest.importorskip("semantic_kernel")
    result = _run("07_semantic_kernel_recipe.py")
    assert result.returncode == 0, result.stdout + result.stderr
    out = result.stdout
    held, measured = out.split("## configuration B")
    # Configuration A: metadata["usage"] never populated, refused honestly.
    assert "status        : not_submitted_no_token_count" in held
    for criterion in ("A1", "A2", "A3"):
        assert f"PASS  {criterion} " in held, criterion
    # Configuration B: Semantic Kernel's own instrumentation, no adapter, measured.
    assert "status        : submitted" in measured
    for criterion in ("B1", "B2", "B3"):
        assert f"PASS  {criterion} " in measured, criterion
    assert "FAIL" not in out
    assert "expected pattern (A refuses honestly, B measures): True" in out

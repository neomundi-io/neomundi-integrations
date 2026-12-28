"""Every example runs, offline, and asserts its own expected pattern.

An example that is not executed by CI is documentation that drifts. Each one
returns 0 only when the pattern its docstring announces actually held, so
running it here is a real check rather than a syntax test.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = sorted((ROOT / "examples").glob("*.py"))

#: 🔴 This module exercises artefacts of the REPOSITORY -- `examples/` is not
#: shipped in a wheel. Running the suite against an installed package would
#: fail here on a missing directory rather than on a defect, which is how a
#: sibling integration's post-publication verification was once left
#: incomplete. Disabling is the right answer: these assertions are about the
#: repository, not about the package.
IN_THE_SOURCE_TREE = (ROOT / "examples").is_dir() and bool(EXAMPLES)

pytestmark = pytest.mark.skipif(
    not IN_THE_SOURCE_TREE,
    reason="this module exercises source tree artefacts, absent from an installed wheel",
)


def test_every_example_is_collected():
    assert [p.name for p in EXAMPLES] == [
        "01_five_minutes_no_key.py",
        "02_write_back_scores.py",
        "03_multi_agent_tool_chain.py",
    ]


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.name)
def test_the_example_runs_and_its_pattern_holds(example: Path):
    completed = subprocess.run(
        [sys.executable, str(example)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env={**_env(), "PYTHONIOENCODING": "utf-8"},
        timeout=180,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr
    assert "expected pattern" in completed.stdout
    assert completed.stdout.rstrip().endswith("True")


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda p: p.name)
def test_no_example_prints_a_key(example: Path):
    """Criterion 8: no key, prompt or response in anything a run emits.

    Prompts and completions DO appear in the examples' own fixtures by
    construction -- they are the thing being measured -- so what is asserted
    here is the part that is a secret: nothing that looks like a live key.
    """
    completed = subprocess.run(
        [sys.executable, str(example)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        env={**_env(), "PYTHONIOENCODING": "utf-8"},
        timeout=180,
    )
    assert "ct_live_" not in completed.stdout
    assert "fks_not_a_real_key" not in completed.stdout


def _env() -> dict[str, str]:
    import os

    env = dict(os.environ)
    src = str(ROOT / "src")
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src}{os.pathsep}{existing}" if existing else src
    return env

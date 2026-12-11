"""Criterion 7: the example and the notebook run end to end, with no key.

The notebook's code cells are executed in order in one namespace, without
`nbclient` or a kernel, so this check needs nothing but the package.
Both live in the repository and not in the wheel: run against an installed
wheel, these tests are skipped rather than failed.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE.parent / "examples" / "00_five_minutes_no_key.py"
NOTEBOOK = HERE.parent / "notebooks" / "quickstart.ipynb"

dans_le_depot = pytest.mark.skipif(
    not (HERE.parent / "pyproject.toml").is_file(),
    reason="examples and notebooks belong to the repository, not to the wheel",
)


@dans_le_depot
def test_the_key_free_example_prints_what_the_readme_shows():
    result = subprocess.run(
        [sys.executable, str(EXAMPLE)],
        capture_output=True,
        text=True,
        timeout=120,
        # No NeoMundi credential reaches the example, whatever the shell holds.
        env={k: v for k, v in os.environ.items() if not k.startswith("NEOMUNDI")},
    )
    assert result.returncode == 0, result.stderr
    out = result.stdout
    assert "NeoMundi: 2 LLM call(s) seen. Local only -- nothing left this process." in out
    assert "ready to measure    stand-in, 50 tokens" in out
    assert "cannot be measured  no token count was reported, and none is invented" in out
    assert "'rag_context_count': 2" in out
    assert "Paris" not in out.split("prepared payload:")[1]


@dans_le_depot
def test_the_notebook_runs_end_to_end():
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    namespace: dict = {"__name__": "__notebook__"}
    cells = [c for c in notebook["cells"] if c["cell_type"] == "code"]
    assert cells
    for cell in cells:
        exec(compile("".join(cell["source"]), str(NOTEBOOK), "exec"), namespace)
    assert namespace["first"].prepared["token_count"] == 50

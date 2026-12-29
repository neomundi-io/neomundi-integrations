"""The notebook runs end to end, offline, from a clean kernel.

Criterion 7: a notebook that has never been executed is a document, not
a quickstart. `nbclient` executes every cell; a failing assert inside a
cell fails this test.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "quickstart.ipynb"

nbformat = pytest.importorskip("nbformat", reason="notebook extra not installed")
nbclient = pytest.importorskip("nbclient", reason="notebook extra not installed")


def test_the_notebook_is_in_sync_with_its_builder():
    """It is generated, so a hand edit is a defect, not a change.

    🔴 This test must not WRITE the notebook. A first version called
    `build_quickstart.build()`, which overwrites it: a stale notebook
    then failed once and passed for ever after, having repaired itself.
    A check that fixes what it checks reports green on the second run no
    matter what was wrong.
    """
    sys.path.insert(0, str(NOTEBOOK.parent))
    import build_quickstart

    # nbformat stamps a fresh random id on every cell it creates, so the
    # bytes differ on each build even when nothing changed. The cells'
    # sources are what the builder owns, and what a hand edit would touch.
    on_disk = [c["source"] for c in nbformat.read(NOTEBOOK, as_version=4).cells]
    expected = [c["source"] for c in build_quickstart.notebook().cells]
    assert on_disk == expected, (
        "notebooks/quickstart.ipynb differs from what build_quickstart.py "
        "produces; run `python notebooks/build_quickstart.py` rather than "
        "editing the notebook"
    )


@pytest.mark.slow
def test_the_notebook_executes_with_no_key_and_no_socket():
    notebook = nbformat.read(NOTEBOOK, as_version=4)
    client = nbclient.NotebookClient(
        notebook, timeout=180, kernel_name="python3", allow_errors=False
    )
    client.execute(cwd=str(NOTEBOOK.parent))
    text = "\n".join(
        output.get("text", "") for cell in notebook.cells for output in cell.get("outputs", [])
    )
    assert "not_submitted_local_only" in text
    assert "not_submitted_unverified_token_count" in text
    assert "ct_" not in text, "no key-shaped string in any notebook output"

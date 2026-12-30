"""The notebook is an artefact; these assert properties of the artefact.

🔴 Nothing here regenerates it. A check that repairs what it checks is red
once and green for ever after -- this library has shipped that mistake, and
the fix is that the test reads and never writes.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

NOTEBOOK = Path(__file__).resolve().parents[1] / "notebooks" / "quickstart.ipynb"

#: 🔴 This module asserts on an artefact of the REPOSITORY, which an installed
#: wheel does not carry. Disabling it off-repo is the right answer rather than
#: a concession: converting these assertions to the package would make them
#: assertions about nothing.
DANS_LE_DEPOT = NOTEBOOK.is_file()

pytestmark = pytest.mark.skipif(
    not DANS_LE_DEPOT,
    reason="ce module eprouve des artefacts du DEPOT, absents d'une roue installee",
)


@pytest.fixture(scope="module")
def notebook() -> dict:
    return json.loads(NOTEBOOK.read_text(encoding="utf-8"))


def test_the_notebook_exists_and_is_valid_json(notebook: dict) -> None:
    assert notebook["nbformat"] == 4
    assert len(notebook["cells"]) == 17


def test_the_notebook_ships_without_stored_output(notebook: dict) -> None:
    """A notebook committed with outputs is a diff nobody can review, and it
    is also a place a prompt or an answer could leak into the repository."""
    for index, cell in enumerate(notebook["cells"]):
        assert not cell.get("outputs"), f"cell {index} carries stored output"
        assert cell.get("execution_count") in (None, 0), f"cell {index} carries a run counter"


def _source(notebook: dict) -> str:
    return "\n".join("".join(cell["source"]) for cell in notebook["cells"])


def test_the_notebook_states_what_is_measured(notebook: dict) -> None:
    text = _source(notebook)
    assert "Wazuh is not what gets measured here" in text
    assert "AI assistant that reads Wazuh's alerts" in text


def test_the_notebook_names_the_finding_rather_than_hiding_it(notebook: dict) -> None:
    text = _source(notebook)
    assert "5713" in text
    assert "Stability of the answers does not guarantee they are grounded in the alerts." in text


def test_the_notebook_needs_no_key_and_no_network(notebook: dict) -> None:
    text = _source(notebook)
    assert "ScriptedProvider" in text
    assert "api_key" not in text
    assert "NEOMUNDI_VERIFICATION_KEY" not in text


def test_the_notebook_carries_its_own_limits(notebook: dict) -> None:
    text = _source(notebook)
    assert "What this notebook does not establish" in text
    assert "LIMITATIONS.md" in text

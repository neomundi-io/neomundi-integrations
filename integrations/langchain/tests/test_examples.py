"""The examples must run, and must demonstrate what they claim.

An example that silently shows the wrong refusal teaches the wrong thing.
`examples/02_refusals.py` once did exactly that: its API-failure cases used
a provider reporting no usage, so the handler refused before ever reaching
the network and the output said `not_submitted_no_token_count`. This test
exists so that cannot come back.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"

#: 🔴 Ce module eprouve des artefacts du DEPOT -- ils ne sont pas livres
#: dans une roue. ⚠ Defaut paye le 2026-11-28 : la suite d'`adk-neomundi`,
#: executee contre la roue telechargee, a rendu 22 passed et **1 failed** sur
#: un `FileNotFoundError`. 🔴 La verification d'apres publication etait donc
#: impossible a mener en entier.
#:
#: 🟢 Ici la desactivation est la bonne reponse : ces assertions portent sur
#: le depot, pas sur le paquet. Les convertir n'aurait aucun sens.
DANS_LE_DEPOT = EXAMPLES.is_dir()

pytestmark = pytest.mark.skipif(
    not DANS_LE_DEPOT,
    reason="ce module eprouve des artefacts du DEPOT, absents d'une roue installee",
)


def test_refusals_example_runs_offline_and_shows_each_distinct_refusal():
    result = subprocess.run(
        [sys.executable, str(EXAMPLES / "02_refusals.py")],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    out = result.stdout

    # Each claimed situation must produce its own, correct status.
    assert "not_submitted_no_token_count" in out
    assert "skipped_sampling" in out
    assert "not_submitted_transport_error" in out

    # The API-failure sections must not be reporting the token refusal.
    for marker in ("answered 401", "answered 402", "answered 429", "was unreachable"):
        section = out.split(marker, 1)[1].split("\n\n", 1)[0]
        assert "not_submitted_transport_error" in section, marker
        assert "no_token_count" not in section, marker

    # The guarantee the example exists to show.
    assert out.count("chain still answered : 'Paris.'") == 6


# 🔴 La liste est EXPLICITE, donc un exemple neuf n est pas execute tant
# qu il n y est pas. `00_cinq_minutes_sans_cle.py` est le Quick Start sans
# cle : s il cesse de tourner, la premiere valeur promise disparait.
@pytest.mark.parametrize(
    "name",
    [
        "00_cinq_minutes_sans_cle.py",
        "01_minimal.py",
        "02_refusals.py",
        "03_langgraph_recipe.py",
    ],
)
def test_example_is_syntactically_valid(name):
    source = (EXAMPLES / name).read_text(encoding="utf-8")
    compile(source, name, "exec")


def test_minimal_example_refuses_without_a_key():
    """It must fail loudly rather than reach for a default host or key.

    The key check has to come *before* the provider import. CI caught the
    opposite ordering: without the optional `langchain-ollama` installed,
    the example died on ModuleNotFoundError (exit 1) and never reached its
    own error message -- so a developer missing a key was told the wrong
    thing.
    """
    import os

    env = {k: v for k, v in os.environ.items() if k != "NEOMUNDI_API_KEY"}
    result = subprocess.run(
        [sys.executable, str(EXAMPLES / "01_minimal.py")],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    assert result.returncode == 2, result.stderr
    assert "NEOMUNDI_API_KEY" in result.stderr
    assert "ModuleNotFoundError" not in result.stderr


def test_minimal_example_explains_a_missing_optional_provider():
    """A missing optional provider must produce an instruction, not a trace."""
    import os

    env = dict(os.environ)
    env["NEOMUNDI_API_KEY"] = "ct_test_0000000000000000000000000000"
    # Make the optional provider unimportable without uninstalling it.
    env["PYTHONPATH"] = (
        str(Path(__file__).parent / "_blocked") + os.pathsep + env.get("PYTHONPATH", "")
    )
    result = subprocess.run(
        [sys.executable, str(EXAMPLES / "01_minimal.py"), "--dry-run"],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
    )
    assert result.returncode == 3, (result.returncode, result.stderr)
    assert "pip install" in result.stderr
    assert "Traceback" not in result.stderr


def test_langgraph_recipe_runs_offline_and_shows_what_it_claims():
    """The LangGraph recipe must demonstrate its four claims, not assert them.

    🔴 Including the duplication trap. A recipe that only *described* it
    would be a sentence; running it is what makes the warning checkable.
    """
    pytest.importorskip("langgraph", reason="langgraph is an optional test dependency")
    result = subprocess.run(
        [sys.executable, str(EXAMPLES / "03_langgraph_recipe.py")],
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr
    out = result.stdout

    # Three model calls measured, and the deterministic step measured never.
    assert out.count("3 for 3 model calls") == 4
    assert "the deterministic step produced NO outcome" in out
    # Each claimed situation produces its own, correct status.
    assert "not_submitted_no_token_count" in out
    assert "skipped_sampling" in out
    # The graph answered every time: instrumentation disturbs nothing.
    assert out.count("total=42, 3 replies") == 5
    # The duplication trap, shown rather than described.
    assert "compile-time handler : 3 outcome(s)" in out
    assert "invoke-time  handler : 3 outcome(s)" in out

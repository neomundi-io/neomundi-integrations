"""The examples run, offline, as published.

An example that has never been executed in CI is a snippet, not an
example.
"""

from __future__ import annotations

import runpy
import sys
from pathlib import Path

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_the_five_minute_example_runs_with_no_key_and_no_socket(capsys):
    sys.argv = ["01_five_minutes_no_key.py"]
    runpy.run_path(str(EXAMPLES / "01_five_minutes_no_key.py"), run_name="__main__")
    out = capsys.readouterr().out
    assert "not_submitted_local_only" in out, "the measured call, captured but not sent"
    assert "not_submitted_unverified_token_count" in out, "the refusal, named"
    assert "qa:FIN-001" in out
    assert "ct_" not in out, "no key-shaped string in anything an example prints"

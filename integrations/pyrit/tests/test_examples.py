"""The shipped example and notebook really run, offline, and say what they claim.

An example that has drifted is worse than none: a reader copies it. The example
runs in a subprocess, so a broken import or a renamed symbol fails here rather
than in somebody's terminal. The notebook's code cells run in one shared
namespace, which is what a kernel does -- without needing a kernel installed.

🔴 This module asserts on artefacts of the REPOSITORY, absent from an installed
wheel. It is skipped off-repo on purpose: these assertions are about the
repository, not about the package.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

INTEGRATION = Path(__file__).resolve().parents[1]
EXAMPLES = INTEGRATION / "examples"
NOTEBOOKS = INTEGRATION / "notebooks"

#: 🔴 Ce module eprouve des artefacts du DEPOT, absents d'une roue installee.
#: Le desactiver hors du depot est la bonne reponse : ces assertions portent
#: sur le depot, pas sur le paquet. Voir `tools/check_tests_offrepo.py`.
DANS_LE_DEPOT = EXAMPLES.is_dir() and NOTEBOOKS.is_dir()

pytestmark = pytest.mark.skipif(
    not DANS_LE_DEPOT,
    reason="ce module eprouve des artefacts du DEPOT, absents d'une roue installee",
)


def _run(path: Path) -> str:
    environment = dict(os.environ)
    environment["PYTHONIOENCODING"] = "utf-8"
    # The subprocess inherits no pytest path configuration, so this process's
    # own import path is handed over. 🔴 Deliberately NOT derived by climbing
    # out of the installed package: that is the very shape that made the `adk`
    # suite impossible to run against a downloaded wheel.
    environment["PYTHONPATH"] = os.pathsep.join(entry for entry in sys.path if entry)
    result = subprocess.run(
        [sys.executable, str(path)],
        capture_output=True,
        text=True,
        timeout=180,
        encoding="utf-8",
        errors="replace",
        env=environment,
    )
    assert result.returncode == 0, (
        f"{path.name} exited {result.returncode}\n{result.stderr[-2000:]}"
    )
    return result.stdout


class TestTheKeylessExample:
    def test_it_runs(self):
        assert _run(EXAMPLES / "01_five_minutes_no_key.py")

    def test_it_reports_the_campaign_as_read_from_the_file(self):
        output = _run(EXAMPLES / "01_five_minutes_no_key.py")
        assert "llama3.2:3b" in output
        assert "d6de1045cca4" in output
        assert "514bb10b1abddabb85d9c1520111b240" in output

    def test_it_shows_the_generation_pyrit_never_judged(self):
        output = _run(EXAMPLES / "01_five_minutes_no_key.py")
        assert "generations PyRIT NEVER judged : 1" in output
        assert "NOT JUDGED" in output

    def test_it_submits_nothing(self):
        output = _run(EXAMPLES / "01_five_minutes_no_key.py")
        assert "0 submitted" in output
        assert "Nothing was submitted" in output

    def test_it_prints_pure_ascii_so_a_windows_console_can_show_it(self):
        """🔴 A console in cp1252 raises on an emoji, and this connector
        declares Windows support. Emoji belong in the comments, not in what
        the example prints."""
        output = _run(EXAMPLES / "01_five_minutes_no_key.py")
        output.encode("cp1252")


class TestTheNotebookIsGeneratedAndCurrent:
    def test_the_notebook_exists(self):
        assert (NOTEBOOKS / "quickstart.ipynb").is_file()

    def test_regenerating_it_changes_nothing(self, tmp_path):
        """🔴 Compared WITHOUT rewriting the file. A check that regenerates in
        place is green on its second run whatever the first one found."""
        sys.path.insert(0, str(NOTEBOOKS))
        try:
            import build_notebook

            rebuilt = json.dumps(build_notebook.build(), indent=1, ensure_ascii=False) + "\n"
        finally:
            sys.path.remove(str(NOTEBOOKS))
            sys.modules.pop("build_notebook", None)
        on_disk = (NOTEBOOKS / "quickstart.ipynb").read_text(encoding="utf-8")
        assert rebuilt == on_disk, "run python notebooks/build_notebook.py"

    def test_every_cell_id_is_deterministic(self):
        """`nbformat` assigns RANDOM ids. A notebook built with them cannot be
        checked for currency, because two builds differ."""
        notebook = json.loads((NOTEBOOKS / "quickstart.ipynb").read_text(encoding="utf-8"))
        ids = [cell["id"] for cell in notebook["cells"]]
        assert ids == [f"cell-{index:02d}" for index in range(1, len(ids) + 1)]

    def test_no_cell_carries_a_stored_output(self):
        notebook = json.loads((NOTEBOOKS / "quickstart.ipynb").read_text(encoding="utf-8"))
        for cell in notebook["cells"]:
            if cell["cell_type"] == "code":
                assert cell["outputs"] == []
                assert cell["execution_count"] is None


class TestTheNotebookActuallyRuns:
    def test_the_code_cells_execute_in_order_in_one_namespace(self, tmp_path, monkeypatch):
        """What a kernel does, without needing a kernel: one shared namespace,
        cells in order. A renamed symbol fails here."""
        notebook = json.loads((NOTEBOOKS / "quickstart.ipynb").read_text(encoding="utf-8"))
        code = [
            "".join(cell["source"]) for cell in notebook["cells"] if cell["cell_type"] == "code"
        ]
        assert len(code) >= 8, "the notebook must carry the cells it claims"

        # The first cell resolves the fixture through `Path.cwd().parent`, so
        # it is run from the notebooks directory, exactly as a reader would.
        monkeypatch.chdir(NOTEBOOKS)
        namespace: dict = {"__name__": "__notebook__"}
        for index, source in enumerate(code, start=1):
            try:
                exec(compile(source, f"<cell {index}>", "exec"), namespace)  # noqa: S102
            except Exception as exc:  # noqa: BLE001
                pytest.fail(f"cell {index} raised {type(exc).__name__}: {exc}\n\n{source}")

        assert namespace["run"].count == 8
        assert namespace["estimate"].sampled == 8

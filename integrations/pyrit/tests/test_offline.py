"""What this package does NOT depend on, established by reading its own code.

🔴 A docstring that says "imports nothing from PyRIT" is a promise. These tests
read the package's syntax tree and make it a fact. PyRIT 1.2.1 resolves to well
over a hundred packages; if one of them ever became reachable from this
connector, the offline suite would stop being offline and nobody would notice
from the prose.
"""

from __future__ import annotations

import ast
import importlib.util
import sys
from pathlib import Path

import pyrit_neomundi
import pytest

PACKAGE = Path(pyrit_neomundi.__file__).parent
MODULES = sorted(PACKAGE.glob("*.py"))

#: Everything the package is allowed to import at module scope. `neomundi` is
#: absent on purpose: it is imported lazily, inside the method that needs it.
ALLOWED_ROOTS = {
    "__future__",
    "collections",
    "contextlib",
    "dataclasses",
    "datetime",
    "hashlib",
    "json",
    "pathlib",
    "sqlite3",
    "typing",
    "pyrit_neomundi",
}


def _roots_of(nodes) -> set[str]:
    roots: set[str] = set()
    for node in nodes:
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


def _imported_roots(path: Path) -> set[str]:
    """Every root imported anywhere in the module, lazy ones included."""
    return _roots_of(ast.walk(ast.parse(path.read_text(encoding="utf-8"))))


def _module_scope_roots(path: Path) -> set[str]:
    """Only the roots imported when the module is first loaded.

    🔴 The distinction matters: a lazy import inside a method is what lets the
    reader, the estimate and the prepared payload all work with the SDK
    absent. `ast.walk` cannot tell the two apart; this can.
    """
    return _roots_of(ast.parse(path.read_text(encoding="utf-8")).body)


class TestTheConnectorDoesNotTouchPyrit:
    def test_the_package_has_modules_to_inspect(self):
        assert MODULES, "nothing was inspected, so nothing was established"

    @pytest.mark.parametrize("module", MODULES, ids=lambda p: p.name)
    def test_no_module_imports_pyrit(self, module):
        """🔴 `pyrit` and `pyrit_neomundi` differ by one underscore. A test
        that matched on a prefix would pass while the package imported the
        framework."""
        assert "pyrit" not in _imported_roots(module)

    @pytest.mark.parametrize("module", MODULES, ids=lambda p: p.name)
    def test_no_module_imports_anything_unexpected_at_load_time(self, module):
        assert _module_scope_roots(module) <= ALLOWED_ROOTS

    @pytest.mark.parametrize("module", MODULES, ids=lambda p: p.name)
    def test_the_only_lazy_import_anywhere_is_the_neomundi_sdk(self, module):
        lazy = _imported_roots(module) - _module_scope_roots(module)
        assert lazy <= {"neomundi"}

    def test_pyrit_is_not_even_importable_in_this_environment(self):
        """The offline suite is meant to run where PyRIT is NOT installed, so
        a regression could not hide behind a working import.

        🔴 The skip is decided by `find_spec`, not by `sys.modules`. An earlier
        version asked whether PyRIT had been *imported*, which is not the same
        question: in an environment where it is installed but untouched the
        test ran anyway and failed, which is what running the suite against the
        installed wheel on 2026-12-30 revealed.
        """
        if importlib.util.find_spec("pyrit") is not None:
            pytest.skip("PyRIT is installed in this environment")
        with pytest.raises(ModuleNotFoundError):
            __import__("pyrit")

    def test_the_source_mentions_pyrit_only_in_prose(self):
        """A string or a comment naming PyRIT is documentation. An import is a
        dependency. This separates the two."""
        for module in MODULES:
            text = module.read_text(encoding="utf-8")
            if "pyrit" in text:
                assert "pyrit" not in _imported_roots(module)


class TestTheNeomundiClientIsLazy:
    def test_no_module_imports_neomundi_at_module_scope(self):
        """🔴 So that reading a memory, estimating a cost and preparing a
        payload all work with the SDK absent."""
        for module in MODULES:
            assert "neomundi" not in _module_scope_roots(module)

    def test_exactly_one_module_imports_it_lazily(self):
        lazy = {
            module.name
            for module in MODULES
            if "neomundi" in (_imported_roots(module) - _module_scope_roots(module))
        }
        assert lazy == {"recorder.py"}

    def test_reading_and_estimating_work_with_the_sdk_unimportable(self, campaign, monkeypatch):
        from conftest import CAMPAIGN_LABEL
        from pyrit_neomundi import PyritMemoryRecorder, read_memory

        monkeypatch.setitem(sys.modules, "neomundi", None)
        run = read_memory(campaign, scope_label=("campaign", CAMPAIGN_LABEL))
        assert PyritMemoryRecorder().estimate(run).sampled == 8
        assert len(list(PyritMemoryRecorder().record_run(run))) == 8


class TestThePackageDeclaresItself:
    def test_the_version_is_a_three_part_string(self):
        parts = pyrit_neomundi.__version__.split(".")
        assert len(parts) == 3
        assert all(part.isdigit() for part in parts)

    def test_everything_exported_exists(self):
        for name in pyrit_neomundi.__all__:
            assert hasattr(pyrit_neomundi, name), name

    def test_the_exports_are_sorted(self):
        assert pyrit_neomundi.__all__ == sorted(pyrit_neomundi.__all__)

    def test_py_typed_ships_with_the_package(self):
        assert (PACKAGE / "py.typed").is_file()

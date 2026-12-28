"""The package's declarations about itself, read back against the files that own them.

A sibling package once shipped `__version__` and its SDK floor stale while its
suite stayed green, because the suite asserted literals. These read sources.
"""

from __future__ import annotations

import re
from importlib.metadata import requires, version

import llamaindex_neomundi
from llamaindex_neomundi import OUTCOMES, NeoMundiInstrumentation


def _floor(package: str) -> str:
    for requirement in requires("llamaindex-neomundi") or []:
        spec = requirement.split(";")[0].replace(" ", "")
        name = re.match(r"^([A-Za-z0-9._-]+)", spec)
        if name and name.group(1).lower() == package:
            floor = re.search(r">=([0-9][0-9.]*)", spec)
            if floor:
                return floor.group(1)
    raise AssertionError(f"no `{package}>=` floor declared")


def test_version_matches_the_distribution():
    assert llamaindex_neomundi.__version__ == version("llamaindex-neomundi")


def test_contract_floors_match_the_declared_dependencies():
    contract = llamaindex_neomundi.INTEGRATION_CONTRACT
    assert contract["neomundi_min"] == _floor("neomundi")
    assert contract["llama_index_core_min"].startswith(_floor("llama-index-core"))
    assert contract["billed"] is True


def test_outcomes_are_a_closed_set_of_distinct_names():
    assert len(OUTCOMES) == len(set(OUTCOMES)) == 8
    assert "submission_unknown" in OUTCOMES


def test_public_surface_is_exported():
    for name in llamaindex_neomundi.__all__:
        assert hasattr(llamaindex_neomundi, name), name
    assert "NeoMundiInstrumentation" in repr(NeoMundiInstrumentation())

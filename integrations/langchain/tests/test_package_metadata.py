"""The package's declarations about itself, confronted with their sources.

Every test here guards a drift that shipped once. ``langchain-neomundi``
0.2.0, installed from PyPI on 2026-11-27, reported ``__version__ == "0.1.0"``
and ``INTEGRATION_CONTRACT["neomundi_min"] == "2.1.0"`` under a
``neomundi>=2.2.0`` floor, and its quickstart notebook stopped with an
``AttributeError`` on a method 0.2.0 had removed. The suite was green
throughout, because it asserted the old values and nothing ran the notebook.

So each declaration is read back against the file that owns it, rather than
against a literal that has to be remembered.
"""

from __future__ import annotations

import ast
import json
import re
import tomllib
from importlib.metadata import requires, version
from pathlib import Path

import pytest

import langchain_neomundi
from langchain_neomundi import NeoMundiCallbackHandler

ROOT = Path(__file__).resolve().parents[1]
BUILDER = ROOT / "notebooks" / "build_quickstart.py"
NOTEBOOK = ROOT / "notebooks" / "quickstart.ipynb"

#: 🔴 Ce module tourne DEUX fois dans des contextes differents : dans le
#: depot, ou tout est la, et contre la ROUE INSTALLEE, ou `pyproject.toml`,
#: `INTEGRATION.yaml` et les carnets **ne sont pas livres**.
#:
#: ⚠ **Defaut paye le 2026-11-28** : la suite d'`adk-neomundi`, executee
#: contre la roue telechargee depuis PyPI, a rendu **22 passed, 1 failed** sur
#: un `FileNotFoundError` -- un test lisait `pyproject.toml`. 🔴 La
#: verification qui compte apres une publication etait donc **impossible a
#: mener en entier**.
DANS_LE_DEPOT = (ROOT / "pyproject.toml").is_file()
PYPROJECT = (
    tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8")) if DANS_LE_DEPOT else {}
)

#: 🔴 Et le garde-fou du garde-fou : une desactivation qui s'appliquerait
#: AUSSI en CI retirerait la couverture en silence. Un test verifie donc que
#: `DANS_LE_DEPOT` est vrai quand `pyproject.toml` est la.
hors_depot = pytest.mark.skipif(
    not DANS_LE_DEPOT,
    reason="cette assertion porte sur le DEPOT, absent d'une roue installee",
)


def sdk_floor() -> str:
    """Le plancher du SDK, lu dans les METADONNEES DE LA DISTRIBUTION.

    🟢 Volontairement **pas** dans `pyproject.toml` : les metadonnees sont
    presentes **partout** -- dans le depot comme dans une roue installee --
    donc cette assertion devient portable au lieu d'etre sautee.
    """
    for requirement in requires("langchain-neomundi") or []:
        brut = requirement.split(";")[0].replace(" ", "")
        # 🔴 Le NOM exactement, sinon `otel-neomundi` passerait pour `neomundi`.
        nom = re.match(r"^([A-Za-z0-9._-]+)", brut)
        if nom is None or nom.group(1).lower() != "neomundi":
            continue
        # 🔴 Et le plancher cherche PAR SPECIFICATEUR, sans supposer l'ordre.
        #
        # ⚠ Defaut paye le 2026-11-29 : les metadonnees NORMALISENT les
        # exigences, donc `neomundi>=2.2.0,<3` s'y lit `neomundi<3,>=2.2.0`.
        # Une `fullmatch` supposant `>=` en premier echouait sur les dix
        # cellules de la CI -- alors que la meme forme inversee avait DEJA ete
        # observee sur `adk-neomundi` (`otel-neomundi<0.3,>=0.2.0`).
        plancher = re.search(r">=([0-9][0-9.]*)", brut)
        if plancher:
            return plancher.group(1)
    raise AssertionError("the distribution declares no `neomundi>=` floor")


def test_dunder_version_is_the_declared_version():
    """🟢 Confronte a la version de la DISTRIBUTION, donc portable."""
    assert langchain_neomundi.__version__ == version("langchain-neomundi")


@hors_depot
def test_le_pyproject_et_la_distribution_declarent_la_meme_version():
    """⚠ Dans le depot seulement : c'est la coherence SOURCE/paquet."""
    assert PYPROJECT["project"]["version"] == version("langchain-neomundi")


def test_le_garde_fou_ne_saute_PAS_dans_le_depot():
    """🔴 Sans ce test, une desactivation mal posee retirerait la
    couverture en CI sans que rien ne le dise."""
    if (ROOT / "pyproject.toml").is_file():
        assert DANS_LE_DEPOT, "pyproject.toml est la et le garde-fou saute"


def test_contract_states_the_real_sdk_floor():
    contract = langchain_neomundi.INTEGRATION_CONTRACT
    assert contract["neomundi_min"] == sdk_floor()


@hors_depot
def test_manifest_states_the_real_sdk_floor():
    # Read as text: the suite runs with pytest alone, and PyYAML is not a
    # dependency of this package.
    manifest = (ROOT / "INTEGRATION.yaml").read_text(encoding="utf-8")
    match = re.search(r"^  neomundi_sdk:\n    min: \"([0-9.]+)\"", manifest, re.MULTILINE)
    assert match, "INTEGRATION.yaml has no compatibility.neomundi_sdk.min"
    assert match.group(1) == sdk_floor()


def builder_cells() -> list[tuple[str, str]]:
    """The ``(kind, source)`` of every cell, read from the builder's AST.

    The builder is parsed, not imported: importing it needs ``nbformat``,
    which only the ``notebook`` extra installs.
    """
    tree = ast.parse(BUILDER.read_text(encoding="utf-8"))
    cells_node = next(
        node.value
        for node in tree.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "CELLS" for t in node.targets)
    )
    cells = []
    for call in cells_node.elts:
        assert isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
        kind = {"md": "markdown", "code": "code"}[call.func.id]
        cells.append((kind, ast.literal_eval(call.args[0]).strip()))
    return cells


@hors_depot
def test_notebook_calls_only_handler_attributes_that_exist(client):
    handler = NeoMundiCallbackHandler(client)
    missing = []
    for kind, source in builder_cells():
        if kind != "code":
            continue
        for node in ast.walk(ast.parse(source)):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id in {"handler", "real_handler"}
                and not hasattr(handler, node.attr)
            ):
                missing.append(node.attr)
    assert not missing, f"the notebook uses handler attributes that do not exist: {missing}"


def comparable(kind: str, source: str) -> tuple[str, object]:
    """What must agree between the builder and the committed notebook.

    ``ruff format`` and ``ruff check`` (isort) run over the committed
    ``.ipynb`` and reshape its code: line breaks move and imports are
    reordered. So code is compared as the multiset of its top-level
    statements' ASTs, which is blind to both and to nothing else. Markdown
    is untouched by ruff and compared verbatim.
    """
    if kind != "code":
        return kind, source
    statements = sorted(ast.dump(node) for node in ast.parse(source).body)
    return kind, statements


@hors_depot
def test_committed_notebook_is_the_builders_output():
    """A builder fixed without regenerating would leave the shipped notebook broken."""
    notebook = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    committed = [comparable(c["cell_type"], "".join(c["source"])) for c in notebook["cells"]]
    expected = [comparable(kind, source) for kind, source in builder_cells()]
    assert committed == expected, "run `python notebooks/build_quickstart.py --execute`"

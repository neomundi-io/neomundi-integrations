"""A Node LIBRARY (otel-node) is not an n8n editor node.

Both are `runtime: node`. Before otel-node, the conformance checker read
`runtime == "node"` as "n8n node" and demanded an importable `.json`
workflow and an `n8n-nodes-*`-style package name -- rules of the editor,
not of the runtime. They now key on `entrypoint.kind == "node"`.
"""

from __future__ import annotations

import importlib

registry = importlib.import_module("registry")
check = importlib.import_module("check_conformance")


def _by_slug():
    active, _archived = registry.load_all()
    return {i.slug: i for i in active}


def test_n8n_is_still_an_editor_node():
    n8n = _by_slug()["n8n"]
    assert check._is_editor_node(n8n)
    assert check.check_package_name(n8n) == []


def test_otel_node_is_a_library_with_the_slug_convention():
    lib = _by_slug()["otel-node"]
    assert lib.runtime == "node"
    assert not check._is_editor_node(lib)
    assert check.check_skeleton(lib) == []
    assert check.check_package_name(lib) == []
    assert lib.package_name == "otel-node-neomundi"


def test_python_integrations_are_never_editor_nodes():
    assert not check._is_editor_node(_by_slug()["otel"])

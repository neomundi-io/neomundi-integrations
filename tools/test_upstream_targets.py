"""The drift watch must only upgrade packages the integration installed."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import upstream_targets  # noqa: E402


@pytest.fixture(autouse=True)
def installed(monkeypatch):
    monkeypatch.setattr(upstream_targets, "is_installed", {"langfuse", "neomundi"}.__contains__)


def test_installed_target_and_sdk_are_upgraded():
    compat = {"target": {"name": "langfuse"}, "neomundi_sdk": {"min": "2.1.0"}}
    assert upstream_targets.split_targets(compat) == (["langfuse", "neomundi"], [])


@pytest.mark.parametrize("name", ["Squid", "Netskope REST API v2 -- general events", "reinvent"])
def test_target_that_was_not_installed_never_reaches_pip(name):
    assert upstream_targets.split_targets({"target": {"name": name}}) == ([], [name])


def test_product_names_are_not_mistaken_for_packages(monkeypatch):
    monkeypatch.undo()
    assert not upstream_targets.is_installed("Cloudflare One (Logpush gateway_http)")

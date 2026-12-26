"""Offline fixtures: real REINVENT 4 output, replayed without REINVENT.

🔴 **The CSVs under `fixtures/` are real.** They were produced on
2026-12-26 by `reinvent` 4.9.34 sampling the public `reinvent_pubchem.prior`
(a de novo Reinvent LSTM trained on PubChem 2024-06-03, Zenodo
10.5281/zenodo.20701824, Apache-2.0) on CPU. Two of them were produced
under the same seed and one under a different one, so the reproducibility
claims in the test suite are asserted against output that really was
generated twice.

Replaying them needs neither REINVENT nor torch. RDKit, when installed, is
used as an independent reference; the suite has a test for its absence too.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parent / "fixtures"

SEED42_RUN1 = FIXTURES / "sampling_seed42_run1.csv"
SEED42_RUN2 = FIXTURES / "sampling_seed42_run2.csv"
SEED7 = FIXTURES / "sampling_seed7.csv"
CONFIG = FIXTURES / "resolved_config.json"


@pytest.fixture
def seed42_run1_path() -> Path:
    return SEED42_RUN1


@pytest.fixture
def seed42_run2_path() -> Path:
    return SEED42_RUN2


@pytest.fixture
def seed7_path() -> Path:
    return SEED7


@pytest.fixture
def config_path() -> Path:
    return CONFIG


def has_rdkit() -> bool:
    try:
        import rdkit  # noqa: F401
    except ImportError:
        return False
    return True


needs_rdkit = pytest.mark.skipif(
    not has_rdkit(), reason="RDKit is an optional reference, not a requirement"
)


class FakeGovernResult:
    def __init__(self, request_id: str = "req-fake-0001") -> None:
        self.request_id = request_id
        self.audit = {"measurement_version": "3.8.0"}


class FakeClient:
    """A NeoMundi client that records calls instead of opening a socket."""

    def __init__(self, *, raises: type[BaseException] | None = None) -> None:
        self.calls: list[dict[str, Any]] = []
        self._raises = raises

    def __enter__(self) -> FakeClient:
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def govern(self, **kwargs: Any) -> FakeGovernResult:
        self.calls.append(kwargs)
        if self._raises is not None:
            raise self._raises("deliberate failure")
        return FakeGovernResult()


@pytest.fixture
def fake_client() -> FakeClient:
    return FakeClient()

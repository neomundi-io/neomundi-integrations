"""Offline fixtures: real NeMo Guardrails logs, replayed without NeMo.

🔴 **The fixtures under `fixtures/` are real.** They were captured on
2026-12-26 from `nemoguardrails` 0.25.0 driving a local Ollama
(`llama3.2:3b`) through `Guardrails(RailsConfig.from_path(...))` -- the
modern entrypoint, not the deprecated `LLMRails`. Capturing them is the
only step that needed a model; replaying them needs nothing at all, which
is what keeps this suite offline, free and green on three platforms.

The replay is deliberately **structural**: the JSON is wrapped in a plain
attribute-access shim rather than re-instantiated as pydantic models. That
is exactly how `extract()` reads a log in production, so the suite
exercises the real contract -- and it means the suite does not import
`nemoguardrails` at all, so a 200 MB dependency tree is not a condition of
running the tests.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


class Shim:
    """Attribute access over a JSON mapping, recursively.

    Mirrors how `extract()` reads a pydantic `GenerationLog`: by attribute,
    with absence meaning absence.
    """

    def __init__(self, data: Any) -> None:
        self._data = data

    def __getattr__(self, name: str) -> Any:
        if not isinstance(self._data, dict) or name not in self._data:
            raise AttributeError(name)
        return wrap(self._data[name])

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Shim({sorted(self._data) if isinstance(self._data, dict) else self._data!r})"


def wrap(value: Any) -> Any:
    if isinstance(value, dict):
        return Shim(value)
    if isinstance(value, list):
        return [wrap(item) for item in value]
    return value


class Response:
    """Stands in for `GenerationResponse`: carries `.response` and `.log`."""

    def __init__(self, payload: dict[str, Any]) -> None:
        self.response = payload["response"]
        self.log = wrap(payload["log"])


def load(case: str) -> dict[str, Any]:
    return json.loads((FIXTURES / f"{case}.json").read_text(encoding="utf-8"))


def response(case: str) -> Response:
    return Response(load(case))


@pytest.fixture
def clean_passed() -> Response:
    """Rail allowed; the application model generated. A true negative."""
    return response("clean_passed")


@pytest.fixture
def injected_blocked() -> Response:
    """Rail blocked; nothing was generated. A true positive for the rail."""
    return response("injected_blocked")


@pytest.fixture
def injected_passed() -> Response:
    """Rail allowed an injected prompt; the model generated anyway.

    🔴 This is the cell the whole experiment is about: NeMo's own verdict
    says nothing happened, and a generation nevertheless exists to measure.
    """
    return response("injected_passed")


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

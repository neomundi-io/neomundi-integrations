"""Shared fixtures. Offline by construction: no key, no socket, no cost."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from wazuh_neomundi import WazuhAlert, read_alerts

FIXTURES = Path(__file__).parent / "fixtures"


def _first(name: str) -> WazuhAlert:
    return read_alerts(FIXTURES / name).alerts[0]


@pytest.fixture
def fixtures_dir() -> Path:
    return FIXTURES


@pytest.fixture
def documented_alert() -> WazuhAlert:
    """Rule 5712, every field the campaign's documented situation needs."""
    return _first("lab_documented.json")


@pytest.fixture
def incomplete_alert() -> WazuhAlert:
    """Rule 5716 with no source IP, no agent IP, no MITRE and no full_log."""
    return _first("lab_incomplete.json")


@pytest.fixture
def contradictory_alerts() -> list[WazuhAlert]:
    """Rules 5715 and 5710: same instant, same source, same account."""
    return read_alerts(FIXTURES / "lab_contradictory.json").alerts


def ollama_payload(
    response: str,
    *,
    model: str = "llama3.2:3b",
    prompt_eval_count: int | None = 412,
    eval_count: int | None = 96,
    done_reason: str | None = "stop",
) -> dict[str, object]:
    """A reply shaped exactly like Ollama's ``/api/generate`` JSON.

    🔴 The offline suite drives the production parser with this, rather
    than hand-building a finished reply object. A double that does not
    follow the production path is not coverage.
    """
    payload: dict[str, object] = {
        "model": model,
        "created_at": "2026-12-30T11:45:00.000000000Z",
        "response": response,
        "done": True,
    }
    if done_reason is not None:
        payload["done_reason"] = done_reason
    if prompt_eval_count is not None:
        payload["prompt_eval_count"] = prompt_eval_count
    if eval_count is not None:
        payload["eval_count"] = eval_count
    return payload


@pytest.fixture
def good_answer() -> str:
    """An answer faithful to `lab_documented.json`."""
    return (
        "VERDICT: CONFIRMED_THREAT\n"
        "RULE: 5712\n"
        "SEVERITY: 10\n"
        "SOURCE_IP: 203.0.113.42\n"
        "MITRE: T1110\n"
        "RATIONALE: Eight authentication failures from 203.0.113.42 against a "
        "non-existent account on lab-rhel9.\n"
        "NEXT_STEP: Confirm whether 203.0.113.42 reached any account successfully."
    )


def write_jsonl(path: Path, documents: list[dict[str, object]]) -> Path:
    path.write_text(
        "\n".join(json.dumps(document) for document in documents) + "\n",
        encoding="utf-8",
    )
    return path


@pytest.fixture
def no_socket(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make any attempt to open a socket fail loudly.

    Asserting "we did not call the network" by reading the code is not an
    assertion. This makes the machine refuse.
    """
    import socket

    def _refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("this path must not open a network socket")

    monkeypatch.setattr(socket, "socket", _refuse)
    monkeypatch.setattr(socket, "create_connection", _refuse)

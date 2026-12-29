"""The E2 probe itself, driven offline so the real run is not the first run.

A qualification script that is only ever exercised while it is spending
money is a script nobody has tested. These run it over
``httpx.MockTransport`` with a fake measurement client: nothing is
submitted, nothing is billed, no socket is opened.
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_desktop = os.environ.get("FINROBOT_DESKTOP", "").strip()


def _load():
    spec = importlib.util.spec_from_file_location("qualify_finrobot", ROOT / "qualify.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_the_probe_exposes_the_contract_tools_qualify_e2_expects():
    module = _load()
    assert isinstance(module.PROBE_NAME, str) and module.PROBE_NAME
    assert callable(module.probe)


def test_without_a_finrobot_checkout_the_probe_says_so_and_submits_nothing(monkeypatch):
    module = _load()
    monkeypatch.setattr(module, "DESKTOP", "")
    records = module.probe(None, submit=False, metadata={})
    assert len(records) == 1
    assert records[0]["status"] == "host_unavailable"
    assert records[0]["submitted"] is False
    assert "no V2 wheel" in records[0]["reason"]


def test_the_frozen_fixture_the_probe_reads_is_the_frozen_one():
    import hashlib

    module = _load()
    digest = hashlib.sha256(module.FIXTURE.read_bytes()).hexdigest()
    assert digest == "2a20aab546b2f898be88e063af8f3b9c2e75203a2aa8adf5ac5135d2b37c7e3e"


def test_the_chunks_come_only_from_the_note_never_from_the_reference():
    module = _load()
    rows = module._chunks()
    blob = " ".join(r["text"] for r in rows)
    assert "120" in blob and "100" in blob
    # `references.jsonl` carries the derived answers (20 % growth, 20 %
    # margin). None of that may leak into what the model is shown.
    assert "valeur_pct" not in blob
    assert "reference_sha256" not in blob
    assert all(r["source"].startswith("FinCo synthetic note") for r in rows)


@pytest.mark.skipif(
    not _desktop or not (Path(_desktop) / "finrobot" / "engine" / "analysis" / "qa.py").is_file(),
    reason="FINROBOT_DESKTOP is not set to a FinRobot V2 checkout",
)
def test_the_probe_runs_end_to_end_offline(monkeypatch):
    """Five phases, a real workflow, a mock transport, nothing billed."""
    import httpx
    from conftest import FakeClient

    if _desktop not in sys.path:
        sys.path.insert(0, _desktop)
    module = _load()

    answer = "Management announced 120 million EUR for 2025 (provisional, unaudited)."

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-probe",
                "object": "chat.completion",
                "created": 1_767_000_000,
                "model": "probe-model-served",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": answer},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 503,
                    "completion_tokens": 44,
                    "total_tokens": 547,
                },
            },
        )

    client = FakeClient()
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    records = module.probe(
        client, submit=True, metadata={"role": "devrel-verify"}, http_client=http
    )

    assert len(records) == 5, "three measured questions, one silent provider, one failure"
    measured = [r for r in records if r["phase"].startswith("run_qa")]
    assert len(measured) == 3
    assert all(r["submitted"] for r in measured)
    assert all(r["token_count"] == 547 for r in measured)
    assert [r["item_id"] for r in measured] == ["FIN-001", "FIN-003", "FIN-004"]

    silent = next(r for r in records if r["phase"] == "no provider usage")
    assert silent["submitted"] is False
    assert silent["status"] == "not_submitted_unverified_token_count"

    failing = next(r for r in records if r["phase"] == "host call fails")
    assert failing["submitted"] is False
    assert failing["exception_reached_application"] is True

    assert len(client.calls) == 3, "only the three measured questions were billed"

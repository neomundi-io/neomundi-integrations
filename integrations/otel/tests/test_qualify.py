"""``qualify.py`` honours the E2 harness contract, and its dry run sends nothing.

Criterion O11. The probe is loaded through ``tools/qualify_e2.py``'s own
loader -- the same path the harness takes -- and driven offline against a
mock OpenAI-compatible provider standing in for Ollama. What this proves:
the probe's logic and the records it hands the harness. What it does not:
that Ollama answers as the mock does. That is the dry run's job on a
machine with Ollama.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import httpx
from conftest import REPORTED, Recorder, make_client, openai_body, openai_stream

ROOT = Path(__file__).resolve().parents[3]
HARNESS = ROOT / "tools" / "qualify_e2.py"
CONTRACT_KEYS = {
    "phase",
    "submitted",
    "request_id",
    "latency_ms",
    "token_count",
    "status",
    "reason",
}


def _harness():
    spec = importlib.util.spec_from_file_location("qualify_e2_under_test", HARNESS)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _ollama_like() -> httpx.AsyncClient:
    """A mock OpenAI-compatible provider standing in for Ollama.

    ⚠ **Async, and that is not a style choice.** Pydantic AI's
    `OpenAIProvider` drives `openai.AsyncOpenAI`, which rejects an
    `httpx.Client` outright: *"Expected an instance of httpx.AsyncClient"*.
    `httpx.MockTransport` serves both, so the handler is unchanged.
    """

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if body.get("stream"):
            usage = REPORTED if (body.get("stream_options") or {}).get("include_usage") else None
            return httpx.Response(
                200, content=openai_stream(usage), headers={"content-type": "text/event-stream"}
            )
        return httpx.Response(200, json=openai_body(REPORTED))

    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


METADATA = {
    "role": "devrel-verify",
    "excluded_from": "Study2_Stage1_Stage2_Stage3",
    "integration": "otel-neomundi",
    "qualification": "e2",
}


def test_probe_loads_through_the_harness():
    module = _harness().load_probe("otel")
    assert isinstance(module.PROBE_NAME, str) and module.PROBE_NAME.isascii()
    assert callable(module.probe)


def test_dry_run_records_and_sends_nothing():
    """Three agent runs, three records, nothing on the wire."""
    module = _harness().load_probe("otel")
    recorder = Recorder()
    records = module.probe(
        make_client(recorder=recorder), submit=False, metadata=METADATA, http_client=_ollama_like()
    )
    assert recorder.count == 0
    assert [r["phase"] for r in records] == ["pydantic-ai-1", "pydantic-ai-2", "pydantic-ai-3"]
    for record in records:
        assert CONTRACT_KEYS <= set(record), record
        assert record["submitted"] is False
        assert record["request_id"] is None


def test_an_unsubmitted_outcome_is_an_outcome():
    """🔴 The regression test for the defect that cost a day.

    `Outcome.__bool__` returns `submitted`. So `outcome.status if outcome
    else "no_outcome"` asks *was it billed?*, not *does it exist?* -- and
    on 2026-12-26 this probe reported `no_outcome` on every dry-run turn
    while the processor had produced every outcome correctly. The bug was
    written up as a Pydantic AI problem. It was not.

    A dry run submits nothing, so every outcome here is falsy. If a future
    edit reintroduces `if outcome`, this test fails.
    """
    module = _harness().load_probe("otel")
    records = module.probe(
        make_client(recorder=Recorder()),
        submit=False,
        metadata=METADATA,
        http_client=_ollama_like(),
    )
    assert records
    for record in records:
        assert record["status"] != "no_outcome", (
            "a dry-run outcome exists and is merely unsubmitted; "
            "reading it as absent is the __bool__ trap"
        )
        assert record["status"] == "not_submitted_local_only"
        assert record["reason"] and "no outcome" not in record["reason"]
        assert record["trace_id"] and record["span_id"]
        assert record["operation"] == "chat"


def test_the_trap_itself_is_real_and_not_a_story():
    """🔴 Asserted on the shipped class, so the comment above stays true.

    If `Outcome.__bool__` is ever removed or changed, this test fails and
    whoever changed it reads why the probe guards against it.
    """
    from otel_neomundi import Outcome

    refused = Outcome(interaction_id="i", status="not_submitted_local_only", submitted=False)
    assert refused is not None
    assert not refused, "Outcome is falsy when unsubmitted -- this is the trap"
    assert bool(Outcome(interaction_id="i", status="submitted", submitted=True))


def test_every_record_names_its_host():
    module = _harness().load_probe("otel")
    records = module.probe(
        make_client(recorder=Recorder()),
        submit=False,
        metadata=METADATA,
        http_client=_ollama_like(),
    )
    for record in records:
        assert record["host"] == "pydantic-ai own instrumentation (no adapter)"
        assert record["wall_ms"] >= 0


def test_a_submitted_run_bills_exactly_what_it_reports():
    """The harness counts billed observations from these fields alone.

    🔴 And a turn the processor produced NO outcome for must still be
    `submitted=False` with no `request_id` -- never an optimistic guess.
    """
    module = _harness().load_probe("otel")
    recorder = Recorder()
    records = module.probe(
        make_client(recorder=recorder), submit=True, metadata=METADATA, http_client=_ollama_like()
    )
    billed = [r for r in records if r["submitted"]]
    assert recorder.count == len(billed)
    for record in records:
        if record["status"] == "no_outcome":
            assert record["submitted"] is False
            assert record["request_id"] is None
            assert record["token_count"] is None
    for body in recorder.bodies():
        for key, value in METADATA.items():
            assert body["metadata"][key] == value

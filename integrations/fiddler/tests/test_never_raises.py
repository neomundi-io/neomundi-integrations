"""Acceptance criterion 3, on its own, because it is the one that decides.

No exception from this integration ever reaches the host application -- not
from our code, not from the NeoMundi SDK, not from Fiddler, not from the
network. Instrumentation that can take down what it observes has negative
value, and this package is pointed at someone's production telemetry.

Exercised here against **six** distinct failure classes on each of the three
public objects, which is more than the four CONTRIBUTING.md requires:
transport error, HTTP 4xx, HTTP 5xx, a body that is not JSON, a body that is
JSON but not the contract, and a server that hangs up mid-response.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from conftest import query_response, span_payload
from neomundi import NeoMundiClient

from fiddler_neomundi import (
    FiddlerMeasurementPipeline,
    FiddlerScoreWriter,
    FiddlerSpan,
    FiddlerSpanReader,
)

FIXTURES = Path(__file__).parent / "fixtures"
APP = "550e8400-e29b-41d4-a716-446655440000"
WINDOW = {"start_time": "2026-12-27T00:00:00Z", "end_time": "2026-12-28T00:00:00Z"}


def _failures() -> list[tuple[str, httpx.MockTransport]]:
    """Six ways a server ruins a developer's afternoon."""

    def raiser(exc: Exception) -> httpx.MockTransport:
        def handler(request: httpx.Request) -> httpx.Response:
            raise exc

        return httpx.MockTransport(handler)

    return [
        ("transport refused", raiser(httpx.ConnectError("refused"))),
        ("transport timed out", raiser(httpx.ReadTimeout("timeout"))),
        ("protocol error mid-response", raiser(httpx.RemoteProtocolError("hung up"))),
        ("http 403", httpx.MockTransport(lambda r: httpx.Response(403, json={}))),
        ("http 503", httpx.MockTransport(lambda r: httpx.Response(503, text="unavailable"))),
        (
            "body is not JSON",
            httpx.MockTransport(lambda r: httpx.Response(200, text="<html>nope</html>")),
        ),
        (
            "body is JSON but not the contract",
            httpx.MockTransport(lambda r: httpx.Response(200, json={"surprise": True})),
        ),
    ]


def _span() -> FiddlerSpan:
    span = FiddlerSpan.from_payload(span_payload())
    assert span is not None
    return span


def _neomundi_client(transport: httpx.MockTransport) -> NeoMundiClient:
    return NeoMundiClient(
        api_key="ct_test_fiddler", base_url="https://example.invalid", transport=transport
    )


@pytest.mark.parametrize(
    "label,transport", _failures(), ids=lambda v: v if isinstance(v, str) else ""
)
def test_the_reader_never_raises(label: str, transport: httpx.MockTransport):
    reader = FiddlerSpanReader(
        base_url="https://tenant.example.invalid",
        api_key="fks_x",
        application_id=APP,
        transport=transport,
    )
    outcome = reader.query(**WINDOW)
    assert outcome.status, label
    assert isinstance(outcome.spans, tuple)
    # And the paging walk swallows the same failures.
    assert list(reader.iter_spans(**WINDOW)) == []


@pytest.mark.parametrize(
    "label,transport", _failures(), ids=lambda v: v if isinstance(v, str) else ""
)
def test_the_pipeline_never_raises_when_fiddler_fails(label: str, transport: httpx.MockTransport):
    reader = FiddlerSpanReader(
        base_url="https://tenant.example.invalid",
        api_key="fks_x",
        application_id=APP,
        transport=transport,
    )
    pipeline = FiddlerMeasurementPipeline(reader, None, submit=False)
    outcomes, summary = pipeline.run(**WINDOW)
    assert outcomes == (), label
    assert summary.submitted == 0


@pytest.mark.parametrize(
    "label,transport", _failures(), ids=lambda v: v if isinstance(v, str) else ""
)
def test_the_pipeline_never_raises_when_neomundi_fails(label: str, transport: httpx.MockTransport):
    pipeline = FiddlerMeasurementPipeline(
        FiddlerSpanReader(), _neomundi_client(transport), submit=True, application_id=APP
    )
    outcome = pipeline.measure_span(_span())
    assert outcome.status, label
    assert outcome.submitted in (True, False)


@pytest.mark.parametrize(
    "label,transport", _failures(), ids=lambda v: v if isinstance(v, str) else ""
)
def test_the_score_writer_never_raises(label: str, transport: httpx.MockTransport):
    payload = json.loads((FIXTURES / "govern_complete_allow.json").read_text(encoding="utf-8"))
    payload = {k: v for k, v in payload.items() if not k.startswith("_fixture_")}
    result = _neomundi_client(
        httpx.MockTransport(lambda r: httpx.Response(200, json=payload))
    ).govern(token_count=14, latency_ms=1.0)
    writer = FiddlerScoreWriter(
        base_url="https://tenant.example.invalid",
        api_key="fks_x",
        application_id=APP,
        transport=transport,
    )
    outcome = writer.write(result, "a1b2c3d4e5f60718")
    assert outcome.status, label
    assert outcome.written in (True, False)


def test_a_whole_run_survives_fiddler_answering_well_and_neomundi_answering_badly():
    """The realistic bad day: telemetry reads fine, measurement does not."""
    reader = FiddlerSpanReader(
        base_url="https://tenant.example.invalid",
        api_key="fks_x",
        application_id=APP,
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json=query_response([span_payload()]))
        ),
    )
    pipeline = FiddlerMeasurementPipeline(
        reader,
        _neomundi_client(httpx.MockTransport(lambda r: httpx.Response(500, text="boom"))),
        submit=True,
        application_id=APP,
    )
    outcomes, summary = pipeline.run(**WINDOW)
    assert len(outcomes) == 1
    assert summary.failed == 1
    assert summary.submitted == 0
    assert outcomes[0].error_type

"""``confirm()``: turning ``queued`` into ``persisted``, or into a named reason.

Criteria C2 to C7 of mission e31 (neomundi-devrel #124). The server is a
mock transport answering ``GET /api/public/v3/scores`` in the shape
``langfuse`` 5.2.0 parses; the assertions read the outcome and the
requests on the wire, never the bridge's internals.

The live half -- a real Langfuse server, run locally with no account --
is ``qualify_local.py`` and its evidence file.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
from conftest import Recorder, make_langfuse, measure

from langfuse_neomundi import (
    CONFIRM_OUTCOMES,
    DIVERGENT,
    DRY_RUN,
    NOT_CONFIRMABLE,
    NOT_CONFIRMED_READ_FAILED,
    NOT_PERSISTED,
    NOT_WRITTEN_UNSUPPORTED_INPUT,
    PERSISTED,
    QUEUED,
    NeoMundiLangfuseBridge,
)

READ_PATH = "/api/public/v3/scores"
FAST = {"timeout_s": 0.3, "interval_s": 0.05}


def _row(score_id: str, name: str, value: Any, data_type: str) -> dict[str, Any]:
    return {
        "id": score_id,
        "projectId": "p",
        "name": name,
        "value": value,
        "dataType": data_type,
        "source": "API",
        "timestamp": "2026-12-02T00:00:00Z",
        "environment": "default",
        "createdAt": "2026-12-02T00:00:00Z",
        "updatedAt": "2026-12-02T00:00:00Z",
    }


def _server(rows_for: Callable[[list[str]], list[dict[str, Any]]]):
    """Ingestion accepted; reads answer with ``rows_for(requested ids)``."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET" and request.url.path.endswith(READ_PATH):
            ids = request.url.params.get("id", "").split(",")
            return httpx.Response(200, json={"data": rows_for(ids), "meta": {"limit": 100}})
        return httpx.Response(200, json={})

    return handler


def _rows(outcome, *, skip: tuple[str, ...] = (), alter: dict[str, Any] | None = None):
    alter = alter or {}
    out = []
    for s in outcome.scores:
        if s.name in skip:
            continue
        out.append(_row(s.score_id, s.name, alter.get(s.name, s.value), s.data_type))
    return out


def _written(handler_factory, trace_id, recorder=None):
    """Write once through a bridge whose server is built from the outcome."""
    holder: dict[str, Any] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        return handler_factory(holder["outcome"])(request)

    langfuse = make_langfuse(handler, recorder=recorder)
    bridge = NeoMundiLangfuseBridge(langfuse)
    holder["outcome"] = bridge.write(measure(), trace_id=trace_id)
    assert holder["outcome"].status == QUEUED
    return bridge, holder["outcome"], langfuse


def test_every_planned_id_back_with_its_value_is_persisted(trace_id):
    bridge, outcome, lf = _written(lambda o: _server(lambda ids: _rows(o)), trace_id)
    confirmed = bridge.confirm(outcome, **FAST)
    lf.shutdown()
    assert confirmed.status == PERSISTED
    assert confirmed.confirmed
    assert set(confirmed.persisted) == {s.name for s in outcome.scores}
    assert confirmed.missing == () and confirmed.divergent == ()
    assert confirmed.request_id == outcome.request_id


def test_the_read_is_by_the_bridges_own_ids_and_never_mutates(trace_id):
    """C2 + C7: the query names the planned ids and the trace; only GETs."""
    recorder = Recorder()
    bridge, outcome, lf = _written(
        lambda o: _server(lambda ids: _rows(o)), trace_id, recorder=recorder
    )
    lf.flush()
    before = recorder.count
    bridge.confirm(outcome, flush=False, **FAST)
    lf.shutdown()
    reads = recorder.requests[before:]
    reads = [r for r in reads if r.url.path.endswith(READ_PATH)]
    assert reads, "confirm() never read the server"
    for r in reads:
        assert r.method == "GET"
        assert set(r.url.params["id"].split(",")) == {s.score_id for s in outcome.scores}
        assert r.url.params["traceId"] == trace_id
    others = [
        r
        for r in recorder.requests[before:]
        if not r.url.path.endswith(READ_PATH) and "/otel/" not in r.url.path
    ]
    assert others == [], [f"{r.method} {r.url.path}" for r in others]


def test_a_same_named_score_from_someone_else_does_not_count(trace_id):
    """C2: a score called ``neomundi.measurement`` with another id is not ours."""

    def rows(o):
        foreign = [_row("someone-elses-id", s.name, s.value, s.data_type) for s in o.scores]
        return lambda ids: [r for r in foreign if r["id"] in ids]

    bridge, outcome, lf = _written(lambda o: _server(rows(o)), trace_id)
    confirmed = bridge.confirm(outcome, **FAST)
    lf.shutdown()
    assert confirmed.status == NOT_PERSISTED
    assert set(confirmed.missing) == {s.name for s in outcome.scores}


def test_an_id_back_with_another_value_is_divergent_never_persisted(trace_id):
    """C3: Langfuse upserts on the id, so an overwrite is visible here."""
    bridge, outcome, lf = _written(
        lambda o: _server(
            lambda ids: _rows(
                o, alter={"neomundi.measurement": "partial", o.scores[0].name: 0.123456}
            )
        ),
        trace_id,
    )
    confirmed = bridge.confirm(outcome, **FAST)
    lf.shutdown()
    assert confirmed.status == DIVERGENT
    assert not confirmed.confirmed
    assert set(confirmed.divergent) == {"neomundi.measurement", outcome.scores[0].name}


def test_ids_missing_at_the_deadline_are_not_persisted_and_named(trace_id):
    """C4"""
    bridge, outcome, lf = _written(
        lambda o: _server(lambda ids: _rows(o, skip=("neomundi.measurement",))), trace_id
    )
    confirmed = bridge.confirm(outcome, **FAST)
    lf.shutdown()
    assert confirmed.status == NOT_PERSISTED
    assert confirmed.missing == ("neomundi.measurement",)
    assert confirmed.reads >= 2, "it must poll, Langfuse ingests asynchronously"
    assert "not yet ingested" in confirmed.reason


def test_late_ingestion_is_waited_for(trace_id):
    """The defect the 2026-11-26 E2 probe had: stopping at the first score."""
    calls = {"n": 0}

    def rows(o):
        def answer(ids):
            calls["n"] += 1
            return _rows(o)[: calls["n"]]

        return answer

    bridge, outcome, lf = _written(lambda o: _server(rows(o)), trace_id)
    confirmed = bridge.confirm(outcome, timeout_s=5, interval_s=0.01)
    lf.shutdown()
    assert confirmed.status == PERSISTED
    assert confirmed.reads == len(outcome.scores)


def _status(code: int):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(code, json={"message": "nope"})

    return handler


def _raise(exc_type):
    def handler(request: httpx.Request) -> httpx.Response:
        raise exc_type("simulated", request=request)

    return handler


READ_FAILURES = {
    "401 unauthorised": _status(401),
    "429 rate limited": _status(429),
    "500 server error": _status(500),
    "network unreachable": _raise(httpx.ConnectError),
    "timeout": _raise(httpx.ReadTimeout),
    "unparseable body": lambda request: httpx.Response(200, content=b"<html>"),
}


@pytest.mark.parametrize("name", list(READ_FAILURES))
def test_a_failed_read_never_reaches_the_host(name, trace_id):
    """C5: at least four distinct API failures; nothing raises."""
    failing = READ_FAILURES[name]

    def factory(o):
        ok = _server(lambda ids: _rows(o))

        def handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith(READ_PATH):
                return failing(request)
            return ok(request)

        return handler

    bridge, outcome, lf = _written(factory, trace_id)
    confirmed = bridge.confirm(outcome, **FAST)
    lf.shutdown()
    assert confirmed.status == NOT_CONFIRMED_READ_FAILED
    assert confirmed.error_type
    assert "nope" not in (confirmed.reason or "")
    assert confirmed.persisted == ()


class ExplodingApi:
    """A client whose every method raises: flush, read, everything."""

    def get_current_trace_id(self):
        return "0" * 32

    def create_score(self, **kwargs):
        return None

    def flush(self):
        raise RuntimeError("flush exploded")


def test_an_exploding_client_still_returns_an_outcome(trace_id):
    bridge = NeoMundiLangfuseBridge(ExplodingApi())
    outcome = bridge.write(measure(), trace_id=trace_id)
    assert outcome.status == QUEUED
    confirmed = bridge.confirm(outcome, **FAST)
    assert confirmed.status == NOT_CONFIRMED_READ_FAILED
    assert confirmed.error_type == "RuntimeError"


def test_raise_errors_true_does_raise(trace_id):
    bridge = NeoMundiLangfuseBridge(ExplodingApi(), raise_errors=True)
    outcome = bridge.write(measure(), trace_id=trace_id)
    with pytest.raises(RuntimeError):
        bridge.confirm(outcome, **FAST)


def test_a_dry_run_is_not_confirmable_and_opens_no_socket(trace_id):
    """C6"""
    recorder = Recorder()
    langfuse = make_langfuse(recorder=recorder)
    bridge = NeoMundiLangfuseBridge(langfuse, dry_run=True)
    outcome = bridge.write(measure(), trace_id=trace_id)
    assert outcome.status == DRY_RUN
    confirmed = bridge.confirm(outcome, **FAST)
    assert confirmed.status == NOT_CONFIRMABLE
    assert confirmed.reads == 0
    assert recorder.count == 0


@pytest.mark.parametrize("bad", ["not-an-outcome", None, 42])
def test_a_refusal_or_garbage_is_not_confirmable_and_opens_no_socket(bad, trace_id):
    """C6"""
    recorder = Recorder()
    langfuse = make_langfuse(recorder=recorder)
    bridge = NeoMundiLangfuseBridge(langfuse)
    refused = bridge.write(object(), trace_id=trace_id)
    assert refused.status == NOT_WRITTEN_UNSUPPORTED_INPUT
    for candidate in (refused, bad):
        assert bridge.confirm(candidate, **FAST).status == NOT_CONFIRMABLE
    langfuse.shutdown()
    assert recorder.count == 0


def test_the_vocabulary_is_closed():
    assert CONFIRM_OUTCOMES == (
        PERSISTED,
        NOT_PERSISTED,
        DIVERGENT,
        NOT_CONFIRMED_READ_FAILED,
        NOT_CONFIRMABLE,
    )

"""The read path: the request body sent, the envelope read, the paging walked."""

from __future__ import annotations

import json

import httpx
from conftest import query_response, span_payload

from fiddler_neomundi import FiddlerSpanReader, span_type_filter
from fiddler_neomundi.reader import (
    MAX_PAGE_SIZE,
    READ_HTTP_ERROR,
    READ_MALFORMED_BODY,
    READ_NOT_CONFIGURED,
    READ_OK,
    READ_TRANSPORT_ERROR,
    SPANS_QUERY_PATH,
)

WINDOW = {"start_time": "2026-12-27T00:00:00Z", "end_time": "2026-12-28T00:00:00Z"}
APP = "550e8400-e29b-41d4-a716-446655440000"


def _reader(transport: httpx.MockTransport) -> FiddlerSpanReader:
    return FiddlerSpanReader(
        base_url="https://tenant.example.invalid",
        api_key="fks_not_a_real_key",
        application_id=APP,
        transport=transport,
    )


def test_the_request_goes_to_the_documented_path_with_the_documented_body(
    fiddler_transport, recorder
):
    reader = _reader(fiddler_transport(query_response([span_payload()])))
    outcome = reader.query(**WINDOW)
    assert outcome.ok
    assert len(recorder) == 1
    request = recorder[0]
    assert request.url.path == SPANS_QUERY_PATH
    assert request.method == "POST"
    body = json.loads(request.content)
    assert body["application_id"] == APP
    assert body["start_time"] == WINDOW["start_time"]
    assert body["end_time"] == WINDOW["end_time"]
    assert body["ordering"] == "-start_time"
    assert body["filter"] == span_type_filter("llm")


def test_the_key_travels_as_a_bearer_token_and_appears_nowhere_else(fiddler_transport, recorder):
    reader = _reader(fiddler_transport(query_response([])))
    outcome = reader.query(**WINDOW)
    assert recorder[0].headers["authorization"].startswith("Bearer ")
    # 🔴 Criterion 8: no key in any outcome, reason or repr.
    assert "fks_" not in repr(outcome)
    assert "fks_" not in json.dumps(
        {"status": outcome.status, "reason": outcome.reason}, default=str
    )


def test_page_size_is_clamped_to_the_published_bound(fiddler_transport, recorder):
    reader = _reader(fiddler_transport(query_response([])))
    reader.query(**WINDOW, page_size=10_000)
    assert json.loads(recorder[0].content)["page_size"] == MAX_PAGE_SIZE


def test_offset_is_clamped_and_never_negative(fiddler_transport, recorder):
    reader = _reader(fiddler_transport(query_response([])))
    reader.query(**WINDOW, offset=-5)
    assert json.loads(recorder[0].content)["offset"] == 0
    reader.query(**WINDOW, offset=99_999)
    assert json.loads(recorder[1].content)["offset"] == 10_000


def test_several_span_types_become_one_in_rule(fiddler_transport, recorder):
    reader = _reader(fiddler_transport(query_response([])))
    reader.query(**WINDOW, span_types=("llm", "tool"))
    body = json.loads(recorder[0].content)
    assert body["filter"]["rules"][0]["operator"] == "IN"
    assert body["filter"]["rules"][0]["value"] == ["llm", "tool"]


def test_no_filter_is_sent_when_no_span_type_is_asked_for(fiddler_transport, recorder):
    reader = _reader(fiddler_transport(query_response([])))
    reader.query(**WINDOW, span_types=None)
    assert "filter" not in json.loads(recorder[0].content)


def test_an_unreadable_row_is_counted_and_named_not_dropped_in_silence(fiddler_transport):
    broken = span_payload()
    del broken["span_id"]
    reader = _reader(fiddler_transport(query_response([span_payload(), broken, 42])))
    outcome = reader.query(**WINDOW)
    assert outcome.ok
    assert len(outcome.spans) == 1
    assert outcome.unreadable_rows == 2


def test_an_empty_page_is_a_success_not_an_error(fiddler_transport):
    reader = _reader(fiddler_transport(query_response([])))
    outcome = reader.query(**WINDOW)
    assert outcome.status == READ_OK
    assert outcome.spans == ()


def test_a_reader_with_no_address_calls_nothing_and_says_so():
    reader = FiddlerSpanReader()
    outcome = reader.query(**WINDOW)
    assert outcome.status == READ_NOT_CONFIGURED
    assert "nothing was invented" in outcome.reason


def test_a_reader_with_no_application_id_calls_nothing(fiddler_transport, recorder):
    reader = FiddlerSpanReader(
        base_url="https://tenant.example.invalid",
        api_key="fks_x",
        transport=fiddler_transport(query_response([])),
    )
    outcome = reader.query(**WINDOW)
    assert outcome.status == READ_NOT_CONFIGURED
    assert recorder == []


def test_every_documented_http_failure_becomes_an_outcome_with_fiddlers_own_meaning(
    fiddler_transport,
):
    expected = {
        401: "did not accept the key",
        403: "not allowed",
        404: "no such application",
        429: "rate limited",
        500: "server error",
    }
    for status, fragment in expected.items():
        reader = _reader(fiddler_transport({}, status_code=status))
        outcome = reader.query(**WINDOW)
        assert outcome.status == READ_HTTP_ERROR, status
        assert outcome.http_status == status
        assert fragment in outcome.reason, status


def test_a_transport_failure_becomes_an_outcome_and_never_an_exception(fiddler_transport):
    reader = _reader(fiddler_transport(raise_on_call=httpx.ConnectError("no route to host")))
    outcome = reader.query(**WINDOW)
    assert outcome.status == READ_TRANSPORT_ERROR
    assert outcome.error_type == "ConnectError"


def test_a_body_that_is_not_json_becomes_an_outcome(fiddler_transport):
    reader = _reader(fiddler_transport(text="<html>gateway</html>"))
    outcome = reader.query(**WINDOW)
    assert outcome.status == READ_MALFORMED_BODY


def test_a_json_body_without_the_envelope_becomes_an_outcome(fiddler_transport):
    for body in ({}, {"data": 1}, {"data": {"items": "nope"}}, [1, 2, 3], "text"):
        reader = _reader(fiddler_transport(body))
        outcome = reader.query(**WINDOW)
        assert outcome.status == READ_MALFORMED_BODY, body


def test_data_items_absent_is_read_as_an_empty_page(fiddler_transport):
    reader = _reader(fiddler_transport({"data": {"page_size": 50}}))
    outcome = reader.query(**WINDOW)
    assert outcome.status == READ_OK
    assert outcome.spans == ()


def test_iter_spans_walks_pages_until_a_short_one(fiddler_transport, recorder):
    full = query_response([span_payload(span_id=f"s{i:016x}") for i in range(2)], page_size=2)
    short = query_response([span_payload(span_id="last")], page_size=2)
    reader = _reader(fiddler_transport(responses=[full, short]))
    spans = list(reader.iter_spans(**WINDOW, page_size=2))
    assert len(spans) == 3
    assert [json.loads(r.content)["offset"] for r in recorder] == [0, 2]


def test_iter_spans_stops_at_max_spans_without_reading_further(fiddler_transport):
    page = query_response([span_payload(span_id=f"s{i:016x}") for i in range(5)], page_size=5)
    reader = _reader(fiddler_transport(responses=[page, page, page]))
    spans = list(reader.iter_spans(**WINDOW, page_size=5, max_spans=3))
    assert len(spans) == 3


def test_iter_spans_stops_on_the_first_failure_rather_than_looping(fiddler_transport, recorder):
    reader = _reader(fiddler_transport({}, status_code=500))
    assert list(reader.iter_spans(**WINDOW)) == []
    assert len(recorder) == 1


def test_the_reader_closes_only_the_client_it_owns():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})))
    reader = FiddlerSpanReader(http_client=client, application_id=APP)
    reader.close()
    assert not client.is_closed
    client.close()

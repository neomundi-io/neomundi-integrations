"""The pipeline: what gets submitted, what does not, and what it costs."""

from __future__ import annotations

import json

import httpx
from conftest import REMOVE, query_response, span_payload

from fiddler_neomundi import FiddlerMeasurementPipeline, FiddlerSpan, FiddlerSpanReader
from fiddler_neomundi.extract import NOT_MEASURABLE_NOT_LLM, TOKEN_SOURCE_TOTAL
from fiddler_neomundi.measure import (
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_NO_CLIENT,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    SKIPPED_SAMPLING,
    SUBMITTED,
)

WINDOW = {"start_time": "2026-12-27T00:00:00Z", "end_time": "2026-12-28T00:00:00Z"}
APP = "550e8400-e29b-41d4-a716-446655440000"


def _span(**overrides) -> FiddlerSpan:
    span = FiddlerSpan.from_payload(span_payload(**overrides))
    assert span is not None
    return span


def _reader(transport) -> FiddlerSpanReader:
    return FiddlerSpanReader(
        base_url="https://tenant.example.invalid",
        api_key="fks_not_a_real_key",
        application_id=APP,
        transport=transport,
    )


# ------------------------------------------------------------ submitting ---


def test_a_measurable_span_is_submitted_and_carries_a_request_id(neomundi_client):
    pipeline = FiddlerMeasurementPipeline(
        FiddlerSpanReader(), neomundi_client, submit=True, application_id=APP
    )
    outcome = pipeline.measure_span(_span())
    assert outcome.status == SUBMITTED
    assert outcome.submitted is True
    assert outcome.request_id
    assert outcome.token_count == 14
    assert outcome.token_source == TOKEN_SOURCE_TOTAL
    assert outcome.measurement_version
    assert outcome.result is not None


def test_the_latency_submitted_is_the_hosts_call_not_the_measurements(neomundi_client):
    calls: list[dict] = []

    def capture(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content))
        return httpx.Response(200, json={})

    pipeline = FiddlerMeasurementPipeline(
        FiddlerSpanReader(), neomundi_client, submit=True, application_id=APP
    )
    pipeline.measure_span(_span(duration=412_000_000))
    assert pipeline.last_outcome is not None
    assert pipeline.last_outcome.latency_ms == 412.0
    assert calls == []  # the NeoMundi client has its own mock transport


def test_the_token_source_provenance_reaches_the_submitted_metadata(neomundi_payload):
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=neomundi_payload)

    from neomundi import NeoMundiClient

    client = NeoMundiClient(
        api_key="ct_test_fiddler",
        base_url="https://example.invalid",
        transport=httpx.MockTransport(handler),
    )
    pipeline = FiddlerMeasurementPipeline(
        FiddlerSpanReader(), client, submit=True, application_id=APP
    )
    pipeline.measure_span(_span())
    assert seen, "the measurement API was called"
    metadata = seen[0].get("metadata") or {}
    assert metadata["token_source"] == TOKEN_SOURCE_TOTAL
    assert metadata["source"] == "fiddler"
    assert metadata["fiddler_span_id"] == "a1b2c3d4e5f60718"
    assert metadata["fiddler_application_id"] == APP


def test_the_rag_context_is_sent_only_when_asked_for(neomundi_payload):
    seen: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=neomundi_payload)

    from neomundi import NeoMundiClient

    def build():
        return NeoMundiClient(
            api_key="ct_test_fiddler",
            base_url="https://example.invalid",
            transport=httpx.MockTransport(handler),
        )

    span = _span(span_attributes={"gen_ai.llm.context": "user: hi"})
    FiddlerMeasurementPipeline(
        FiddlerSpanReader(), build(), submit=True, application_id=APP
    ).measure_span(span)
    without = seen[-1]
    FiddlerMeasurementPipeline(
        FiddlerSpanReader(), build(), submit=True, application_id=APP, send_rag_context=True
    ).measure_span(span)
    with_context = seen[-1]
    assert "rag_context" not in without or not without.get("rag_context")
    assert with_context.get("rag_context") == ["user: hi"]


# ----------------------------------------------------------- not billing ---


def test_submit_false_opens_no_neomundi_socket_and_still_reports_measurability():
    pipeline = FiddlerMeasurementPipeline(FiddlerSpanReader(), None, submit=False)
    outcome = pipeline.measure_span(_span())
    assert outcome.status == NOT_SUBMITTED_LOCAL_ONLY
    assert outcome.submitted is False
    assert outcome.token_count == 14
    assert "nothing left the process" in outcome.reason


def test_submit_true_with_no_client_submits_nothing_and_says_which_is_missing():
    pipeline = FiddlerMeasurementPipeline(FiddlerSpanReader(), None, submit=True)
    outcome = pipeline.measure_span(_span())
    assert outcome.status == NOT_SUBMITTED_NO_CLIENT
    assert "no NeoMundi client" in outcome.reason


def test_sampling_at_zero_opens_no_socket_and_bills_nothing(neomundi_client):
    pipeline = FiddlerMeasurementPipeline(
        FiddlerSpanReader(), neomundi_client, submit=True, sample_rate=0.0
    )
    outcome = pipeline.measure_span(_span())
    assert outcome.status == SKIPPED_SAMPLING
    assert outcome.submitted is False


def test_sampling_is_deterministic_in_the_fiddler_trace_id(neomundi_client):
    """The same window sampled twice selects the same traces."""
    traces = [f"{i:032x}" for i in range(200)]

    def selected() -> list[str]:
        pipeline = FiddlerMeasurementPipeline(
            FiddlerSpanReader(), neomundi_client, submit=False, sample_rate=0.3
        )
        chosen = []
        for trace in traces:
            outcome = pipeline.measure_span(_span(trace_id=trace))
            if outcome.status != SKIPPED_SAMPLING:
                chosen.append(trace)
        return chosen

    first = selected()
    assert first == selected()
    # A rate of 0.3 must actually exclude some and keep some.
    assert 0 < len(first) < len(traces)


def test_a_refused_span_costs_nothing_and_names_its_refusal(neomundi_client):
    pipeline = FiddlerMeasurementPipeline(FiddlerSpanReader(), neomundi_client, submit=True)
    outcome = pipeline.measure_span(_span(span_type="tool"))
    assert outcome.status == NOT_MEASURABLE_NOT_LLM
    assert outcome.submitted is False
    assert outcome.request_id is None


# ------------------------------------------------------------- failures ----


def test_a_measurement_api_failure_is_an_outcome_and_the_host_is_untouched(
    failing_neomundi_client,
):
    for status in (401, 402, 429, 500, 503):
        pipeline = FiddlerMeasurementPipeline(
            FiddlerSpanReader(), failing_neomundi_client(status), submit=True
        )
        outcome = pipeline.measure_span(_span())
        assert outcome.status == NOT_SUBMITTED_TRANSPORT_ERROR, status
        assert outcome.error_type, status
        assert outcome.submitted is False


def test_a_broken_span_object_cannot_raise_out_of_measure_span():
    class Exploding:
        span_id = "x"
        trace_id = "y"

        def __getattr__(self, name):
            raise RuntimeError("boom")

    pipeline = FiddlerMeasurementPipeline(FiddlerSpanReader(), None, submit=False)
    outcome = pipeline.measure_span(Exploding())  # type: ignore[arg-type]
    assert outcome.status == NOT_SUBMITTED_TRANSPORT_ERROR
    assert outcome.error_type == "RuntimeError"


def test_a_callers_callback_cannot_break_the_run():
    def explode(outcome):
        raise ValueError("callback")

    pipeline = FiddlerMeasurementPipeline(
        FiddlerSpanReader(), None, submit=False, on_outcome=explode
    )
    assert pipeline.measure_span(_span()).status == NOT_SUBMITTED_LOCAL_ONLY


# --------------------------------------------------------------- the run ---


def test_run_walks_the_window_and_returns_one_outcome_per_span(fiddler_transport, neomundi_client):
    page = query_response(
        [
            span_payload(span_id="0000000000000001"),
            span_payload(span_id="0000000000000002", span_type="tool"),
            span_payload(
                span_id="0000000000000003",
                span_attributes={
                    "gen_ai.usage.total_tokens": REMOVE,
                    "gen_ai.usage.input_tokens": REMOVE,
                    "gen_ai.usage.output_tokens": REMOVE,
                },
                semantic_mapping={},
            ),
        ],
        page_size=50,
    )
    pipeline = FiddlerMeasurementPipeline(
        _reader(fiddler_transport(page)), neomundi_client, submit=True, application_id=APP
    )
    outcomes, summary = pipeline.run(**WINDOW)
    assert len(outcomes) == 3
    assert summary.spans_read == 3
    assert summary.submitted == 1
    assert summary.refused == 2
    assert summary.billed_observations == 1
    assert set(summary.refusal_counts) == {
        "not_measurable_not_an_llm_span",
        "not_measurable_no_token_count",
    }


def test_run_reports_a_read_failure_instead_of_pretending_the_window_was_empty(
    fiddler_transport, neomundi_client
):
    pipeline = FiddlerMeasurementPipeline(
        _reader(fiddler_transport({}, status_code=403)), neomundi_client, submit=True
    )
    outcomes, summary = pipeline.run(**WINDOW)
    assert outcomes == ()
    assert summary.read_statuses == ("http_error",)
    assert summary.submitted == 0


def test_run_counts_unreadable_rows_in_its_summary(fiddler_transport, neomundi_client):
    broken = span_payload()
    del broken["trace_id"]
    pipeline = FiddlerMeasurementPipeline(
        _reader(fiddler_transport(query_response([broken]))), neomundi_client, submit=True
    )
    _, summary = pipeline.run(**WINDOW)
    assert summary.unreadable_rows == 1
    assert summary.spans_read == 0


def test_measure_spans_works_on_spans_already_in_hand(neomundi_client):
    pipeline = FiddlerMeasurementPipeline(
        FiddlerSpanReader(), neomundi_client, submit=True, application_id=APP
    )
    outcomes, summary = pipeline.measure_spans([_span(), _span(span_type="chain")])
    assert summary.submitted == 1
    assert summary.refused == 1
    assert len(outcomes) == 2


def test_outcomes_accumulate_and_last_outcome_is_the_last_one():
    pipeline = FiddlerMeasurementPipeline(FiddlerSpanReader(), None, submit=False)
    pipeline.measure_span(_span(span_id="0000000000000001"))
    pipeline.measure_span(_span(span_id="0000000000000002"))
    assert [o.span_id for o in pipeline.outcomes] == [
        "0000000000000001",
        "0000000000000002",
    ]
    assert pipeline.last_outcome is not None
    assert pipeline.last_outcome.span_id == "0000000000000002"


def test_no_key_appears_in_any_outcome(neomundi_client):
    pipeline = FiddlerMeasurementPipeline(
        _reader(
            httpx.MockTransport(
                lambda r: httpx.Response(200, json=query_response([span_payload()]))
            )
        ),
        neomundi_client,
        submit=True,
        application_id=APP,
    )
    outcomes, _ = pipeline.run(**WINDOW)
    blob = repr(outcomes)
    assert "fks_" not in blob
    assert "ct_test_fiddler" not in blob

"""The write-back: what reaches a Fiddler span, and -- above all -- what does not."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
from conftest import bulk_response, span_payload
from neomundi import COVERAGE_SIGNALS, NeoMundiClient

from fiddler_neomundi import (
    ANNOTATOR_ID,
    SCORE_PREFIX,
    SUMMARY_SCORE,
    FiddlerMeasurementPipeline,
    FiddlerScoreWriter,
    FiddlerSpan,
    FiddlerSpanReader,
    plan_scores,
)
from fiddler_neomundi.reader import SCORES_BULK_PATH
from fiddler_neomundi.scores import (
    NOT_WRITTEN_DRY_RUN,
    NOT_WRITTEN_HTTP_ERROR,
    NOT_WRITTEN_NOT_CONFIGURED,
    NOT_WRITTEN_NOTHING_TO_WRITE,
    NOT_WRITTEN_TRANSPORT_ERROR,
    NOT_WRITTEN_UNSUPPORTED_INPUT,
    WRITTEN,
)

FIXTURES = Path(__file__).parent / "fixtures"
APP = "550e8400-e29b-41d4-a716-446655440000"
SPAN_ID = "a1b2c3d4e5f60718"


def _result(fixture: str):
    """A real GovernResult, parsed by the SDK from a fixture payload."""
    payload = json.loads((FIXTURES / fixture).read_text(encoding="utf-8"))
    payload = {k: v for k, v in payload.items() if not k.startswith("_fixture_")}
    client = NeoMundiClient(
        api_key="ct_test_fiddler",
        base_url="https://example.invalid",
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=payload)),
    )
    return client.govern(token_count=14, latency_ms=1.0)


@pytest.fixture
def complete():
    return _result("govern_complete_allow.json")


@pytest.fixture
def partial():
    return _result("govern_partial_derived.json")


# ------------------------------------------------------------- planning ---


def test_a_complete_measurement_plans_one_score_per_signal_plus_a_summary(complete):
    scores, written, withheld = plan_scores(complete, SPAN_ID)
    assert written == COVERAGE_SIGNALS
    assert withheld == {}
    assert len(scores) == len(COVERAGE_SIGNALS) + 1
    assert scores[-1].name == SUMMARY_SCORE
    assert all(s.span_id == SPAN_ID for s in scores)


def test_a_signal_the_server_did_not_declare_measured_gets_no_numeric_score(partial):
    """🔴 The rule that matters: a conventional value is never transported."""
    scores, written, withheld = plan_scores(partial, SPAN_ID)
    assert set(withheld) == {"factual_hallucination_score", "semantic_instability_score"}
    numeric_names = {s.name for s in scores if s.score_type == "numeric"}
    assert f"{SCORE_PREFIX}.factual_hallucination_score" not in numeric_names
    assert f"{SCORE_PREFIX}.semantic_instability_score" not in numeric_names
    # ...even though the fixture still carries a number for both.
    assert partial.quality.factual_hallucination_score is not None


def test_each_withheld_signal_carries_the_servers_own_reason(partial):
    _, _, withheld = plan_scores(partial, SPAN_ID)
    assert "evaluator_unavailable" in withheld["factual_hallucination_score"]
    assert "evaluator_timeout" in withheld["semantic_instability_score"]


def test_the_summary_is_always_planned_even_when_every_signal_is_withheld(partial):
    scores, _, _ = plan_scores(partial, SPAN_ID)
    summary = [s for s in scores if s.name == SUMMARY_SCORE]
    assert len(summary) == 1
    assert summary[0].score_type == "categorical"
    assert summary[0].label == "partial"


def test_the_summary_metadata_names_what_was_written_and_what_was_withheld(partial):
    scores, _, _ = plan_scores(partial, SPAN_ID)
    metadata = scores[-1].metadata
    assert "factual_hallucination_score" in metadata["signals_withheld"]
    assert "stability_score" in metadata["signals_written"]
    assert metadata["decision"]
    assert metadata["missing_required_signals"]


def test_a_withheld_signal_is_legible_as_withheld_rather_than_simply_absent(partial):
    scores, _, withheld = plan_scores(partial, SPAN_ID)
    summary = scores[-1]
    # The dashboard reader must be able to tell "not measured" from "no row".
    assert json.loads(summary.metadata["signals_withheld"]).keys() == withheld.keys()


def test_every_payload_declares_source_code_and_an_annotator(complete):
    scores, _, _ = plan_scores(complete, SPAN_ID)
    for score in scores:
        payload = score.as_payload()
        assert payload["source"] == "code"
        assert payload["annotator_id"] == ANNOTATOR_ID
        assert payload["span_id"] == SPAN_ID
        assert payload["config_name"] == payload["name"]


def test_no_payload_carries_an_id_so_fiddlers_deterministic_upsert_applies(complete):
    scores, _, _ = plan_scores(complete, SPAN_ID)
    assert all("id" not in s.as_payload() for s in scores)


def test_metadata_is_a_flat_string_to_string_map_as_fiddler_requires(complete):
    scores, _, _ = plan_scores(complete, SPAN_ID)
    for score in scores:
        metadata = score.as_payload().get("metadata", {})
        assert all(isinstance(k, str) for k in metadata)
        assert all(isinstance(v, str) for v in metadata.values()), score.name


def test_the_request_id_travels_on_every_row_so_a_trace_links_to_signed_proof(complete):
    scores, _, _ = plan_scores(complete, SPAN_ID)
    for score in scores:
        assert score.metadata["neomundi_request_id"] == complete.request_id


def test_no_prompt_or_completion_ever_reaches_a_score(complete):
    scores, _, _ = plan_scores(complete, SPAN_ID)
    blob = json.dumps([s.as_payload() for s in scores], default=str)
    assert "Capital of France" not in blob
    assert "Paris." not in blob


# -------------------------------------------------------------- writing ---


def _writer(transport, **kwargs) -> FiddlerScoreWriter:
    return FiddlerScoreWriter(
        base_url="https://tenant.example.invalid",
        api_key="fks_not_a_real_key",
        application_id=APP,
        transport=transport,
        **kwargs,
    )


def test_a_write_posts_to_the_documented_bulk_path(fiddler_transport, recorder, complete):
    writer = _writer(fiddler_transport(bulk_response(6)))
    outcome = writer.write(complete, SPAN_ID)
    assert outcome.status == WRITTEN
    assert outcome.created == 6
    assert recorder[0].url.path == SCORES_BULK_PATH
    body = json.loads(recorder[0].content)
    assert body["application_id"] == APP
    assert len(body["scores"]) == 6


def test_the_bulk_request_never_exceeds_the_published_hundred_item_bound(
    fiddler_transport, recorder, complete
):
    writer = _writer(fiddler_transport(bulk_response(6)))
    writer.write(complete, SPAN_ID)
    assert len(json.loads(recorder[0].content)["scores"]) <= 100


def test_dry_run_builds_every_row_and_sends_none(fiddler_transport, recorder, complete):
    writer = _writer(fiddler_transport(bulk_response(6)), dry_run=True)
    outcome = writer.write(complete, SPAN_ID)
    assert outcome.status == NOT_WRITTEN_DRY_RUN
    assert len(outcome.planned) == len(COVERAGE_SIGNALS) + 1
    assert recorder == []


def test_a_writer_with_no_address_writes_nothing_and_says_so(complete):
    outcome = FiddlerScoreWriter(application_id=APP).write(complete, SPAN_ID)
    assert outcome.status == NOT_WRITTEN_NOT_CONFIGURED
    assert outcome.planned  # it still shows what it WOULD write


def test_an_input_that_is_not_a_measurement_writes_nothing_and_invents_nothing(
    fiddler_transport, recorder
):
    writer = _writer(fiddler_transport(bulk_response(1)))
    outcome = writer.write({"not": "a measurement"}, SPAN_ID)
    assert outcome.status == NOT_WRITTEN_UNSUPPORTED_INPUT
    assert recorder == []


def test_a_measurement_with_no_span_id_writes_nothing(fiddler_transport, recorder, complete):
    writer = _writer(fiddler_transport(bulk_response(1)))
    outcome = writer.write(complete, None)
    assert outcome.status == NOT_WRITTEN_UNSUPPORTED_INPUT
    assert recorder == []


def test_a_pipeline_outcome_carries_both_the_result_and_the_span_id(
    fiddler_transport, recorder, neomundi_client
):
    span = FiddlerSpan.from_payload(span_payload())
    assert span is not None
    pipeline = FiddlerMeasurementPipeline(
        FiddlerSpanReader(), neomundi_client, submit=True, application_id=APP
    )
    measured = pipeline.measure_span(span)
    writer = _writer(fiddler_transport(bulk_response(6)))
    outcome = writer.write(measured)
    assert outcome.status == WRITTEN
    assert outcome.span_id == SPAN_ID
    assert json.loads(recorder[0].content)["scores"][0]["span_id"] == SPAN_ID


def test_a_two_hundred_response_that_created_nothing_is_not_reported_as_written(
    fiddler_transport, complete
):
    """🔴 The bulk endpoint always answers 200. `created` is the only truth."""
    writer = _writer(
        fiddler_transport(bulk_response(0, [{"index": 0, "message": "span not found"}]))
    )
    outcome = writer.write(complete, SPAN_ID)
    assert outcome.status == NOT_WRITTEN_NOTHING_TO_WRITE
    assert outcome.item_errors == ("span not found",)
    assert "created nothing" in outcome.reason


def test_a_partial_batch_reports_what_landed_and_what_failed(fiddler_transport, complete):
    writer = _writer(
        fiddler_transport(bulk_response(4, [{"index": 5, "message": "bad score_type"}]))
    )
    outcome = writer.write(complete, SPAN_ID)
    assert outcome.status == WRITTEN
    assert outcome.created == 4
    assert outcome.item_errors == ("bad score_type",)


def test_every_http_failure_is_an_outcome_and_never_an_exception(fiddler_transport, complete):
    for status in (400, 401, 403, 404, 422, 429, 500):
        writer = _writer(fiddler_transport({}, status_code=status))
        outcome = writer.write(complete, SPAN_ID)
        assert outcome.status == NOT_WRITTEN_HTTP_ERROR, status
        assert outcome.http_status == status


def test_a_transport_failure_is_an_outcome_and_never_an_exception(fiddler_transport, complete):
    writer = _writer(fiddler_transport(raise_on_call=httpx.ReadTimeout("slow")))
    outcome = writer.write(complete, SPAN_ID)
    assert outcome.status == NOT_WRITTEN_TRANSPORT_ERROR
    assert outcome.error_type == "ReadTimeout"


def test_a_non_json_success_body_does_not_crash_the_writer(fiddler_transport, complete):
    writer = _writer(fiddler_transport(text="OK"))
    outcome = writer.write(complete, SPAN_ID)
    assert outcome.status == NOT_WRITTEN_NOTHING_TO_WRITE


def test_no_key_appears_in_any_write_outcome(fiddler_transport, complete):
    writer = _writer(fiddler_transport(bulk_response(6)))
    outcome = writer.write(complete, SPAN_ID)
    assert "fks_" not in repr(outcome)


def test_the_writer_closes_only_the_client_it_owns():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})))
    writer = FiddlerScoreWriter(http_client=client, application_id=APP)
    writer.close()
    assert not client.is_closed
    client.close()


def test_numeric_payload_never_substitutes_zero():
    from fiddler_neomundi.scores import PlannedScore

    with pytest.raises(ValueError, match="observed value"):
        PlannedScore("score", "span", "numeric").as_payload()
    assert PlannedScore("score", "span", "numeric", value=0).as_payload()["value"] == 0

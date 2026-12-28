"""The span schema, read exactly as Fiddler serves it."""

from __future__ import annotations

from conftest import REMOVE, span_payload

from fiddler_neomundi import FiddlerSpan


def test_a_served_span_parses_whole():
    span = FiddlerSpan.from_payload(span_payload())
    assert span is not None
    assert span.span_id == "a1b2c3d4e5f60718"
    assert span.trace_id == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert span.span_type == "llm"
    assert span.session_id == "session-42"
    assert span.agent_name == "support-router"
    assert span.service_name == "support-bot"
    assert span.span_kind == "CLIENT"


def test_duration_is_nanoseconds_and_becomes_the_hosts_latency():
    span = FiddlerSpan.from_payload(span_payload(duration=412_000_000))
    assert span is not None
    assert span.duration_ms == 412.0


def test_a_negative_duration_yields_no_latency_rather_than_a_repaired_one():
    span = FiddlerSpan.from_payload(span_payload(duration=-1))
    assert span is not None
    assert span.duration_ms is None


def test_status_code_error_is_read_case_insensitively():
    for code, expected in (("Error", True), ("ERROR", True), ("Ok", False), ("Unset", False)):
        span = FiddlerSpan.from_payload(span_payload(status_code=code))
        assert span is not None
        assert span.is_error is expected, code


def test_a_row_missing_a_required_field_is_dropped_not_repaired():
    for field in ("span_id", "trace_id", "name", "status_code", "start_time", "duration"):
        payload = span_payload()
        del payload[field]
        assert FiddlerSpan.from_payload(payload) is None, field


def test_a_row_whose_duration_is_a_string_is_dropped():
    assert FiddlerSpan.from_payload(span_payload(duration="412000000")) is None


def test_a_row_whose_duration_is_a_bool_is_dropped():
    # True is an int in Python; the served contract says integer nanoseconds.
    assert FiddlerSpan.from_payload(span_payload(duration=True)) is None


def test_a_non_string_attribute_value_reads_as_absent_never_stringified():
    span = FiddlerSpan.from_payload(span_payload(span_attributes={"gen_ai.usage.total_tokens": 14}))
    assert span is not None
    assert span.attribute("gen_ai.usage.total_tokens") is None


def test_semantic_mapping_is_consulted_before_the_verbatim_key():
    """A framework that names the concept differently still resolves."""
    span = FiddlerSpan.from_payload(
        span_payload(
            span_attributes={
                "gen_ai.usage.total_tokens": REMOVE,
                "llm.token_count.total": "99",
            },
            semantic_mapping={"total_tokens": "llm.token_count.total"},
        )
    )
    assert span is not None
    assert span.concept("total_tokens") == "99"


def test_the_verbatim_key_is_the_fallback_when_semantic_mapping_is_absent():
    """The served schema says semantic_mapping is only populated by the V2 path."""
    span = FiddlerSpan.from_payload(span_payload(semantic_mapping={}))
    assert span is not None
    assert span.concept("total_tokens") == "14"


def test_fiddlers_own_evaluator_scores_are_read_but_never_written():
    span = FiddlerSpan.from_payload(span_payload())
    assert span is not None
    assert len(span.evaluators) == 1
    assert span.evaluators[0].evaluator_rule_name == "safety"
    assert span.evaluators[0].value == 0.01
    assert span.evaluators[0].label is None


def test_a_malformed_evaluator_entry_is_dropped_and_the_span_survives():
    span = FiddlerSpan.from_payload(
        span_payload(evaluators=[{"output_name": "toxicity"}, {"nonsense": 1}])
    )
    assert span is not None
    assert span.evaluators == ()


def test_resource_attributes_are_kept_as_served():
    span = FiddlerSpan.from_payload(span_payload())
    assert span is not None
    assert span.resource_attributes["deployment.environment"] == "production"

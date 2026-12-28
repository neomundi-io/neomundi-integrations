"""What is measurable, what is refused, and why -- span by span."""

from __future__ import annotations

from conftest import REMOVE, span_payload

from fiddler_neomundi import FiddlerSpan, MeasurableInteraction, Refusal, extract
from fiddler_neomundi.extract import (
    NOT_MEASURABLE_INVALID_TOKEN_COUNT,
    NOT_MEASURABLE_NO_COMPLETION,
    NOT_MEASURABLE_NO_LATENCY,
    NOT_MEASURABLE_NO_PROMPT,
    NOT_MEASURABLE_NO_TOKEN_COUNT,
    NOT_MEASURABLE_NOT_LLM,
    NOT_MEASURABLE_SPAN_ERROR,
    TOKEN_SOURCE_SUM,
    TOKEN_SOURCE_TOTAL,
    describe,
    system_prompt,
)


def _span(**overrides) -> FiddlerSpan:
    span = FiddlerSpan.from_payload(span_payload(**overrides))
    assert span is not None
    return span


def test_a_complete_llm_span_is_measurable():
    read = extract(_span())
    assert isinstance(read, MeasurableInteraction)
    assert read.prompt == "Capital of France, one word."
    assert read.response == "Paris."
    assert read.token_count == 14
    assert read.token_source == TOKEN_SOURCE_TOTAL
    assert read.latency_ms == 412.0
    assert read.model_name == "llama3.2:3b"
    assert read.provider == "openai"
    assert read.measurable is True


def test_the_total_count_is_preferred_over_the_two_halves():
    read = extract(
        _span(
            span_attributes={
                "gen_ai.usage.total_tokens": "100",
                "gen_ai.usage.input_tokens": "1",
                "gen_ai.usage.output_tokens": "1",
            }
        )
    )
    assert isinstance(read, MeasurableInteraction)
    assert read.token_count == 100
    assert read.token_source == TOKEN_SOURCE_TOTAL


def test_the_two_halves_are_summed_only_when_both_are_present_and_the_source_says_so():
    read = extract(_span(span_attributes={"gen_ai.usage.total_tokens": REMOVE}))
    assert isinstance(read, MeasurableInteraction)
    assert read.token_count == 14
    assert read.token_source == TOKEN_SOURCE_SUM


def test_one_half_alone_is_not_enough_and_nothing_is_extrapolated():
    read = extract(
        _span(
            span_attributes={
                "gen_ai.usage.total_tokens": REMOVE,
                "gen_ai.usage.output_tokens": REMOVE,
            }
        )
    )
    assert isinstance(read, Refusal)
    assert read.status == NOT_MEASURABLE_INVALID_TOKEN_COUNT


def test_no_token_attribute_at_all_is_refused_and_nothing_is_estimated_from_the_text():
    read = extract(
        _span(
            span_attributes={
                "gen_ai.usage.total_tokens": REMOVE,
                "gen_ai.usage.input_tokens": REMOVE,
                "gen_ai.usage.output_tokens": REMOVE,
            },
            semantic_mapping={},
        )
    )
    assert isinstance(read, Refusal)
    assert read.status == NOT_MEASURABLE_NO_TOKEN_COUNT
    assert "estimated" in read.reason


def test_a_token_attribute_that_will_not_parse_is_refused_rather_than_repaired():
    """Fiddler serves attributes as strings; a string is not a count."""
    for value in ("14.0", "fourteen", "", "   ", "0", "-3", "1e3", "0x0e"):
        read = extract(
            _span(
                span_attributes={
                    "gen_ai.usage.total_tokens": value,
                    "gen_ai.usage.input_tokens": REMOVE,
                    "gen_ai.usage.output_tokens": REMOVE,
                }
            )
        )
        assert isinstance(read, Refusal), value
        assert read.status in (
            NOT_MEASURABLE_INVALID_TOKEN_COUNT,
            NOT_MEASURABLE_NO_TOKEN_COUNT,
        ), value


def test_a_tool_chain_or_agent_span_is_not_one_prompt_and_one_completion():
    for span_type in ("tool", "chain", "agent", None, "", "LLM "):
        read = extract(_span(span_type=span_type))
        if span_type == "LLM ":
            # Case and whitespace are tolerated: it IS an llm span.
            assert isinstance(read, MeasurableInteraction)
            continue
        assert isinstance(read, Refusal), span_type
        assert read.status == NOT_MEASURABLE_NOT_LLM


def test_a_failed_host_call_is_not_measured():
    read = extract(_span(status_code="Error", status_message="upstream timeout"))
    assert isinstance(read, Refusal)
    assert read.status == NOT_MEASURABLE_SPAN_ERROR


def test_a_span_with_no_stored_prompt_is_refused():
    read = extract(_span(input=None, span_attributes={"gen_ai.llm.input.user": REMOVE}))
    assert isinstance(read, Refusal)
    assert read.status == NOT_MEASURABLE_NO_PROMPT
    assert "retain span content" in read.reason


def test_a_span_with_no_stored_completion_is_refused():
    read = extract(_span(output=None, span_attributes={"gen_ai.llm.output": REMOVE}))
    assert isinstance(read, Refusal)
    assert read.status == NOT_MEASURABLE_NO_COMPLETION


def test_whitespace_only_content_counts_as_absent():
    read = extract(_span(output="   ", span_attributes={"gen_ai.llm.output": "  "}))
    assert isinstance(read, Refusal)
    assert read.status == NOT_MEASURABLE_NO_COMPLETION


def test_the_flat_columns_are_the_fallback_when_the_attributes_are_gone():
    read = extract(
        _span(span_attributes={"gen_ai.llm.input.user": REMOVE, "gen_ai.llm.output": REMOVE})
    )
    assert isinstance(read, MeasurableInteraction)
    assert read.prompt == "Capital of France, one word."
    assert read.response == "Paris."


def test_no_usable_duration_means_no_measurement():
    read = extract(_span(duration=-5))
    assert isinstance(read, Refusal)
    assert read.status == NOT_MEASURABLE_NO_LATENCY


def test_the_conversation_history_travels_as_one_unparsed_context_entry():
    read = extract(_span(span_attributes={"gen_ai.llm.context": "user: hi\nassistant: hello"}))
    assert isinstance(read, MeasurableInteraction)
    assert read.rag_context == ("user: hi\nassistant: hello",)


def test_metadata_carries_identifiers_and_provenance_and_no_content():
    read = extract(_span())
    assert isinstance(read, MeasurableInteraction)
    meta = read.metadata(application_id="550e8400-e29b-41d4-a716-446655440000")
    assert meta["fiddler_span_id"] == "a1b2c3d4e5f60718"
    assert meta["fiddler_trace_id"] == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert meta["fiddler_session_id"] == "session-42"
    assert meta["fiddler_agent_name"] == "support-router"
    assert meta["token_source"] == TOKEN_SOURCE_TOTAL
    blob = " ".join(str(v) for v in meta.values())
    assert "Capital of France" not in blob
    assert "Paris" not in blob


def test_the_system_prompt_is_readable_but_not_required():
    assert system_prompt(_span()) is None
    span = _span(span_attributes={"gen_ai.llm.input.system": "Answer in one word."})
    assert system_prompt(span) == "Answer in one word."


def test_describe_is_content_free_and_safe_to_print():
    described = describe(extract(_span()))
    assert described["measurable"] is True
    assert described["prompt_length"] == len("Capital of France, one word.")
    blob = " ".join(str(v) for v in described.values())
    assert "Capital of France" not in blob
    assert "Paris" not in blob


def test_describe_of_a_refusal_names_the_status_and_the_reason():
    described = describe(extract(_span(span_type="tool")))
    assert described["measurable"] is False
    assert described["status"] == NOT_MEASURABLE_NOT_LLM
    assert described["reason"]

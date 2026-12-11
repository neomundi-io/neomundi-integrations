"""Criteria 2 and 5: what cannot be measured submits nothing, invents nothing, and says why."""

from __future__ import annotations

import pytest
from conftest import ChatUsageLLM, UsageLLM, usage_raw
from llama_index.core.base.llms.types import ChatMessage
from llama_index.core.llms.mock import MockLLM

from llamaindex_neomundi import (
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_NO_TOKEN_COUNT,
    SKIPPED_SAMPLING,
    SUBMITTED,
    NeoMundiInstrumentation,
)


def test_no_token_count_submits_nothing_and_estimates_nothing(instrument, client, recorder):
    inst = instrument(client)
    UsageLLM(reply_raw=None).complete("What is the capital of France?")

    assert recorder.count == 0
    outcome = inst.last_outcome
    assert outcome.status == NOT_SUBMITTED_NO_TOKEN_COUNT
    assert outcome.token_count is None
    assert outcome.request_id is None
    assert "estimate" in outcome.reason


def test_llamaindex_mock_llm_reports_no_usage_and_is_refused(instrument, client, recorder):
    inst = instrument(client)
    MockLLM(max_tokens=5).complete("hello")

    assert recorder.count == 0
    assert inst.last_outcome.status == NOT_SUBMITTED_NO_TOKEN_COUNT


def test_a_partial_usage_block_is_not_completed_by_guess(instrument, client, recorder):
    inst = instrument(client)
    UsageLLM(reply_raw={"usage": {"prompt_tokens": 12}}).complete("q")

    assert recorder.count == 0
    assert inst.last_outcome.status == NOT_SUBMITTED_NO_TOKEN_COUNT


@pytest.mark.parametrize("bad", [True, -3, "19", 1.5])
def test_a_malformed_count_is_refused(instrument, client, recorder, bad):
    inst = instrument(client)
    UsageLLM(reply_raw={"usage": {"total_tokens": bad}}).complete("q")

    assert recorder.count == 0
    assert inst.last_outcome.status == NOT_SUBMITTED_NO_TOKEN_COUNT


def test_a_failed_completion_submits_nothing_and_the_host_sees_its_own_error(
    instrument, client, recorder
):
    inst = instrument(client)
    with pytest.raises(ConnectionError):
        UsageLLM(reply_raw=usage_raw(), fail=True).complete("q")

    assert recorder.count == 0
    outcome = inst.last_outcome
    assert outcome.status == NOT_SUBMITTED_APPLICATION_ERROR
    assert outcome.error_type == "ConnectionError"
    assert len(inst.outcomes) == 1


def test_a_failed_chat_submits_nothing(instrument, client, recorder):
    inst = instrument(client)
    with pytest.raises(TimeoutError):
        ChatUsageLLM(reply_raw=usage_raw(), fail=True).chat([ChatMessage(role="user", content="q")])

    assert recorder.count == 0
    assert inst.last_outcome.status == NOT_SUBMITTED_APPLICATION_ERROR
    assert inst.last_outcome.error_type == "TimeoutError"


def test_a_stream_cut_midway_submits_nothing(instrument, client, recorder):
    inst = instrument(client)
    with pytest.raises(ConnectionError):
        list(UsageLLM(reply_raw=usage_raw(), fail=True, chunks=3).stream_complete("q"))

    assert recorder.count == 0
    assert inst.last_outcome.status == NOT_SUBMITTED_APPLICATION_ERROR


def test_sampling_at_zero_opens_no_socket(instrument, client, recorder):
    inst = instrument(client, sample_rate=0.0)
    for _ in range(5):
        UsageLLM(reply_raw=usage_raw()).complete("q")

    assert recorder.count == 0
    assert [o.status for o in inst.outcomes] == [SKIPPED_SAMPLING] * 5
    assert inst.submitted_count == 0


def test_sampling_is_deterministic_in_the_span():
    inst = NeoMundiInstrumentation(sample_rate=0.5)
    keys = [f"UsageLLM.complete-{i:04d}" for i in range(400)]
    first = [inst._should_sample(k) for k in keys]
    again = [inst._should_sample(k) for k in keys]

    assert first == again
    assert 120 < sum(first) < 280  # roughly half, and never all-or-nothing


def test_sampling_excludes_a_nested_call_with_its_parent(instrument, client, recorder):
    """`CustomLLM.chat` calls `complete`: one interaction, one decision, one outcome."""
    inst = instrument(client, sample_rate=0.0)
    UsageLLM(reply_raw=usage_raw()).chat([ChatMessage(role="user", content="q")])

    assert recorder.count == 0
    assert [o.status for o in inst.outcomes] == [SKIPPED_SAMPLING]


def test_sample_rate_is_validated():
    with pytest.raises(ValueError):
        NeoMundiInstrumentation(sample_rate=1.5)
    with pytest.raises(TypeError):
        NeoMundiInstrumentation(sample_rate=True)


def test_credentials_are_both_or_neither(client):
    with pytest.raises(ValueError):
        NeoMundiInstrumentation(api_key="ct_test_0000000000000000000000000000")
    with pytest.raises(ValueError):
        NeoMundiInstrumentation(client, base_url="https://example.invalid")


def test_one_outcome_per_call_even_at_full_rate(instrument, client, recorder):
    inst = instrument(client)
    UsageLLM(reply_raw=usage_raw()).complete("a")
    UsageLLM(reply_raw=None).complete("b")

    assert [o.status for o in inst.outcomes] == [SUBMITTED, NOT_SUBMITTED_NO_TOKEN_COUNT]

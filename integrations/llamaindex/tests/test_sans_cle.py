"""Criterion 6 and the free path: no key, no socket, and nothing passed off as a measurement."""

from __future__ import annotations

import socket

import pytest
from conftest import ChatUsageLLM, UsageLLM, usage_raw
from llama_index.core.base.llms.types import ChatMessage

from llamaindex_neomundi import (
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_NO_TOKEN_COUNT,
    NeoMundiInstrumentation,
)


@pytest.fixture
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a socket was opened on the key-free path")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)


def test_no_key_at_all_is_accepted_and_captures_locally(instrument, no_network):
    inst = instrument()
    UsageLLM(reply_raw=usage_raw()).complete("What is the capital of France?")

    outcome = inst.last_outcome
    assert outcome.status == NOT_SUBMITTED_LOCAL_ONLY
    assert outcome.submitted is False
    assert outcome.request_id is None
    assert outcome.measurement_version is None
    assert outcome.token_count == 19
    assert outcome.latency_ms is not None


def test_submit_false_with_a_client_sends_nothing(instrument, client, recorder):
    inst = instrument(client, submit=False)
    UsageLLM(reply_raw=usage_raw()).complete("q")

    assert recorder.count == 0
    assert inst.last_outcome.status == NOT_SUBMITTED_LOCAL_ONLY


def test_prepared_payload_is_lengths_never_text(instrument, no_network):
    inst = instrument(metadata={"tenant": "acme-secret-value"})
    ChatUsageLLM(reply_raw=usage_raw()).chat(
        [ChatMessage(role="user", content="What is the capital?")]
    )

    prepared = inst.last_outcome.prepared
    assert prepared["prompt_length"] == len("What is the capital?")
    assert prepared["response_length"] == len("Paris is the capital of France.")
    assert prepared["metadata_keys"] == ("tenant",)
    assert "acme-secret-value" not in repr(prepared)
    assert "capital" not in repr(prepared)
    with pytest.raises(TypeError):
        prepared["token_count"] = 1  # read-only


def test_the_refusal_holds_on_the_local_path_too(instrument, no_network):
    inst = instrument()
    UsageLLM(reply_raw=None).complete("q")

    assert inst.last_outcome.status == NOT_SUBMITTED_NO_TOKEN_COUNT


def test_summary_never_calls_a_capture_a_measurement(instrument, no_network):
    inst = instrument()
    assert "no LLM call seen yet" in inst.summary()
    UsageLLM(reply_raw=usage_raw()).complete("q")
    UsageLLM(reply_raw=None).complete("q")

    text = inst.summary()
    assert "Local only -- nothing left this process." in text
    assert "ready to measure" in text
    assert "cannot be measured" in text
    assert "measured " not in text.replace("cannot be measured", "").replace("to measure", "")


def test_nothing_is_attached_twice_and_detaching_is_clean():
    from llama_index.core.instrumentation import get_dispatcher

    dispatcher = get_dispatcher()
    before = (len(dispatcher.event_handlers), len(dispatcher.span_handlers))
    inst = NeoMundiInstrumentation()
    inst.instrument()
    inst.instrument()
    assert len(dispatcher.event_handlers) == before[0] + 1
    inst.uninstrument()
    inst.uninstrument()
    assert (len(dispatcher.event_handlers), len(dispatcher.span_handlers)) == before


def test_missing_submission_receipt_is_unknown(monkeypatch, instrument, no_network):
    from llamaindex_neomundi.local import LocalTrace

    monkeypatch.setattr(LocalTrace, "close", lambda self: object())
    inst = instrument()
    UsageLLM(reply_raw=usage_raw()).complete("Example")
    assert inst.last_outcome.submitted is None
    assert inst.last_outcome.status == "submission_unknown"
    assert "nothing left" not in inst.summary()

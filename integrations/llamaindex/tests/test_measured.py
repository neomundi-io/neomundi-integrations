"""Criteria 1 and 4: a measured call yields one submission, correlated and timed honestly."""

from __future__ import annotations

import time
from typing import Any

import httpx
from conftest import ANSWER, ChatUsageLLM, Recorder, UsageLLM, load_fixture, make_client, usage_raw
from llama_index.core.base.llms.types import ChatMessage, CompletionResponse
from llama_index.core.llms.callbacks import llm_completion_callback

from llamaindex_neomundi import SUBMITTED, NeoMundiInstrumentation

FIXTURE_REQUEST_ID = load_fixture("rest_complete_allow.json")["request_id"]


def test_a_completion_is_submitted_once_with_the_server_request_id(instrument, client, recorder):
    inst = instrument(client)
    UsageLLM(reply_raw=usage_raw()).complete("What is the capital of France?")

    assert recorder.count == 1
    outcome = inst.last_outcome
    assert outcome.status == SUBMITTED
    assert outcome.submitted is True
    assert outcome.request_id == FIXTURE_REQUEST_ID
    assert outcome.token_count == 19
    assert inst.submitted_count == 1


def test_the_payload_carries_the_declared_count_and_the_real_texts(instrument, client, recorder):
    instrument(client)
    UsageLLM(reply_raw=usage_raw(30, 12)).complete("What is the capital of France?")

    body = recorder.bodies()[0]
    assert body["raw_metrics"]["token_count"] == 42
    assert body["llm_prompt"] == "What is the capital of France?"
    assert body["llm_response"] == ANSWER
    assert body["mode"] == "OBS"


def test_a_chat_native_llm_is_measured(instrument, client, recorder):
    inst = instrument(client)
    ChatUsageLLM(reply_raw=usage_raw()).chat(
        [ChatMessage(role="user", content="Capital of France?")]
    )

    assert recorder.count == 1
    assert inst.last_outcome.status == SUBMITTED
    assert recorder.bodies()[0]["llm_prompt"] == "Capital of France?"


def test_the_served_model_wins_over_the_asked_one(instrument, client, recorder):
    inst = instrument(client)
    UsageLLM(model="gpt-4o", reply_raw=usage_raw(model="gpt-4o-2024-08-06")).complete("q")

    assert inst.last_outcome.model_source == "served"
    assert recorder.bodies()[0]["raw_metrics"]["model_name"] == "gpt-4o-2024-08-06"


def test_the_asked_model_is_kept_when_the_provider_names_none(instrument, client, recorder):
    raw = usage_raw()
    del raw["model"]
    inst = instrument(client)
    UsageLLM(model="my-model", reply_raw=raw).complete("q")

    assert inst.last_outcome.model_source == "asked"
    assert recorder.bodies()[0]["raw_metrics"]["model_name"] == "my-model"


def test_usage_in_additional_kwargs_is_read_as_llamaindex_reads_it(instrument, client, recorder):
    """Some LlamaIndex LLMs put the counts in `additional_kwargs`, not in `raw`."""

    class AdditionalKwargsLLM(UsageLLM):
        @llm_completion_callback()
        def complete(
            self, prompt: str, formatted: bool = False, **kwargs: Any
        ) -> CompletionResponse:
            return CompletionResponse(
                text=ANSWER, additional_kwargs={"prompt_tokens": 5, "completion_tokens": 4}
            )

    inst = instrument(client)
    AdditionalKwargsLLM().complete("q")
    assert inst.last_outcome.status == SUBMITTED
    assert recorder.bodies()[0]["raw_metrics"]["token_count"] == 9


def test_a_stream_is_measured_once_after_its_last_chunk(instrument, client, recorder):
    inst = instrument(client)
    chunks = list(UsageLLM(reply_raw=usage_raw(), chunks=3).stream_complete("q"))

    assert len(chunks) == 3
    assert recorder.count == 1
    assert inst.last_outcome.status == SUBMITTED
    assert recorder.bodies()[0]["llm_response"] == "part0 part1 part2 "


def test_reported_latency_is_the_host_call_not_the_measurement():
    """Criterion 4: a slow measurement API must not inflate the host's latency."""
    recorder = Recorder()
    payload = load_fixture("rest_complete_allow.json")

    def slow_api(request: httpx.Request) -> httpx.Response:
        time.sleep(0.4)
        return httpx.Response(200, json=payload)

    with NeoMundiInstrumentation(make_client(slow_api, recorder=recorder)) as inst:
        UsageLLM(reply_raw=usage_raw()).complete("q")

    assert recorder.count == 1
    assert inst.last_outcome.status == SUBMITTED
    assert inst.last_outcome.latency_ms is not None
    assert inst.last_outcome.latency_ms < 300
    assert recorder.bodies()[0]["raw_metrics"]["latency_ms"] < 300


def test_uninstrument_stops_measuring(client, recorder):

    inst = NeoMundiInstrumentation(client).instrument()
    inst.instrument()  # idempotent: attached once
    UsageLLM(reply_raw=usage_raw()).complete("q")
    inst.uninstrument()
    UsageLLM(reply_raw=usage_raw()).complete("q")

    assert recorder.count == 1
    assert len(inst.outcomes) == 1

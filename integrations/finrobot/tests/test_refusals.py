"""Everything this package refuses to measure, and why it refuses it.

A refusal is the interesting half of an honest integration: it is what
keeps a number that was never published out of someone's audit trail.
"""

from __future__ import annotations

import pytest
from _doubles import StubModel, usage
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from finrobot_neomundi import (
    NOT_SUBMITTED_LOCAL_MODEL,
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_STREAMED,
    NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT,
    SKIPPED_SAMPLING,
    SUBMITTED,
    FinRobotRecorder,
    provider_token_count,
)


@pytest.mark.parametrize(
    ("input_tokens", "output_tokens"),
    [
        (0, 0),  # the provider published nothing at all
        (0, 17),  # half a count
        (31, 0),  # the other half
        (-1, 17),  # a negative is not a count
    ],
)
async def test_an_unpublished_or_partial_count_is_never_submitted(
    fake_client, input_tokens, output_tokens
):
    recorder = FinRobotRecorder(client=fake_client, run_id="r")
    model = StubModel(request_usage=usage(input_tokens, output_tokens))
    agent: Agent[None, str] = Agent(recorder.measure(model), instructions="answer")

    result = await agent.run("question")

    assert result.output, "the host still gets its answer"
    assert fake_client.calls == [], "nothing was submitted and nothing was billed"
    outcome = recorder.outcomes[0]
    assert outcome.status == NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT
    assert outcome.token_count is None
    assert "estimated" in (outcome.reason or "")


def test_provider_token_count_refuses_everything_it_cannot_trace():
    assert provider_token_count(None) is None

    class Empty:
        pass

    assert provider_token_count(Empty()) is None
    assert provider_token_count(usage(0, 0)) is None
    assert provider_token_count(usage(31, 17)) == 48

    class Boolish:
        input_tokens = True
        output_tokens = True

    assert provider_token_count(Boolish()) is None, "a bool is not a token count"

    class Floatish:
        input_tokens = 31.0
        output_tokens = 17.0

    assert provider_token_count(Floatish()) is None


async def test_a_test_model_is_refused_because_its_usage_is_local(fake_client):
    recorder = FinRobotRecorder(client=fake_client, run_id="r")
    agent: Agent[None, str] = Agent(recorder.measure(TestModel()), instructions="answer")
    await agent.run("question")

    assert fake_client.calls == []
    outcome = recorder.outcomes[0]
    assert outcome.status == NOT_SUBMITTED_LOCAL_MODEL
    assert "TestModel" in (outcome.reason or "")


async def test_a_function_model_is_refused_for_the_same_reason(fake_client):
    def reply(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        return ModelResponse(parts=[TextPart(content="local")])

    recorder = FinRobotRecorder(client=fake_client, run_id="r")
    agent: Agent[None, str] = Agent(recorder.measure(FunctionModel(reply)), instructions="answer")
    await agent.run("question")

    assert fake_client.calls == []
    assert recorder.outcomes[0].status == NOT_SUBMITTED_LOCAL_MODEL


async def test_submit_false_opens_no_socket_and_needs_no_key():
    recorder = FinRobotRecorder(submit=False, run_id="r")
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")

    result = await agent.run("question")

    assert result.output
    outcome = recorder.outcomes[0]
    assert outcome.status == NOT_SUBMITTED_LOCAL_ONLY
    assert outcome.submitted is False
    assert outcome.request_id is None
    # The count and the lengths are still established, which is the point
    # of the free mode: you learn what *would* be measured.
    assert outcome.token_count == 48
    assert outcome.prompt_length > 0
    assert outcome.response_length > 0


async def test_sampling_at_zero_bills_nothing(fake_client):
    recorder = FinRobotRecorder(client=fake_client, sample_rate=0.0, run_id="r")
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")
    for _ in range(5):
        await agent.run("question")

    assert fake_client.calls == []
    assert {o.status for o in recorder.outcomes} == {SKIPPED_SAMPLING}


async def test_sampling_is_deterministic_in_the_run_identifier(fake_client):
    def pattern(run_id: str) -> list[bool]:
        recorder = FinRobotRecorder(client=fake_client, sample_rate=0.5, run_id=run_id)
        return [recorder._sampled(i) for i in range(1, 25)]

    first = pattern("run-A")
    assert pattern("run-A") == first, "the same run replays identically"
    assert pattern("run-B") != first, "a different run is sampled differently"
    assert any(first) and not all(first), "0.5 excludes some and keeps some"


async def test_sampling_at_one_measures_every_call(fake_client):
    recorder = FinRobotRecorder(client=fake_client, sample_rate=1.0, run_id="r")
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")
    for _ in range(3):
        await agent.run("question")
    assert [o.status for o in recorder.outcomes] == [SUBMITTED] * 3


async def test_a_stream_is_passed_through_and_not_measured(fake_client):
    recorder = FinRobotRecorder(client=fake_client, run_id="r")
    model = recorder.measure(StubModel())

    async with model.request_stream([], None, None):
        pass

    assert fake_client.calls == []
    assert recorder.outcomes[0].status == NOT_SUBMITTED_STREAMED

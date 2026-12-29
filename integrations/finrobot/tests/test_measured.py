"""What a measured FinRobot model call produces."""

from __future__ import annotations

import pytest
from _doubles import StubModel, StubSettings, usage
from pydantic_ai import Agent

from finrobot_neomundi import (
    SUBMITTED,
    TOKENS_PROVIDER_USAGE,
    FinRobotRecorder,
    measured_settings,
)


def _recorder(client, **kwargs):
    recorder = FinRobotRecorder(client=client, run_id="run-1", **kwargs)
    return recorder


async def test_a_measured_call_submits_one_observation(fake_client):
    recorder = _recorder(fake_client)
    model = recorder.measure(StubModel())
    agent: Agent[None, str] = Agent(model, instructions="answer")

    result = await agent.run("What was 2025 revenue?")

    assert "120" in result.output
    assert len(recorder.outcomes) == 1
    outcome = recorder.outcomes[0]
    assert outcome.status == SUBMITTED
    assert outcome.submitted is True
    assert outcome.request_id == "req-0001"
    assert outcome.token_count == 31 + 17
    assert outcome.token_source == TOKENS_PROVIDER_USAGE
    assert outcome.measurement_version == "3.8.0"
    assert outcome.sequence == 1
    assert outcome.run_id == "run-1"


async def test_latency_is_the_hosts_call_not_the_measurement(fake_client):
    recorder = _recorder(fake_client)
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")
    await agent.run("question")
    outcome = recorder.outcomes[0]
    assert outcome.latency_ms is not None
    assert outcome.latency_ms >= 0.0
    # The stub answers instantly; a measurement that took longer than a
    # tenth of a second would mean the submission was inside the timer.
    assert outcome.latency_ms < 100.0


async def test_the_served_model_name_is_the_providers(fake_client):
    recorder = _recorder(fake_client)
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")
    await agent.run("question")
    outcome = recorder.outcomes[0]
    assert outcome.model_requested == "stub-provider-model"
    assert outcome.model_served == "stub-provider-model-2026-01"
    assert fake_client.calls[0]["model_name"] == "stub-provider-model-2026-01"


async def test_the_prompt_and_reply_reach_the_api_with_their_lengths(fake_client):
    recorder = _recorder(fake_client)
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="be precise")
    await agent.run("What was 2025 revenue?")

    call = fake_client.calls[0]
    assert "What was 2025 revenue?" in call["llm_prompt"]
    assert "be precise" in call["llm_prompt"], "FinRobot's instructions are part of the prompt"
    assert call["llm_response"].startswith("FinCo reported")
    assert call["prompt_length"] == len(call["llm_prompt"])
    assert call["response_length"] == len(call["llm_response"])


async def test_send_text_false_still_measures_but_carries_lengths_only(fake_client):
    recorder = _recorder(fake_client, send_text=False)
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")
    await agent.run("question")

    call = fake_client.calls[0]
    assert call["llm_prompt"] is None
    assert call["llm_response"] is None
    assert call["prompt_length"] > 0
    assert call["response_length"] > 0
    assert recorder.outcomes[0].status == SUBMITTED


async def test_steps_and_sequence_are_the_correlation_key(fake_client):
    recorder = _recorder(fake_client)
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")

    with recorder.step("qa:FIN-001"):
        await agent.run("one")
    with recorder.step("qa:FIN-002"):
        await agent.run("two")
    await agent.run("three")

    assert [o.step for o in recorder.outcomes] == ["qa:FIN-001", "qa:FIN-002", None]
    assert [o.sequence for o in recorder.outcomes] == [1, 2, 3]
    assert [c["metadata"]["client_trace_id"] for c in fake_client.calls] == [
        "run-1#1",
        "run-1#2",
        "run-1#3",
    ]
    assert fake_client.calls[0]["metadata"]["finrobot_step"] == "qa:FIN-001"
    assert "finrobot_step" not in fake_client.calls[2]["metadata"]


async def test_nested_steps_keep_the_innermost_name(fake_client):
    recorder = _recorder(fake_client)
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")
    with recorder.step("pipeline:equity"):
        with recorder.step("step:thesis"):
            await agent.run("one")
        await agent.run("two")
    assert [o.step for o in recorder.outcomes] == ["step:thesis", "pipeline:equity"]


async def test_measured_settings_is_the_binding_a_workflow_sees(fake_client):
    """A workflow that takes ``settings`` and calls ``create_model``."""
    recorder = _recorder(fake_client)
    stub = StubModel()
    settings = StubSettings(stub)
    measured = measured_settings(settings, recorder)

    async def workflow(settings_arg, question: str) -> str:
        agent: Agent[None, str] = Agent(settings_arg.create_model(), instructions="analyst")
        result = await agent.run(question)
        return result.output

    with recorder.step("qa:FINCO"):
        answer = await workflow(measured, "What was 2025 revenue?")

    assert answer.startswith("FinCo reported")
    assert settings.created == [()], "the real create_model was called exactly once"
    assert recorder.outcomes[0].status == SUBMITTED
    assert recorder.outcomes[0].step == "qa:FINCO"


async def test_measured_settings_forwards_fields_and_overrides(fake_client):
    recorder = _recorder(fake_client)
    settings = StubSettings(StubModel(), model_name="openai:gpt-4o")
    measured = measured_settings(settings, recorder)

    assert measured.model_name == "openai:gpt-4o"
    measured.create_model("anthropic:claude-sonnet-4-6")
    assert settings.created == [("anthropic:claude-sonnet-4-6",)]

    measured.model_name = "openai:gpt-4o-mini"
    assert settings.model_name == "openai:gpt-4o-mini"
    assert measured.wrapped_settings is settings
    assert measured.neomundi_recorder is recorder


async def test_two_token_halves_are_both_required(fake_client):
    """A provider that published 31/17 is measured as 48, not as 31."""
    recorder = _recorder(fake_client)
    model = StubModel(request_usage=usage(input_tokens=1234, output_tokens=5))
    agent: Agent[None, str] = Agent(recorder.measure(model), instructions="answer")
    await agent.run("question")
    assert recorder.outcomes[0].token_count == 1239
    assert fake_client.calls[0]["token_count"] == 1239


def test_sample_rate_outside_the_unit_interval_is_refused(fake_client):
    with pytest.raises(ValueError):
        FinRobotRecorder(client=fake_client, sample_rate=1.5)
    with pytest.raises(ValueError):
        FinRobotRecorder(client=fake_client, sample_rate=-0.1)


def test_submitting_without_a_key_or_a_client_is_refused():
    with pytest.raises(ValueError, match="submit=False"):
        FinRobotRecorder(submit=True)


def test_the_recorder_closes_only_the_client_it_opened(fake_client):
    with FinRobotRecorder(client=fake_client) as recorder:
        assert recorder.submitting is True
    assert fake_client.closed is False, "a client the caller owns is not closed for them"

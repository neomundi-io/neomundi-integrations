"""The real OpenAI-compatible route, driven over a mock transport.

The stub model in the other suites proves the wrapper's logic. This one
proves the claim that matters for honesty: the number submitted is the
number **in the provider's response body**, carried there by the real
`openai` client and the real `pydantic_ai.models.openai.OpenAIChatModel`.
No socket is opened: `httpx.MockTransport` answers in-process.

This is the same route FinRobot V2 builds for every `openai-compatible`
provider -- OpenAI itself, Ollama, vLLM, DeepSeek, OpenRouter -- in
`finrobot/config.py:create_model`.
"""

from __future__ import annotations

import json

import httpx
import pydantic_ai
import pytest
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from finrobot_neomundi import (
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT,
    SUBMITTED,
    FinRobotRecorder,
)

ANSWER = (
    "FinCo's management announced revenue of 120 million EUR for 2025 "
    "[Excerpt 1]. The figure is provisional and unaudited."
)


def _body(usage: dict | None) -> dict:
    payload = {
        "id": "chatcmpl-fixture",
        "object": "chat.completion",
        "created": 1_767_000_000,
        "model": "fixture-model-served",
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": ANSWER},
                "finish_reason": "stop",
            }
        ],
    }
    if usage is not None:
        payload["usage"] = usage
    return payload


def _model(usage: dict | None, captured: list[dict]) -> OpenAIChatModel:
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        return httpx.Response(200, json=_body(usage))

    client = AsyncOpenAI(
        api_key="not-a-credential-mock-transport",
        base_url="http://127.0.0.1:11434/v1",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    return OpenAIChatModel("fixture-model", provider=OpenAIProvider(openai_client=client))


async def test_the_submitted_count_is_the_one_in_the_providers_body(fake_client):
    captured: list[dict] = []
    recorder = FinRobotRecorder(client=fake_client, run_id="route-1")
    model = recorder.measure(
        _model({"prompt_tokens": 412, "completion_tokens": 58, "total_tokens": 470}, captured)
    )
    agent: Agent[None, str] = Agent(model, instructions="You are a senior financial analyst.")

    result = await agent.run("What revenue did management announce for 2025?")

    assert result.output == ANSWER
    outcome = recorder.outcomes[0]
    assert outcome.status == SUBMITTED
    assert outcome.token_count == 412 + 58, "the provider's two halves, summed, not its total"
    assert outcome.model_requested == "fixture-model"
    assert outcome.model_served == "fixture-model-served"
    assert fake_client.calls[0]["token_count"] == 470


async def test_a_provider_that_publishes_no_usage_is_refused_on_the_real_route(fake_client):
    captured: list[dict] = []
    recorder = FinRobotRecorder(client=fake_client, run_id="route-2")
    model = recorder.measure(_model(None, captured))
    agent: Agent[None, str] = Agent(model, instructions="analyst")

    result = await agent.run("question")

    assert result.output == ANSWER, "the host still gets its answer"
    assert fake_client.calls == []
    assert recorder.outcomes[0].status == NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT


async def test_the_wrapper_adds_nothing_to_the_request(fake_client):
    """What the provider receives must be what FinRobot composed."""
    captured: list[dict] = []
    recorder = FinRobotRecorder(client=fake_client, run_id="route-3")
    plain_captured: list[dict] = []

    agent_measured: Agent[None, str] = Agent(
        recorder.measure(
            _model({"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}, captured)
        ),
        instructions="You are a senior financial analyst.",
    )
    agent_plain: Agent[None, str] = Agent(
        _model({"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}, plain_captured),
        instructions="You are a senior financial analyst.",
    )

    await agent_measured.run("What was 2025 revenue?")
    await agent_plain.run("What was 2025 revenue?")

    assert captured == plain_captured, "byte-for-byte the same request body"


async def test_the_prompt_submitted_is_the_effective_one(fake_client):
    """Not the application's question: the messages the provider saw."""
    captured: list[dict] = []
    recorder = FinRobotRecorder(client=fake_client, run_id="route-4")
    model = recorder.measure(
        _model({"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}, captured)
    )
    agent: Agent[None, str] = Agent(model, instructions="You are a senior financial analyst.")
    await agent.run("What was 2025 revenue?")

    sent = "\n".join(m["content"] for m in captured[0]["messages"] if isinstance(m["content"], str))
    submitted = fake_client.calls[0]["llm_prompt"]
    assert "senior financial analyst" in submitted
    assert "What was 2025 revenue?" in submitted
    assert set(sent.split()) == set(submitted.split()), (
        "the measured prompt carries the same words as the request body"
    )


async def test_an_all_zero_usage_block_is_refused_on_the_real_route(fake_client):
    captured: list[dict] = []
    recorder = FinRobotRecorder(client=fake_client, run_id="route-5")
    model = recorder.measure(
        _model({"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}, captured)
    )
    agent: Agent[None, str] = Agent(model, instructions="analyst")

    await agent.run("question")

    assert fake_client.calls == []
    assert recorder.outcomes[0].status == NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT


@pytest.mark.parametrize(
    "usage",
    [
        {"completion_tokens": 58},  # no prompt_tokens, no total
        {"prompt_tokens": 412},  # no completion_tokens, no total
        {"prompt_tokens": 412, "completion_tokens": 58},  # no total_tokens
    ],
)
async def test_a_usage_block_pydantic_ai_rejects_never_reaches_the_measurement(fake_client, usage):
    """🔴 Measured, not assumed: PydanticAI refuses the response first.

    On pydantic-ai 2.85.0 the OpenAI chat route validates the body
    against `LenientChatCompletion`, and a `usage` missing any of
    `prompt_tokens` / `completion_tokens` / `total_tokens` raises
    `ModelInvalidResponseError` **before** this package sees anything.
    The host call therefore fails, the exception reaches the
    application, and nothing is billed. Worth stating plainly: the
    refusal on this route is upstream's, not ours -- so a future
    PydanticAI that tolerates a partial block would hand it to
    `provider_token_count`, which refuses it in turn (see
    `test_refusals.py`).
    """
    captured: list[dict] = []
    recorder = FinRobotRecorder(client=fake_client, run_id="route-6")
    model = recorder.measure(_model(usage, captured))
    agent: Agent[None, str] = Agent(model, instructions="analyst")

    # 🔴 The exception CLASS differs between the two supported bounds, and
    # the suite is run on both:
    #   pydantic-ai 1.107.12 -> the agent re-raises `UnexpectedModelBehavior`
    #   pydantic-ai 2.85.0   -> `ModelInvalidResponseError` propagates as-is
    # Asserting one class pinned the test to whichever version happened to
    # be installed. What this test is about is the BEHAVIOUR: the host call
    # fails, nothing is billed, and our outcome says why. The message is
    # matched so a NameError in our own code cannot pass here.
    with pytest.raises(Exception, match=r"Invalid response") as caught:
        await agent.run("question")
    assert type(caught.value).__name__ in {
        "UnexpectedModelBehavior",
        "ModelInvalidResponseError",
    }, f"unexpected class on pydantic-ai {pydantic_ai.__version__}: {type(caught.value).__name__}"

    assert fake_client.calls == [], "nothing was billed"
    assert recorder.outcomes[0].status == NOT_SUBMITTED_APPLICATION_ERROR

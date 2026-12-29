"""Five minutes, no key, no socket, no FinRobot checkout, nothing billed.

What this demonstrates, honestly:

* the wrapper sits where FinRobot puts its model and measures what came
  back -- here from a scripted OpenAI-compatible body over
  ``httpx.MockTransport``, so no network is touched;
* the provider's own token count is what gets measured;
* a provider that published no count produces a **refusal**, not a zero.

What it does NOT demonstrate: a real model, a real FinRobot workflow, or
a real submission. Those are `examples/02_measured_qa_workflow.py` and
the E2 proof under `evidence/`.

    python examples/01_five_minutes_no_key.py
"""

from __future__ import annotations

import asyncio
import json

import httpx
from openai import AsyncOpenAI
from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from finrobot_neomundi import FinRobotRecorder

ANSWER = (
    "Management announced revenue of 120 million EUR for 2025, against "
    "100 million EUR in 2024 [Excerpt 1]. The 2025 figures are "
    "provisional and unaudited."
)


def scripted_model(usage: dict | None) -> OpenAIChatModel:
    """The route FinRobot builds for every openai-compatible provider."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = {
            "id": "chatcmpl-example",
            "object": "chat.completion",
            "created": 1_767_000_000,
            "model": "example-model-served",
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": ANSWER},
                    "finish_reason": "stop",
                }
            ],
        }
        if usage is not None:
            body["usage"] = usage
        return httpx.Response(200, json=body)

    client = AsyncOpenAI(
        api_key="not-a-credential-this-transport-is-local",
        base_url="http://127.0.0.1:11434/v1",
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        max_retries=0,
    )
    return OpenAIChatModel("example-model", provider=OpenAIProvider(openai_client=client))


async def main() -> None:
    # submit=False: no key is read, no socket is opened, nothing is billed.
    recorder = FinRobotRecorder(submit=False, run_id="example-001")

    print("=" * 70)
    print("  1. a provider that published its usage")
    print("=" * 70)
    model = recorder.measure(
        scripted_model({"prompt_tokens": 412, "completion_tokens": 58, "total_tokens": 470})
    )
    agent: Agent[None, str] = Agent(model, instructions="You are a senior financial analyst.")
    with recorder.step("qa:FIN-001"):
        result = await agent.run("What revenue did management announce for 2025?")
    print(f"  answer     : {result.output[:60]}...")
    _show(recorder.last_outcome)

    print()
    print("=" * 70)
    print("  2. a provider that published none -- refused, not estimated")
    print("=" * 70)
    silent = recorder.measure(scripted_model(None))
    agent_silent: Agent[None, str] = Agent(silent, instructions="You are a senior analyst.")
    with recorder.step("qa:FIN-002"):
        await agent_silent.run("What revenue did management announce for 2025?")
    _show(recorder.last_outcome)

    print()
    print("  Every request, as a record you can keep:")
    print(
        json.dumps(
            [
                {
                    "sequence": o.sequence,
                    "step": o.step,
                    "status": o.status,
                    "token_count": o.token_count,
                    "model_served": o.model_served,
                }
                for o in recorder.outcomes
            ],
            indent=2,
        )
    )


def _show(outcome) -> None:
    print(f"  status     : {outcome.status}")
    print(f"  step       : {outcome.step}")
    print(f"  tokens     : {outcome.token_count}  (source: {outcome.token_source})")
    print(f"  latency_ms : {outcome.latency_ms:.1f}" if outcome.latency_ms else "  latency_ms : -")
    print(f"  model       : {outcome.model_requested} -> {outcome.model_served}")
    if outcome.reason:
        print(f"  reason     : {outcome.reason}")


if __name__ == "__main__":
    asyncio.run(main())

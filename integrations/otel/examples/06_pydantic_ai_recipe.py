"""Recipe: Pydantic AI -- E1 offline, no new package, and no adapter at all.

Pydantic AI's own instrumentation (``agent.instrument = InstrumentationSettings(...)``)
follows the OpenTelemetry Semantic Conventions for Generative AI exactly:
``gen_ai.operation.name`` is ``"chat"``, the same value ``otel-neomundi``
already recognises for every other instrumentation it supports. Every other
recipe in this file writes something -- a span-type attribute for Fiddler, a
correlation record for ValidMind, a reference payload for Credo AI. This one
writes nothing: ``NeoMundiSpanProcessor`` reads a Pydantic AI span exactly as
it reads one from the contrib ``openai-v2`` instrumentation used elsewhere in
this package.

What is real: ``otel-neomundi``, ``pydantic-ai`` and its own instrumentation,
the OpenTelemetry SDK. What is simulated: the model itself, through
``pydantic_ai.models.function.FunctionModel`` -- the same role
``httpx.MockTransport`` plays for the ``openai`` client in the other
examples -- and the NeoMundi API, replaying this package's captured fixture.
No account, no key, no socket.

🔴 **The one thing this recipe exists to teach.** A model that cannot report
what the provider actually billed -- the offline ``TestModel`` Pydantic AI
ships for its own test suite is exactly that case, since its usage is a
local *estimate*, never a provider count -- must never have that estimate
declared to NeoMundi as if it were one. Configuration A plays that model
honestly: it declares no count, and the interaction is correctly refused.
Configuration B plays a model that reports what a real provider's response
would carry, and is accepted. The difference between the two configurations
is the one line that calls ``interaction.declare(token_count=...)``, not the
network, not the model, not a NeoMundi setting.

    pip install -e ".[examples]" pydantic-ai
    python examples/06_pydantic_ai_recipe.py

Exit code 0 means both configurations behaved exactly as described.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import httpx
from neomundi import NeoMundiClient
from opentelemetry.sdk.trace import TracerProvider
from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessage, ModelResponse, TextPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.instrumented import InstrumentationSettings
from pydantic_ai.usage import RequestUsage

from otel_neomundi import NeoMundiSpanProcessor

#: What a real provider's response would report for this exact exchange --
#: the same 12 / 2 the other examples' mocked OpenAI payload carries.
PROVIDER_INPUT_TOKENS = 12
PROVIDER_OUTPUT_TOKENS = 2


def neomundi_client() -> NeoMundiClient:
    fixture = (
        Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "rest_complete_allow.json"
    )
    payload = json.loads(fixture.read_text(encoding="utf-8"))
    payload = {k: v for k, v in payload.items() if not k.startswith("_fixture_")}
    return NeoMundiClient(
        api_key="ct_test_example",
        base_url="https://example.invalid",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
    )


def _reply(_messages: list[ModelMessage], _info: AgentInfo) -> ModelResponse:
    """Plays the provider: a real response, with a real provider's usage shape."""
    return ModelResponse(
        parts=[TextPart("Paris.")],
        usage=RequestUsage(
            input_tokens=PROVIDER_INPUT_TOKENS, output_tokens=PROVIDER_OUTPUT_TOKENS
        ),
        model_name="llama3.2:3b",
    )


def run(config: str) -> dict:
    """``config='A'`` declares no count (the honest offline-estimate case);
    ``config='B'`` declares the provider's real count."""
    provider = TracerProvider()
    agent = Agent(FunctionModel(_reply))
    agent.instrument = InstrumentationSettings(tracer_provider=provider)

    processor = NeoMundiSpanProcessor(neomundi_client(), tracer_provider=provider, submit=True)
    provider.add_span_processor(processor)

    with processor.interaction() as interaction:
        result = agent.run_sync("Capital of France, one word.")
        if config == "B":
            interaction.declare(token_count=result.usage.input_tokens + result.usage.output_tokens)
        else:
            # Configuration A: played as if the model could only estimate its
            # own usage (as TestModel does) -- so nothing is declared.
            interaction.declare(token_count=None)

    provider.shutdown()
    return {"outcome": interaction.outcome, "output": result.output}


def check(result: dict, config: str) -> dict[str, bool]:
    outcome = result["outcome"]
    if config == "A":
        return {
            "A1 output produced": result["output"] == "Paris.",
            "A2 no count declared, refused honestly": outcome.status
            == "not_submitted_no_token_count",
            "A3 nothing submitted, request_id absent": outcome.request_id is None,
        }
    return {
        "B1 output produced": result["output"] == "Paris.",
        "B2 measured: submitted, with a request_id": outcome.status == "submitted"
        and bool(outcome.request_id),
        "B3 token_count is the provider's, not an estimate": outcome.token_count
        == PROVIDER_INPUT_TOKENS + PROVIDER_OUTPUT_TOKENS,
    }


def main() -> int:
    held = True
    for config, title in (
        ("A", "a model that can only estimate its own usage (TestModel-shaped)"),
        ("B", "pydantic-ai's own instrumentation, as published, no adapter"),
    ):
        result = run(config)
        checks = check(result, config)
        print(f"## configuration {config}: {title}")
        print(f"status        : {result['outcome'].status}")
        print(f"request_id    : {result['outcome'].request_id}")
        for name, ok in checks.items():
            print(f"{'PASS' if ok else 'FAIL'}  {name}")
        held &= all(checks.values())
        print()
    print(f"expected pattern (A refuses honestly, B measures): {held}")
    return 0 if held else 1


if __name__ == "__main__":
    sys.exit(main())

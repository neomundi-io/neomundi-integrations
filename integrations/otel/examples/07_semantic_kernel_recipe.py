"""Recipe: Microsoft Semantic Kernel -- E1 offline, no new package, no adapter.

Semantic Kernel's own model-diagnostics instrumentation
(``SEMANTICKERNEL_EXPERIMENTAL_GENAI_ENABLE_OTEL_DIAGNOSTICS=true``) follows the
OpenTelemetry Semantic Conventions for Generative AI exactly:
``gen_ai.operation.name`` is ``"chat"`` for a chat completion, the same value
``otel-neomundi`` already recognises for every other instrumentation it
supports. Same story as the Pydantic AI recipe: no adapter code, the
simplest kind of recipe there is, because the host already speaks the
convention ``NeoMundiSpanProcessor`` reads.

🔴 **One wiring difference from every other recipe here.** Semantic Kernel's
tracer is a module-level constant (``get_tracer(__name__)``), bound once at
*import time* to whichever OpenTelemetry tracer provider is global at that
moment -- unlike the contrib ``openai-v2`` instrumentation or Pydantic AI,
neither of which take an explicit ``tracer_provider=``. So the global
provider must be set with ``trace.set_tracer_provider(...)`` **before**
``semantic_kernel``'s diagnostics module is first imported anywhere in the
process; setting it afterwards, even one line later, silently keeps the
no-op default and every span goes nowhere. Measured directly: the first
version of this recipe set the provider inside a function called after the
import, and every run below returned ``not_submitted_no_genai_span``.

What is real: ``otel-neomundi``, ``semantic-kernel`` and its own
instrumentation, the OpenTelemetry SDK. What is simulated: the model
provider, through a minimal ``ChatCompletionClientBase`` subclass decorated
with Semantic Kernel's own ``@trace_chat_completion`` -- the same decorator
``OpenAIChatCompletionBase`` carries -- returning a response whose
``metadata["usage"]`` is a real-shaped ``CompletionUsage``, the same object
a real connector populates from the provider's own response. No account,
no key, no socket.

🔴 **What this recipe teaches, same lesson as Pydantic AI's.** Semantic
Kernel's instrumentation only sets ``gen_ai.usage.*`` when
``metadata["usage"]`` is a ``CompletionUsage`` instance (checked in
``decorators.py::_set_completion_response``) -- a connector that forgets to
populate it, or that invents a count instead of reading the provider's own
field, produces a span with no usage attributes at all. Configuration A
plays that omission; configuration B plays what a real connector does.

    pip install -e ".[examples]" semantic-kernel
    python examples/07_semantic_kernel_recipe.py

Exit code 0 means both configurations behaved exactly as described.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import ClassVar

import httpx
from neomundi import NeoMundiClient
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider

from otel_neomundi import NeoMundiSpanProcessor

os.environ.setdefault("SEMANTICKERNEL_EXPERIMENTAL_GENAI_ENABLE_OTEL_DIAGNOSTICS", "true")

#: Must happen before semantic_kernel's diagnostics module is first imported
#: anywhere in the process -- see the module docstring. One provider, shared
#: by both configurations below; NeoMundiSpanProcessor scopes per call via
#: ``processor.interaction()``, not per TracerProvider instance.
_PROVIDER = TracerProvider()
trace.set_tracer_provider(_PROVIDER)

from semantic_kernel.connectors.ai.chat_completion_client_base import ChatCompletionClientBase
from semantic_kernel.connectors.ai.completion_usage import CompletionUsage
from semantic_kernel.connectors.ai.prompt_execution_settings import PromptExecutionSettings
from semantic_kernel.contents.chat_history import ChatHistory
from semantic_kernel.contents.chat_message_content import ChatMessageContent
from semantic_kernel.contents.utils.author_role import AuthorRole
from semantic_kernel.utils.telemetry.model_diagnostics.decorators import trace_chat_completion

#: What a real provider's response would report for this exact exchange --
#: the same 12 / 2 the other examples' mocked OpenAI payload carries.
PROVIDER_INPUT_TOKENS = 12
PROVIDER_OUTPUT_TOKENS = 2


class _FakeChatCompletion(ChatCompletionClientBase):
    """Plays the provider: a real response, decorated exactly like a real connector."""

    MODEL_PROVIDER_NAME: ClassVar[str] = "fake-provider"
    declare_count: ClassVar[bool] = True

    @trace_chat_completion(MODEL_PROVIDER_NAME)
    async def _inner_get_chat_message_contents(
        self, chat_history: ChatHistory, settings: PromptExecutionSettings
    ) -> list[ChatMessageContent]:
        metadata: dict = {"id": "fake-0001"}
        if self.declare_count:
            metadata["usage"] = CompletionUsage(
                prompt_tokens=PROVIDER_INPUT_TOKENS, completion_tokens=PROVIDER_OUTPUT_TOKENS
            )
        return [
            ChatMessageContent(
                role=AuthorRole.ASSISTANT,
                ai_model_id="fake-model",
                content="Paris.",
                metadata=metadata,
            )
        ]

    async def _inner_get_streaming_chat_message_contents(
        self, chat_history, settings
    ):  # pragma: no cover
        raise NotImplementedError

    def service_url(self) -> str | None:
        return "https://provider.example.invalid"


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


async def _run(declare_count: bool) -> dict:
    processor = NeoMundiSpanProcessor(neomundi_client(), tracer_provider=_PROVIDER, submit=True)
    _PROVIDER.add_span_processor(processor)
    try:
        service = _FakeChatCompletion(ai_model_id="fake-model", declare_count=declare_count)
        history = ChatHistory()
        history.add_user_message("Capital of France, one word.")

        with processor.interaction() as interaction:
            replies = await service.get_chat_message_contents(
                chat_history=history, settings=PromptExecutionSettings()
            )
            if declare_count:
                interaction.declare(token_count=PROVIDER_INPUT_TOKENS + PROVIDER_OUTPUT_TOKENS)
            else:
                # Configuration A: the connector never populated metadata["usage"],
                # so the span carries no gen_ai.usage.* at all -- nothing to declare.
                interaction.declare(token_count=None)
        return {"outcome": interaction.outcome, "output": str(replies[0].content)}
    finally:
        processor.shutdown()


def check(result: dict, declare_count: bool) -> dict[str, bool]:
    outcome = result["outcome"]
    if not declare_count:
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


async def main_async() -> int:
    held = True
    for declare_count, config, title in (
        (False, "A", 'a connector that never populates metadata["usage"]'),
        (True, "B", "a connector that reports the provider's own usage"),
    ):
        result = await _run(declare_count)
        checks = check(result, declare_count)
        print(f"## configuration {config}: {title}")
        print(f"status        : {result['outcome'].status}")
        print(f"request_id    : {result['outcome'].request_id}")
        for name, ok in checks.items():
            print(f"{'PASS' if ok else 'FAIL'}  {name}")
        held &= all(checks.values())
        print()
    print(f"expected pattern (A refuses honestly, B measures): {held}")
    return 0 if held else 1


def main() -> int:
    return asyncio.run(main_async())


if __name__ == "__main__":
    sys.exit(main())

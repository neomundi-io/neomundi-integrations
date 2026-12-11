"""Test harness: no network, no real key, no cost.

Every request goes through `httpx.MockTransport`, which ships with httpx and
opens no socket. `https://example.invalid` is reserved by RFC 2606: if a mock
transport were ever forgotten, DNS resolution would fail rather than reach a
server.

The LLMs are real LlamaIndex `CustomLLM`s, driven through LlamaIndex's own
callback decorators, so every event the instrumentation sees is one the
dispatcher really emitted -- nothing is hand-built.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from llama_index.core.base.llms.types import (
    ChatMessage,
    ChatResponse,
    CompletionResponse,
    LLMMetadata,
    MessageRole,
)
from llama_index.core.llms import CustomLLM
from llama_index.core.llms.callbacks import llm_chat_callback, llm_completion_callback
from neomundi import NeoMundiClient

from llamaindex_neomundi import NeoMundiInstrumentation

TEST_API_KEY = "ct_test_0000000000000000000000000000"
TEST_BASE_URL = "https://example.invalid"
FIXTURES = Path(__file__).parent / "fixtures"
ANSWER = "Paris is the capital of France."


def load_fixture(name: str) -> dict[str, Any]:
    """A captured API response, without its `_fixture_*` provenance keys."""
    payload = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    return {k: v for k, v in payload.items() if not k.startswith("_fixture_")}


class Recorder:
    """Counts the requests the transport saw: `count == 0` is the proof nothing was billed."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []

    @property
    def count(self) -> int:
        return len(self.requests)

    def bodies(self) -> list[dict[str, Any]]:
        return [json.loads(r.content.decode("utf-8")) for r in self.requests]


def make_client(
    handler: Callable[[httpx.Request], httpx.Response] | None = None,
    *,
    recorder: Recorder | None = None,
) -> NeoMundiClient:
    payload = load_fixture("rest_complete_allow.json")

    def transport(request: httpx.Request) -> httpx.Response:
        if recorder is not None:
            recorder.requests.append(request)
        if handler is not None:
            return handler(request)
        return httpx.Response(200, json=payload)

    return NeoMundiClient(
        api_key=TEST_API_KEY,
        base_url=TEST_BASE_URL,
        transport=httpx.MockTransport(transport),
    )


def usage_raw(
    prompt_tokens: int = 12, completion_tokens: int = 7, model: str = "gpt-4o-2024-08-06"
) -> dict[str, Any]:
    """The `raw` an OpenAI-compatible provider returns: a `usage` block and the served model."""
    return {
        "model": model,
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        },
    }


class UsageLLM(CustomLLM):
    """A completion LLM that reports usage, as a provider does.

    Its `chat()` is `CustomLLM`'s: it calls `complete()` underneath, which is
    the nesting the instrumentation must not bill twice.
    """

    reply_raw: Any = None
    model: str = "gpt-4o"
    fail: bool = False
    chunks: int = 3

    @property
    def metadata(self) -> LLMMetadata:
        return LLMMetadata(model_name=self.model)

    @llm_completion_callback()
    def complete(self, prompt: str, formatted: bool = False, **kwargs: Any) -> CompletionResponse:
        if self.fail:
            raise ConnectionError("provider unreachable")
        return CompletionResponse(text=ANSWER, raw=self.reply_raw)

    @llm_completion_callback()
    def stream_complete(
        self, prompt: str, formatted: bool = False, **kwargs: Any
    ) -> Iterator[CompletionResponse]:
        def gen() -> Iterator[CompletionResponse]:
            text = ""
            for i in range(self.chunks):
                if self.fail and i == 1:
                    raise ConnectionError("stream cut")
                text += f"part{i} "
                last = i == self.chunks - 1
                yield CompletionResponse(
                    text=text, delta=f"part{i} ", raw=self.reply_raw if last else None
                )

        return gen()


class ChatUsageLLM(UsageLLM):
    """A chat-native LLM: `chat()` answers itself, with usage in `raw`."""

    @llm_chat_callback()
    def chat(self, messages: Any, **kwargs: Any) -> ChatResponse:
        if self.fail:
            raise TimeoutError("provider timed out")
        return ChatResponse(
            message=ChatMessage(role=MessageRole.ASSISTANT, content=ANSWER), raw=self.reply_raw
        )


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def client(recorder: Recorder) -> NeoMundiClient:
    return make_client(recorder=recorder)


@pytest.fixture
def instrument() -> Iterator[Callable[..., NeoMundiInstrumentation]]:
    """Build and attach an instrumentation; detach it whatever the test does.

    The dispatcher is process-global, so a test that left a handler attached
    would make every later test see two.
    """
    attached: list[NeoMundiInstrumentation] = []

    def build(*args: Any, **kwargs: Any) -> NeoMundiInstrumentation:
        inst = NeoMundiInstrumentation(*args, **kwargs).instrument()
        attached.append(inst)
        return inst

    yield build
    for inst in attached:
        inst.uninstrument()

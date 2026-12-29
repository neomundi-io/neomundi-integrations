"""Real PydanticAI objects, driven without a provider.

``StubModel`` is a real ``pydantic_ai.models.Model``: the wrapper under
test therefore exercises the real ``WrapperModel`` base class and the
real ``ModelResponse`` shape, not a lookalike.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace
from typing import Any

from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models import Model
from pydantic_ai.usage import RequestUsage


def usage(input_tokens: int | None = 31, output_tokens: int | None = 17) -> RequestUsage:
    """A ``RequestUsage`` as PydanticAI builds one from a provider body.

    ``None`` is rendered as the ``0`` PydanticAI itself would leave in
    place when the provider published nothing -- which is exactly the
    ambiguity ``provider_token_count`` exists to refuse.
    """
    return RequestUsage(
        input_tokens=0 if input_tokens is None else input_tokens,
        output_tokens=0 if output_tokens is None else output_tokens,
    )


class StubModel(Model):
    """A real ``Model`` that answers from a script instead of a provider."""

    def __init__(
        self,
        *,
        text: str = "FinCo reported 120 million EUR of revenue in 2025.",
        request_usage: RequestUsage | None = None,
        model_name: str = "stub-provider-model",
        served_name: str | None = "stub-provider-model-2026-01",
        raises: BaseException | None = None,
    ) -> None:
        self._text = text
        self._usage = usage() if request_usage is None else request_usage
        self._model_name = model_name
        self._served_name = served_name
        self._raises = raises
        self.requests: list[Any] = []

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def system(self) -> str:
        return "stub"

    async def request(
        self, messages: Any, model_settings: Any = None, model_request_parameters: Any = None
    ) -> ModelResponse:  # noqa: E501
        self.requests.append(messages)
        if self._raises is not None:
            raise self._raises
        return ModelResponse(
            parts=[TextPart(content=self._text)],
            usage=self._usage,
            model_name=self._served_name,
        )

    @asynccontextmanager
    async def request_stream(self, *args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        # pydantic-ai 2.85.0 wraps every `request_stream` in a timer that
        # reads `_request_start_ns` off whatever is yielded, so a bare
        # `object()` raises inside the library, not inside this package.
        yield SimpleNamespace(_request_start_ns=time.perf_counter_ns())


class BrokenNameModel(StubModel):
    """A model whose ``model_name`` raises. It must not break a run."""

    @property
    def model_name(self) -> str:
        raise RuntimeError("this model cannot name itself")


class StubSettings:
    """What FinRobot's ``FinRobotSettings`` looks like from a workflow.

    One method is called by every V2 workflow -- ``create_model`` -- plus
    whatever plain fields the workflow happens to read.
    """

    def __init__(self, model: Model, *, model_name: str = "openai:stub") -> None:
        self._model = model
        self.model_name = model_name
        self.created: list[tuple[Any, ...]] = []

    def create_model(self, *args: Any, **kwargs: Any) -> Model:
        self.created.append(args)
        return self._model

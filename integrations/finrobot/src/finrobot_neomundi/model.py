"""The PydanticAI ``Model`` wrapper that does the measuring.

``MeasuredModel`` delegates every call to the model FinRobot built and
adds nothing to the request. It reads what came back, decides whether an
observation can honestly be made, and submits it -- all after FinRobot's
call has already returned.
"""

from __future__ import annotations

import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import TYPE_CHECKING, Any

import neomundi
from neomundi import NeoMundiError
from pydantic_ai.models.wrapper import WrapperModel

from .outcomes import (
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_INTERNAL_ERROR,
    NOT_SUBMITTED_LOCAL_MODEL,
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_STREAMED,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT,
    SKIPPED_SAMPLING,
    SUBMITTED,
    TOKENS_PROVIDER_USAGE,
    Outcome,
)
from .recorder import LOCAL_MODEL_CLASSES, prompt_text

if TYPE_CHECKING:  # pragma: no cover - typing only
    from pydantic_ai.models import Model

    from .recorder import FinRobotRecorder

__all__ = ["MeasuredModel", "response_text", "provider_token_count"]


def response_text(response: Any) -> str:
    """The text the provider returned, as PydanticAI parsed it.

    Only ``TextPart`` content. A tool call is a structured request, not a
    reply the behavioural signals can read, so it contributes nothing
    rather than a serialisation of itself.
    """
    chunks: list[str] = []
    for part in getattr(response, "parts", ()) or ():
        if getattr(part, "part_kind", None) == "text":
            content = getattr(part, "content", None)
            if isinstance(content, str):
                chunks.append(content)
    return "".join(chunks)


def provider_token_count(usage: Any) -> int | None:
    """``input_tokens + output_tokens``, or ``None``.

    🔴 **The zero is the whole point.** PydanticAI's ``RequestUsage``
    fields default to ``0``, and a model whose provider published no
    ``usage`` block arrives here looking exactly like one that published
    zeros. No provider that actually served a completion reports zero
    input tokens, so a non-positive half is read as *absent*, never as a
    measured zero. An estimate in its place would be a fabricated
    measurement attributed to someone's application.
    """
    if usage is None:
        return None
    inputs = getattr(usage, "input_tokens", None)
    outputs = getattr(usage, "output_tokens", None)
    if not isinstance(inputs, int) or not isinstance(outputs, int):
        return None
    if isinstance(inputs, bool) or isinstance(outputs, bool):
        return None
    if inputs <= 0 or outputs <= 0:
        return None
    return inputs + outputs


class MeasuredModel(WrapperModel):
    """A ``Model`` that measures what the model it wraps actually did.

    Everything about the request is the wrapped model's: the messages,
    the settings, the parameters, the exception if it raises. This class
    adds a timer around the call and a submission after it.
    """

    def __init__(self, wrapped: Model, recorder: FinRobotRecorder) -> None:
        super().__init__(wrapped)
        self._recorder = recorder
        self._local_model = type(wrapped).__name__ in LOCAL_MODEL_CLASSES

    @property
    def recorder(self) -> FinRobotRecorder:
        return self._recorder

    async def request(self, *args: Any, **kwargs: Any) -> Any:
        recorder = self._recorder
        sequence = recorder._next_sequence()
        step = recorder.current_step
        base: dict[str, Any] = {
            "sequence": sequence,
            "step": step,
            "run_id": recorder.run_id,
            "model_requested": _safe_model_name(self.wrapped),
        }
        messages = args[0] if args else kwargs.get("messages")

        started = time.perf_counter()
        try:
            response = await super().request(*args, **kwargs)
        except BaseException as error:
            # FinRobot's own call failed. There is no complete interaction
            # to measure. The exception is the application's and is
            # re-raised untouched; only its class name is kept.
            #
            # 🔴 The class name is bound to a local HERE, not read inside
            # the lambda: Python unbinds `error` at the end of the
            # `except` block, and a closure that reaches for it later is a
            # NameError waiting for the one path nobody tests.
            failed_with = type(error).__name__
            elapsed = (time.perf_counter() - started) * 1000.0
            _safely(
                recorder,
                lambda: recorder._record(
                    Outcome(
                        **base,
                        status=NOT_SUBMITTED_APPLICATION_ERROR,
                        latency_ms=elapsed,
                        reason="FinRobot's model call raised; there is no complete "
                        "interaction to measure",
                        error_type=failed_with,
                    )
                ),
                base,
            )
            raise
        latency_ms = (time.perf_counter() - started) * 1000.0

        _safely(recorder, lambda: self._after(base, messages, response, latency_ms), base)
        return response

    @asynccontextmanager
    async def request_stream(self, *args: Any, **kwargs: Any) -> AsyncIterator[Any]:
        """Pass a streamed request through, unmeasured and unaltered.

        A stream's usage arrives incrementally and, on several providers,
        only when the caller asked for it. This package does not measure
        streams rather than measure them sometimes. FinRobot's V2
        workflows call ``agent.run``, not ``agent.run_stream``.
        """
        recorder = self._recorder
        sequence = recorder._next_sequence()
        _safely(
            recorder,
            lambda: recorder._record(
                Outcome(
                    sequence=sequence,
                    step=recorder.current_step,
                    run_id=recorder.run_id,
                    model_requested=_safe_model_name(self.wrapped),
                    status=NOT_SUBMITTED_STREAMED,
                    reason="streamed requests are not measured by this package",
                )
            ),
            {"sequence": sequence},
        )
        async with super().request_stream(*args, **kwargs) as stream:
            yield stream

    # -- internals --------------------------------------------------------

    def _after(
        self,
        base: dict[str, Any],
        messages: Any,
        response: Any,
        latency_ms: float,
    ) -> None:
        recorder = self._recorder
        base = dict(base)
        base["latency_ms"] = latency_ms
        base["model_served"] = getattr(response, "model_name", None)

        if self._local_model:
            recorder._record(
                Outcome(
                    **base,
                    status=NOT_SUBMITTED_LOCAL_MODEL,
                    reason=f"{type(self.wrapped).__name__} fabricates its replies in "
                    "process; its usage is not a provider count",
                )
            )
            return

        token_count = provider_token_count(getattr(response, "usage", None))
        if token_count is None:
            recorder._record(
                Outcome(
                    **base,
                    status=NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT,
                    reason="the provider published no usable input/output token "
                    "count; nothing is estimated and nothing is submitted",
                )
            )
            return

        prompt = prompt_text(messages or ())
        reply = response_text(response)
        base["token_count"] = token_count
        base["token_source"] = TOKENS_PROVIDER_USAGE
        base["prompt_length"] = len(prompt)
        base["response_length"] = len(reply)

        if not recorder._submit:
            recorder._record(
                Outcome(
                    **base,
                    status=NOT_SUBMITTED_LOCAL_ONLY,
                    reason="submit=False; the interaction was captured locally and "
                    "no socket was opened",
                )
            )
            return

        if not recorder._sampled(base["sequence"]):
            recorder._record(
                Outcome(
                    **base,
                    status=SKIPPED_SAMPLING,
                    reason="sample_rate excluded this request; no socket was opened "
                    "and nothing was billed",
                )
            )
            return

        self._send(base, prompt, reply)

    def _send(self, base: dict[str, Any], prompt: str, reply: str) -> None:
        recorder = self._recorder
        metadata = dict(recorder._metadata)
        metadata.setdefault("client_trace_id", _trace_id(recorder.run_id, base["sequence"]))
        if base.get("step"):
            metadata.setdefault("finrobot_step", str(base["step"]))
        try:
            result = recorder._client.govern(  # type: ignore[union-attr]
                token_count=base["token_count"],
                latency_ms=base["latency_ms"],
                prompt_length=base["prompt_length"],
                response_length=base["response_length"],
                model_name=base.get("model_served") or base.get("model_requested"),
                llm_prompt=prompt if recorder._send_text else None,
                llm_response=reply if recorder._send_text else None,
                source_type=recorder._source_type,
                mode=recorder._mode,
                metadata=metadata,
            )
        except NeoMundiError as error:
            recorder._record(
                Outcome(
                    **base,
                    status=NOT_SUBMITTED_TRANSPORT_ERROR,
                    reason="the measurement API could not be reached or refused the "
                    "submission; the FinRobot run was not affected",
                    error_type=type(error).__name__,
                )
            )
            return
        audit = getattr(result, "audit", None)
        version = getattr(audit, "measurement_version", None)
        verified = tuple(neomundi.API_CONTRACT.get("verified_measurement_versions", ()))
        recorder._record(
            Outcome(
                **base,
                status=SUBMITTED,
                submitted=True,
                request_id=getattr(result, "request_id", None),
                measurement_version=version,
                measurement_version_verified=(version in verified) if version else None,
            )
        )


def _trace_id(run_id: str | None, sequence: int) -> str:
    return f"{run_id or 'finrobot'}#{sequence}"


def _safe_model_name(model: Any) -> str | None:
    try:
        name = model.model_name
    except Exception:  # noqa: BLE001 - a model that cannot name itself is not an error
        return None
    return name if isinstance(name, str) else None


def _safely(recorder: FinRobotRecorder, action: Any, base: dict[str, Any]) -> None:
    """Run the measurement side and let nothing out of it reach FinRobot."""
    try:
        action()
    except BaseException as error:  # noqa: BLE001 - criterion 3: nothing escapes
        try:
            recorder._record(
                Outcome(
                    sequence=base.get("sequence"),
                    step=base.get("step"),
                    run_id=base.get("run_id"),
                    status=NOT_SUBMITTED_INTERNAL_ERROR,
                    reason="a defect in finrobot-neomundi; reported, never raised into FinRobot",
                    error_type=type(error).__name__,
                )
            )
        except BaseException:  # noqa: BLE001 - the log itself must not raise
            pass

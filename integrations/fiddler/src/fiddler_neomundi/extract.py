"""Turn one Fiddler span into a measurable interaction -- or refuse it, and say why.

This is where the connector's honesty lives. A Fiddler span is telemetry
recorded *after the fact*: there is no provider response object in hand and no
caller to ask. So every value submitted from here is one Fiddler stored, and
its provenance travels with it.

🔴 **The divergence from ``otel-neomundi``, stated once and loudly.**
``otel-neomundi`` refuses to submit a token count read from a span attribute:
at emission time the caller *does* hold the provider's response, so a span
attribute is a strictly weaker copy and preferring it would be a regression.
Pulling from Fiddler has no such alternative -- the stored attribute is the
only count that exists. This package therefore submits it, and:

* stamps ``token_source`` on every record so the weaker provenance is
  readable in the observation itself, never implied;
* refuses outright when the attribute is absent, or does not parse to a
  positive integer, rather than estimating one.

That is not "nothing is invented" softened: an estimate would be a fabricated
number, and a recorded number with a declared provenance is not. The decision
and its cost are written out in ``docs/ARCHITECTURE_DECISION.md``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from fiddler_neomundi.models import (
    ATTR_CONTEXT,
    ATTR_INPUT_SYSTEM,
    ATTR_INPUT_USER,
    ATTR_MODEL,
    ATTR_OUTPUT,
    ATTR_SYSTEM,
    FiddlerSpan,
)

__all__ = [
    "MeasurableInteraction",
    "Refusal",
    "extract",
    "TOKEN_SOURCE_TOTAL",
    "TOKEN_SOURCE_SUM",
    "NOT_MEASURABLE_NOT_LLM",
    "NOT_MEASURABLE_SPAN_ERROR",
    "NOT_MEASURABLE_NO_PROMPT",
    "NOT_MEASURABLE_NO_COMPLETION",
    "NOT_MEASURABLE_NO_TOKEN_COUNT",
    "NOT_MEASURABLE_INVALID_TOKEN_COUNT",
    "NOT_MEASURABLE_NO_LATENCY",
]

#: Where a submitted token count came from. Written into every record's
#: metadata, so a reader never has to assume the stronger provenance.
TOKEN_SOURCE_TOTAL = "fiddler_span_attribute_total_tokens"
TOKEN_SOURCE_SUM = "fiddler_span_attribute_input_plus_output_tokens"

NOT_MEASURABLE_NOT_LLM = "not_measurable_not_an_llm_span"
NOT_MEASURABLE_SPAN_ERROR = "not_measurable_span_error"
NOT_MEASURABLE_NO_PROMPT = "not_measurable_no_prompt"
NOT_MEASURABLE_NO_COMPLETION = "not_measurable_no_completion"
NOT_MEASURABLE_NO_TOKEN_COUNT = "not_measurable_no_token_count"
NOT_MEASURABLE_INVALID_TOKEN_COUNT = "not_measurable_invalid_token_count"
NOT_MEASURABLE_NO_LATENCY = "not_measurable_no_latency"


@dataclass(frozen=True)
class Refusal:
    """Why this span will not be measured. Carries no content, ever."""

    status: str
    reason: str
    span_id: str
    trace_id: str

    @property
    def measurable(self) -> bool:
        return False


@dataclass(frozen=True)
class MeasurableInteraction:
    """A Fiddler span read as one prompt and one completion.

    ``latency_ms`` is the duration Fiddler recorded for the host's own call,
    never a measurement's.
    """

    span_id: str
    trace_id: str
    prompt: str
    response: str
    token_count: int
    token_source: str
    latency_ms: float
    model_name: str | None = None
    provider: str | None = None
    session_id: str | None = None
    agent_name: str | None = None
    agent_id: str | None = None
    parent_span_id: str | None = None
    rag_context: tuple[str, ...] = ()

    @property
    def measurable(self) -> bool:
        return True

    def metadata(self, *, application_id: str | None = None) -> dict[str, Any]:
        """The correlation keys that let a reader walk back to the Fiddler span.

        🔴 No prompt, no completion and no key appears here. Only identifiers
        and the token-count provenance.
        """
        meta: dict[str, Any] = {
            "source": "fiddler",
            "fiddler_span_id": self.span_id,
            "fiddler_trace_id": self.trace_id,
            "token_source": self.token_source,
        }
        if application_id:
            meta["fiddler_application_id"] = application_id
        if self.session_id:
            meta["fiddler_session_id"] = self.session_id
        if self.parent_span_id:
            meta["fiddler_parent_span_id"] = self.parent_span_id
        if self.agent_name:
            meta["fiddler_agent_name"] = self.agent_name
        if self.agent_id:
            meta["fiddler_agent_id"] = self.agent_id
        return meta


def _positive_int(raw: str | None) -> int | None:
    """Parse a stored attribute to a positive integer, or give up.

    Fiddler serves every span attribute as a string, so this is where an
    ``int`` attribute becomes an ``int`` again -- and where it stops if it
    cannot. ``"12.0"``, ``"many"``, ``"0"`` and ``"-3"`` all stop here.
    """
    if raw is None:
        return None
    text = raw.strip()
    if not text:
        return None
    try:
        value = int(text, 10)
    except ValueError:
        return None
    return value if value > 0 else None


def _token_count(span: FiddlerSpan) -> tuple[int | None, str | None]:
    """The count Fiddler stored, with the provenance of how it was read."""
    total = _positive_int(span.concept("total_tokens"))
    if total is not None:
        return total, TOKEN_SOURCE_TOTAL
    # Fiddler documents total as the sum of the two halves. Adding two
    # RECORDED counts is arithmetic on stored values, not an estimate -- and
    # it is labelled differently so a reader can tell the two apart.
    prompt_tokens = _positive_int(span.concept("input_tokens"))
    completion_tokens = _positive_int(span.concept("output_tokens"))
    if prompt_tokens is not None and completion_tokens is not None:
        return prompt_tokens + completion_tokens, TOKEN_SOURCE_SUM
    return None, None


def _prompt(span: FiddlerSpan) -> str | None:
    """The user prompt, preferring the attribute Fiddler documents for it."""
    for candidate in (span.attribute(ATTR_INPUT_USER), span.input):
        if candidate and candidate.strip():
            return candidate
    return None


def _response(span: FiddlerSpan) -> str | None:
    for candidate in (span.attribute(ATTR_OUTPUT), span.output):
        if candidate and candidate.strip():
            return candidate
    return None


def _rag_context(span: FiddlerSpan) -> tuple[str, ...]:
    """Conversation history, when Fiddler stored it.

    ``gen_ai.llm.context`` is documented as "Conversation history (prior
    messages)". It is passed as a single context entry, unparsed: splitting it
    into turns would require guessing a format Fiddler does not declare.
    """
    context = span.attribute(ATTR_CONTEXT)
    return (context,) if context and context.strip() else ()


def extract(span: FiddlerSpan) -> MeasurableInteraction | Refusal:
    """One Fiddler span in, one measurable interaction or one refusal out.

    The order of the checks is the order in which a reader should understand
    them, cheapest and most structural first.
    """
    if (span.span_type or "").strip().lower() != "llm":
        return Refusal(
            status=NOT_MEASURABLE_NOT_LLM,
            reason=(
                f"fiddler.span.type is {span.span_type!r}, not 'llm': a tool, chain or "
                "agent span is not one prompt and one completion"
            ),
            span_id=span.span_id,
            trace_id=span.trace_id,
        )
    if span.is_error:
        return Refusal(
            status=NOT_MEASURABLE_SPAN_ERROR,
            reason=(
                "the span's OTel status is Error: the host's own call failed, so there "
                "is no complete interaction to measure"
            ),
            span_id=span.span_id,
            trace_id=span.trace_id,
        )
    prompt = _prompt(span)
    if prompt is None:
        return Refusal(
            status=NOT_MEASURABLE_NO_PROMPT,
            reason=(
                "no prompt was stored on this span: neither gen_ai.llm.input.user nor "
                "the input column carries text. Fiddler can be configured not to "
                "retain span content"
            ),
            span_id=span.span_id,
            trace_id=span.trace_id,
        )
    response = _response(span)
    if response is None:
        return Refusal(
            status=NOT_MEASURABLE_NO_COMPLETION,
            reason=(
                "no completion was stored on this span: neither gen_ai.llm.output nor "
                "the output column carries text"
            ),
            span_id=span.span_id,
            trace_id=span.trace_id,
        )
    count, token_source = _token_count(span)
    if count is None:
        present = [
            key
            for key in ("total_tokens", "input_tokens", "output_tokens")
            if span.concept(key) is not None
        ]
        if present:
            return Refusal(
                status=NOT_MEASURABLE_INVALID_TOKEN_COUNT,
                reason=(
                    "a token attribute is present but does not read as a positive "
                    f"integer (found {', '.join(present)}); Fiddler serves span "
                    "attributes as strings, and a count that will not parse is "
                    "refused rather than repaired"
                ),
                span_id=span.span_id,
                trace_id=span.trace_id,
            )
        return Refusal(
            status=NOT_MEASURABLE_NO_TOKEN_COUNT,
            reason=(
                "the span carries no gen_ai.usage token count, under its canonical "
                "concept or its verbatim key; nothing is estimated from the text"
            ),
            span_id=span.span_id,
            trace_id=span.trace_id,
        )
    latency = span.duration_ms
    if latency is None:
        return Refusal(
            status=NOT_MEASURABLE_NO_LATENCY,
            reason="the span has no usable duration; latency is observed or absent, never assumed",
            span_id=span.span_id,
            trace_id=span.trace_id,
        )
    assert token_source is not None  # set together with count
    return MeasurableInteraction(
        span_id=span.span_id,
        trace_id=span.trace_id,
        prompt=prompt,
        response=response,
        token_count=count,
        token_source=token_source,
        latency_ms=latency,
        model_name=span.attribute(ATTR_MODEL),
        provider=span.attribute(ATTR_SYSTEM),
        session_id=span.session_id,
        agent_name=span.agent_name,
        agent_id=span.agent_id,
        parent_span_id=span.parent_span_id,
        rag_context=_rag_context(span),
    )


def system_prompt(span: FiddlerSpan) -> str | None:
    """The system prompt, when Fiddler stored one. Not required to measure."""
    value = span.attribute(ATTR_INPUT_SYSTEM)
    return value if value and value.strip() else None


def describe(outcome: MeasurableInteraction | Refusal) -> Mapping[str, Any]:
    """A content-free summary, safe to print in an example or a log."""
    if isinstance(outcome, Refusal):
        return {
            "span_id": outcome.span_id,
            "trace_id": outcome.trace_id,
            "measurable": False,
            "status": outcome.status,
            "reason": outcome.reason,
        }
    return {
        "span_id": outcome.span_id,
        "trace_id": outcome.trace_id,
        "measurable": True,
        "token_count": outcome.token_count,
        "token_source": outcome.token_source,
        "latency_ms": outcome.latency_ms,
        "model_name": outcome.model_name,
        "prompt_length": len(outcome.prompt),
        "response_length": len(outcome.response),
    }

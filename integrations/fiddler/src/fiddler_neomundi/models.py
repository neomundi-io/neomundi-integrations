"""Typed view over what Fiddler's span query endpoint actually returns.

🔴 Every field here is a field of the ``Span`` schema served by
``POST /v3/spans/query``, as the OpenAPI document published at
docs.fiddler.ai/sdk-api/rest-api/spans/query-spans declares it (read
2026-12-28). Nothing is added, renamed or inferred: a vocabulary of our own
beside Fiddler's would be a third one, and the first to drift.

⚠ The one property of that schema that shapes this whole package:
``span_attributes`` values come back as **scalar strings**, including the
attributes Fiddler itself documents as ``int`` (``gen_ai.usage.*_tokens``).
The API layer unwraps ClickHouse's ``groupArrayMap`` to a single string. So a
token count read here is a string that must parse to a positive integer, and
anything else is a refusal rather than a repair.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "FiddlerSpan",
    "EvaluatorScore",
    "SPAN_TYPES",
    "SEMANTIC_TOKEN_CONCEPTS",
    "ATTR_INPUT_TOKENS",
    "ATTR_OUTPUT_TOKENS",
    "ATTR_TOTAL_TOKENS",
    "ATTR_SPAN_TYPE",
    "ATTR_MODEL",
    "ATTR_SYSTEM",
    "ATTR_INPUT_USER",
    "ATTR_INPUT_SYSTEM",
    "ATTR_OUTPUT",
    "ATTR_CONTEXT",
    "ATTR_TOOL_NAME",
    "ATTR_TOOL_INPUT",
    "ATTR_TOOL_OUTPUT",
    "ATTR_AGENT_NAME",
    "ATTR_AGENT_ID",
    "ATTR_CONVERSATION_ID",
]

#: The four values Fiddler accepts for ``fiddler.span.type``.
SPAN_TYPES = ("llm", "tool", "chain", "agent")

# --- the attribute keys Fiddler documents, verbatim ------------------------
#
# Source: docs.fiddler.ai/integrations/agentic-ai/attributes (read 2026-12-28),
# "Attribute Reference" table. These are the keys an instrumentation emits;
# Fiddler also resolves framework-specific keys to canonical concepts through
# `semantic_mapping`, which `extract.py` consults FIRST for exactly that
# reason.
ATTR_SPAN_TYPE = "fiddler.span.type"
ATTR_INPUT_TOKENS = "gen_ai.usage.input_tokens"
ATTR_OUTPUT_TOKENS = "gen_ai.usage.output_tokens"
ATTR_TOTAL_TOKENS = "gen_ai.usage.total_tokens"
ATTR_MODEL = "gen_ai.request.model"
ATTR_SYSTEM = "gen_ai.system"
ATTR_INPUT_USER = "gen_ai.llm.input.user"
ATTR_INPUT_SYSTEM = "gen_ai.llm.input.system"
ATTR_OUTPUT = "gen_ai.llm.output"
ATTR_CONTEXT = "gen_ai.llm.context"
ATTR_TOOL_NAME = "gen_ai.tool.name"
ATTR_TOOL_INPUT = "gen_ai.tool.input"
ATTR_TOOL_OUTPUT = "gen_ai.tool.output"
ATTR_AGENT_NAME = "gen_ai.agent.name"
ATTR_AGENT_ID = "gen_ai.agent.id"
ATTR_CONVERSATION_ID = "gen_ai.conversation.id"

#: The canonical concept names Fiddler's ``semantic_mapping`` uses for token
#: counts. Documented beside the field itself: "span_attributes[
#: semantic_mapping['input_tokens']] gives the input token count".
SEMANTIC_TOKEN_CONCEPTS = {
    "input_tokens": ATTR_INPUT_TOKENS,
    "output_tokens": ATTR_OUTPUT_TOKENS,
    "total_tokens": ATTR_TOTAL_TOKENS,
}


def _as_str(value: Any) -> str | None:
    """A span attribute value, or ``None``. Never a coerced number."""
    if isinstance(value, str):
        return value
    # The documented contract is `string`, so a non-string is an unexpected
    # shape. It is reported as absent rather than stringified, because
    # stringifying is exactly the invention this library refuses.
    return None


@dataclass(frozen=True)
class EvaluatorScore:
    """One of Fiddler's OWN evaluator outputs on a span.

    Read-only here: this package never writes an evaluator score, and the
    API would refuse it -- ``source: evaluator`` is rejected on create.
    """

    evaluator_rule_name: str
    output_name: str
    value: float | None = None
    label: str | None = None

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> EvaluatorScore | None:
        rule = payload.get("evaluator_rule_name")
        output = payload.get("output_name")
        if not isinstance(rule, str) or not isinstance(output, str):
            return None
        raw_value = payload.get("value")
        numeric = isinstance(raw_value, (int, float)) and not isinstance(raw_value, bool)
        label = payload.get("label")
        return cls(
            evaluator_rule_name=rule,
            output_name=output,
            value=float(raw_value) if numeric else None,
            label=label if isinstance(label, str) else None,
        )


@dataclass(frozen=True)
class FiddlerSpan:
    """One row of ``POST /v3/spans/query``.

    Only ``span_id``, ``trace_id``, ``name``, ``status_code``, ``start_time``
    and ``duration`` are required by the served schema; everything else is
    nullable there and stays nullable here.
    """

    span_id: str
    trace_id: str
    name: str
    status_code: str
    start_time: str
    duration: int
    parent_span_id: str | None = None
    session_id: str | None = None
    span_type: str | None = None
    status_message: str | None = None
    agent_id: str | None = None
    agent_name: str | None = None
    input: str | None = None
    output: str | None = None
    span_attributes: Mapping[str, str | None] = field(default_factory=dict)
    resource_attributes: Mapping[str, str | None] = field(default_factory=dict)
    semantic_mapping: Mapping[str, str] = field(default_factory=dict)
    service_name: str | None = None
    span_kind: str | None = None
    evaluators: Sequence[EvaluatorScore] = field(default_factory=tuple)

    # -- derived, and only from fields the server served -------------------

    @property
    def is_error(self) -> bool:
        """Fiddler serves the OTel status as a string: ``Ok``/``Error``/``Unset``."""
        return self.status_code.strip().lower() == "error"

    @property
    def duration_ms(self) -> float | None:
        """The HOST's call duration, in milliseconds.

        🔴 This is the span Fiddler recorded for the application's own call.
        It is never the duration of a NeoMundi measurement -- which is what
        acceptance criterion 4 of CONTRIBUTING.md requires.
        """
        if isinstance(self.duration, bool) or not isinstance(self.duration, int):
            return None
        if self.duration < 0:
            return None
        return self.duration / 1_000_000

    def attribute(self, key: str) -> str | None:
        return _as_str(self.span_attributes.get(key))

    def concept(self, concept_name: str) -> str | None:
        """Read a value by Fiddler's canonical concept name, then by key.

        ``semantic_mapping`` is consulted FIRST because it is the only route
        that works across frameworks: a LangGraph trace and a Strands trace
        carry different verbatim keys for the same concept, and Fiddler
        resolves both. The verbatim fallback covers the documented case where
        ``semantic_mapping`` is absent -- the served schema says it is
        "only populated by the V2 code path".
        """
        mapped = self.semantic_mapping.get(concept_name)
        if isinstance(mapped, str) and mapped:
            value = self.attribute(mapped)
            if value is not None:
                return value
        fallback = SEMANTIC_TOKEN_CONCEPTS.get(concept_name)
        return self.attribute(fallback) if fallback else None

    @classmethod
    def from_payload(cls, payload: Mapping[str, Any]) -> FiddlerSpan | None:
        """Build a span, or ``None`` when a required field is missing or mistyped.

        A malformed row is dropped and counted by the caller rather than
        repaired: a span whose identity cannot be read cannot carry a
        measurement back to anything.
        """
        span_id = payload.get("span_id")
        trace_id = payload.get("trace_id")
        name = payload.get("name")
        status_code = payload.get("status_code")
        start_time = payload.get("start_time")
        duration = payload.get("duration")
        if not isinstance(span_id, str) or not span_id:
            return None
        if not isinstance(trace_id, str) or not trace_id:
            return None
        if not isinstance(name, str):
            return None
        if not isinstance(status_code, str):
            return None
        if not isinstance(start_time, str):
            return None
        if isinstance(duration, bool) or not isinstance(duration, int):
            return None

        def _mapping(key: str) -> dict[str, str | None]:
            raw = payload.get(key)
            if not isinstance(raw, Mapping):
                return {}
            return {str(k): _as_str(v) for k, v in raw.items()}

        raw_semantic = payload.get("semantic_mapping")
        semantic: dict[str, str] = {}
        if isinstance(raw_semantic, Mapping):
            semantic = {str(k): v for k, v in raw_semantic.items() if isinstance(v, str)}

        raw_evaluators = payload.get("evaluators")
        evaluators: list[EvaluatorScore] = []
        if isinstance(raw_evaluators, Sequence) and not isinstance(raw_evaluators, (str, bytes)):
            for entry in raw_evaluators:
                if isinstance(entry, Mapping):
                    parsed = EvaluatorScore.from_payload(entry)
                    if parsed is not None:
                        evaluators.append(parsed)

        def _text(key: str) -> str | None:
            value = payload.get(key)
            return value if isinstance(value, str) else None

        return cls(
            span_id=span_id,
            trace_id=trace_id,
            name=name,
            status_code=status_code,
            start_time=start_time,
            duration=duration,
            parent_span_id=_text("parent_span_id"),
            session_id=_text("session_id"),
            span_type=_text("span_type"),
            status_message=_text("status_message"),
            agent_id=_text("agent_id"),
            agent_name=_text("agent_name"),
            input=_text("input"),
            output=_text("output"),
            span_attributes=_mapping("span_attributes"),
            resource_attributes=_mapping("resource_attributes"),
            semantic_mapping=semantic,
            service_name=_text("service_name"),
            span_kind=_text("span_kind"),
            evaluators=tuple(evaluators),
        )

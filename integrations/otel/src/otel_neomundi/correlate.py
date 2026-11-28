"""Join a model span with the tool span whose result it consumed.

**0.2.0.** 🔴 **Read-only, and it submits nothing.** It touches no client, no
socket and no interaction: it reads spans the application already has and
answers one question — *which tool result did this model call consume?*

Why it is here and not in a host-specific package: the attributes it reads are
**conventions**, not one vendor's fields. A host that names its result carrier
differently is an **entry in a tuple**, not a branch of code.

| carrier | written by |
|---|---|
| ``gen_ai.tool.call.result`` | OpenTelemetry GenAI semantic conventions (experimental) |
| ``gcp.vertex.agent.tool_response`` | Google ADK, telemetry schema 1 |
| ``traceloop.entity.output`` | OpenLLMetry |

🔴 **It refuses rather than guesses.** Four closed refusals, and each names what
was missing. ⚠ In particular: several candidate tool spans in one trace produce
``ambiguous_tool_spans`` — **never a pick**.

⚠ **An empty carrier is not a result.** Google ADK writes exactly ``"{}"`` when
content capture is off, so a naive truth test would report a successful join
carrying nothing.

🟢 **Measured, ``google-adk`` 2.15.1**: the join works on telemetry schema 2 —
the default — as soon as ``OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT``
is ``SPAN_ONLY`` or ``SPAN_AND_EVENT``. 🔴 **And that switch puts tool content on
spans**: if the tool handles personal data, so does the telemetry. Decide it on
purpose.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

__all__ = [
    "Join",
    "NO_ANCHOR",
    "NO_TOOL_SPAN",
    "RESULT_NOT_CAPTURED",
    "AMBIGUOUS_TOOL_SPANS",
    "REFUSALS",
    "RESULT_CARRIERS",
    "join",
]

_OPERATION = "gen_ai.operation.name"
_TOOL_OPERATION = "execute_tool"
_TOOL_NAME = ("gen_ai.tool.name", "gcp.vertex.agent.tool_name")

#: 🔴 Data, not code. A new host is an entry here.
RESULT_CARRIERS: tuple[str, ...] = (
    "gcp.vertex.agent.tool_response",
    "gen_ai.tool.call.result",
    "traceloop.entity.output",
)

#: Strings that look like a result and are not one. ADK writes ``"{}"``.
_EMPTY = frozenset({"", "{}", "[]", "null", "none", "n/a", "<not specified>"})

#: No model span to anchor the join on.
NO_ANCHOR = "no_anchor"
#: The trace carries no tool span.
NO_TOOL_SPAN = "no_tool_span_in_trace"
#: A tool span exists, but no declared carrier holds a non-empty result.
RESULT_NOT_CAPTURED = "tool_result_not_captured"
#: Several tool spans could be the one. Which is meant is not guessed.
AMBIGUOUS_TOOL_SPANS = "ambiguous_tool_spans"

REFUSALS = (NO_ANCHOR, NO_TOOL_SPAN, RESULT_NOT_CAPTURED, AMBIGUOUS_TOOL_SPANS)


@dataclass(frozen=True)
class Join:
    """The verdict. ``joined`` is true only when ``result`` is non-empty."""

    joined: bool
    refusal: str | None = None
    carrier: str | None = None
    tool_name: str | None = None
    result: str | None = None
    trace_id: str | None = None


def _attributes(span: Any) -> dict[str, Any]:
    return dict(getattr(span, "attributes", None) or {})


def _trace_id(span: Any) -> str | None:
    context = getattr(span, "context", None)
    identifier = getattr(context, "trace_id", None)
    if isinstance(identifier, int):
        return format(identifier, "032x")
    return identifier if isinstance(identifier, str) else None


def _span_id(span: Any) -> str | None:
    context = getattr(span, "context", None)
    identifier = getattr(context, "span_id", None)
    if isinstance(identifier, int):
        return format(identifier, "016x")
    return identifier if isinstance(identifier, str) else None


def _carrier_of(attributes: dict[str, Any]) -> tuple[str | None, str | None]:
    """The first declared carrier holding something, or ``(None, None)``."""
    for carrier in RESULT_CARRIERS:
        value = attributes.get(carrier)
        if value is None:
            continue
        text = value if isinstance(value, str) else str(value)
        if text.strip().casefold() not in _EMPTY:
            return carrier, text
    return None, None


def join(spans: Any, *, trace_id: str | None = None,
         model_span_id: str | None = None) -> Join:
    """Find the tool result the model call consumed. 🔴 Never raises.

    ``spans`` is any iterable of ended spans — what an in-memory exporter or a
    span-processor collection already gives. ``trace_id`` and ``model_span_id``
    come from an :class:`~otel_neomundi.Outcome`.
    """
    try:
        spans = list(spans or [])
        if trace_id is None and model_span_id is None:
            return Join(False, NO_ANCHOR, trace_id=None)

        if trace_id is None:
            for span in spans:
                if _span_id(span) == model_span_id:
                    trace_id = _trace_id(span)
                    break
        if trace_id is None:
            return Join(False, NO_ANCHOR)

        outils = [
            span for span in spans
            if _trace_id(span) == trace_id
            and _attributes(span).get(_OPERATION) == _TOOL_OPERATION
        ]
        if not outils:
            return Join(False, NO_TOOL_SPAN, trace_id=trace_id)

        porteurs = []
        for span in outils:
            attributes = _attributes(span)
            carrier, result = _carrier_of(attributes)
            if carrier is not None:
                nom = next((attributes[k] for k in _TOOL_NAME if attributes.get(k)),
                           None)
                porteurs.append((carrier, result, nom))

        if not porteurs:
            return Join(False, RESULT_NOT_CAPTURED, trace_id=trace_id)
        if len(porteurs) > 1:
            # 🔴 Deux resultats d'outil dans une trace : lequel le modele a
            # consomme n'est pas lisible du span. On refuse.
            return Join(False, AMBIGUOUS_TOOL_SPANS, trace_id=trace_id)

        carrier, result, nom = porteurs[0]
        return Join(True, None, carrier, nom if isinstance(nom, str) else None,
                    result, trace_id)
    except Exception:  # noqa: BLE001 - same rule 2 as the processor
        return Join(False, NO_ANCHOR)

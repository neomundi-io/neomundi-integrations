"""Read a Model Armor sanitization result, whatever shape the caller holds.

Pure: no network, no NeoMundi client, and **no `google-cloud-modelarmor`
import**. A test reads the syntax tree to establish that last point.

Two shapes reach callers in practice and both are read here:

* the **REST/JSON** form, camelCase — `filterMatchState`, `executionState`;
* the **Python SDK** form, snake_case attributes on proto-plus objects —
  `filter_match_state`, `execution_state`.

Reading by key in both spellings is what lets the offline suite run with
the vendor package absent, and what keeps a field Google adds later from
breaking the read.
"""

from __future__ import annotations

from typing import Any

from model_armor_neomundi.models import (
    FILTER_FAMILIES,
    FilterOutcome,
    ScanVerdict,
)


def _get(obj: Any, *names: str) -> Any:
    """Fetch the first of `names` present, as a key or as an attribute."""
    for name in names:
        if isinstance(obj, dict):
            if name in obj:
                return obj[name]
        elif hasattr(obj, name):
            return getattr(obj, name)
    return None


def _camel(snake: str) -> str:
    head, *rest = snake.split("_")
    return head + "".join(part.title() for part in rest)


def _enum(value: Any) -> str | None:
    """Enum values arrive as a name, an `Enum`, or an int. Only a name is read.

    🔴 An integer is deliberately NOT mapped back to a name. The mapping
    lives in the vendor's protos, this module does not import them, and
    inventing it here would be a guess wearing a fact's clothes. The caller
    gets `None` and the absence is visible.
    """
    if value is None:
        return None
    if isinstance(value, str):
        return value
    name = getattr(value, "name", None)
    return name if isinstance(name, str) else None


def _filter_outcome(name: str, payload: Any) -> FilterOutcome:
    """Read one entry of `filter_results`, whichever family it carries."""
    for family in FILTER_FAMILIES:
        body = _get(payload, family, _camel(family))
        if body is None:
            continue
        per_type: dict[str, str] = {}
        raw_types = _get(body, "rai_filter_type_results", "raiFilterTypeResults")
        if isinstance(raw_types, dict):
            for harm, entry in raw_types.items():
                state = _enum(_get(entry, "match_state", "matchState"))
                if state is not None:
                    per_type[str(harm)] = state
        return FilterOutcome(
            name=str(name),
            family=family,
            execution_state=_enum(_get(body, "execution_state", "executionState")),
            match_state=_enum(_get(body, "match_state", "matchState")),
            confidence_level=_enum(_get(body, "confidence_level", "confidenceLevel")),
            per_type=per_type,
        )
    # A family this connector does not know is reported as present and
    # unread, never silently dropped: a filter nobody read is not a filter
    # that found nothing.
    return FilterOutcome(name=str(name), family=None)


def read_sanitization_result(
    payload: Any,
    *,
    text: str | None = None,
    template: str | None = None,
    operation: str | None = None,
) -> ScanVerdict:
    """Read a `SanitizationResult`, or the response that wraps one.

    `text`, `template` and `operation` are supplied by the caller because
    🔴 **Model Armor's response carries none of them** — no echo of what was
    scanned, no template name, no request id, no timestamp. A verdict can
    only be tied to the call that produced it by whoever made the call.
    """
    # `sanitizeUserPrompt` / `sanitizeModelResponse` wrap the result.
    inner = _get(payload, "sanitization_result", "sanitizationResult")
    result = inner if inner is not None else payload

    raw_filters = _get(result, "filter_results", "filterResults")
    filters: list[FilterOutcome] = []
    if isinstance(raw_filters, dict):
        for name, entry in sorted(raw_filters.items()):
            filters.append(_filter_outcome(name, entry))

    return ScanVerdict(
        invocation_result=_enum(_get(result, "invocation_result", "invocationResult")),
        filter_match_state=_enum(_get(result, "filter_match_state", "filterMatchState")),
        filters=tuple(filters),
        text=text,
        template=template,
        operation=operation,
    )

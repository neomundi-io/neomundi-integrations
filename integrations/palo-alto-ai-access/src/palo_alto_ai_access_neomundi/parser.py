"""Parse one JSON record of Palo Alto's "AI Conversation Log" -- metadata only.

🔴 **This module never reads `content` or `content_extracted`, even when
present in the input.** It is not enough to simply not declare them on
`AIConversationLogRecord` (see models.py) -- `_require`/`.get()` calls
below name every field this module does read, and `content`/
`content_extracted` are not among them, by construction. A dedicated
test (`tests/test_parser.py::test_never_reads_content_fields_even_when_present`)
proves a raw record carrying real-looking content never surfaces it
anywhere in the parsed output.
"""

from __future__ import annotations

import json

from palo_alto_ai_access_neomundi.models import AIConversationLogRecord, parse_palo_alto_datetime


class ParseError(ValueError):
    """A line is not valid JSON, or is missing a field this module requires."""


def _dotted(obj: dict, path: str) -> str | None:
    """Read a dotted field like `action.value` from a nested JSON object.

    Palo Alto's own field reference names these fields with a dot
    (`action.value`, `verdict.value`, `app_classification.value`) --
    this reads the real nested shape (`{"action": {"value": "Allow"}}`),
    not a flattened key literally containing a dot.
    """
    node: object = obj
    for part in path.split("."):
        if not isinstance(node, dict) or part not in node:
            return None
        node = node[part]
    return str(node) if node not in (None, "") else None


def _require(obj: dict, field: str) -> object:
    if field not in obj or obj[field] in (None, ""):
        raise ParseError(f"missing required field {field!r}")
    return obj[field]


def parse_line(line: str) -> AIConversationLogRecord:
    """Parse one AI Conversation Log JSON line into metadata fields only."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ParseError(f"not valid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ParseError(f"expected a JSON object, got {type(obj).__name__}")

    try:
        when = parse_palo_alto_datetime(str(_require(obj, "time_generated")))
    except (ValueError, OverflowError) as exc:
        raise ParseError(
            f"unparseable time_generated {obj.get('time_generated')!r}: {exc}"
        ) from exc

    high_res_raw = obj.get("time_generated_high_res")
    try:
        when_high_res = parse_palo_alto_datetime(str(high_res_raw)) if high_res_raw else when
    except (ValueError, OverflowError) as exc:
        raise ParseError(f"unparseable time_generated_high_res {high_res_raw!r}: {exc}") from exc

    action = _dotted(obj, "action.value")
    if not action:
        raise ParseError("missing required field 'action.value'")

    intents = obj.get("prompt_intents") or []
    topics = obj.get("prompt_topics") or []

    return AIConversationLogRecord(
        time_generated=when,
        time_generated_high_res=when_high_res,
        user_id=obj.get("user_id") or None,
        app_name=obj.get("app_name") or None,
        app_id=obj.get("app_id") or None,
        vendor_name=obj.get("vendor_name") or None,
        url=obj.get("url") or None,
        conversation_id=obj.get("conversation_id") or None,
        session_key=obj.get("session_key") or None,
        action=action,
        verdict=_dotted(obj, "verdict.value"),
        app_classification=_dotted(obj, "app_classification.value"),
        prompt_intents=tuple(str(i) for i in intents) if isinstance(intents, list) else (),
        prompt_topics=tuple(str(t) for t in topics) if isinstance(topics, list) else (),
        channel=_dotted(obj, "channel.value"),
    )


def extract_domain(record: AIConversationLogRecord) -> str | None:
    """The destination domain of the GenAI API endpoint -- never a path.

    `url` is documented as "URL of the GenAI application API endpoint
    that received the prompt" -- the destination, read only far enough
    to recover the host, never a path or query string.
    """
    if not record.url:
        return None
    without_scheme = record.url.split("://", maxsplit=1)
    rest = without_scheme[1] if len(without_scheme) == 2 else without_scheme[0]
    host = rest.split("/", maxsplit=1)[0].split(":", maxsplit=1)[0].split("@")[-1]
    return host.lower().rstrip(".") if host else None

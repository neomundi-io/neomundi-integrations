"""Parse one flattened Netskope event record.

Netskope's own REST API v2 event endpoints return a paginated JSON
envelope (the exact wrapper shape was not independently confirmed
against a primary source in this session). This module sidesteps that
uncertainty by reading one already-flattened JSON object **per line**
(NDJSON) -- the same convention this connector's caller is expected to
produce from Netskope's API response the same way a caller already
flattens a Cloudflare Logpush batch or a Palo Alto Strata Logging
Service export for `cloudflare_one_neomundi`/`palo_alto_ai_access_neomundi`.
This keeps the connector's own scope to fields this session has
actually confirmed, rather than guessing at an API envelope.
"""

from __future__ import annotations

import json

from netskope_neomundi.models import NetskopeEvent, parse_netskope_timestamp


class ParseError(ValueError):
    """A line is not valid JSON, or is missing a field this module requires."""


def _require(obj: dict, field: str) -> object:
    if field not in obj or obj[field] in (None, ""):
        raise ParseError(f"missing required field {field!r}")
    return obj[field]


def _optional_int(obj: dict, field: str) -> int | None:
    value = obj.get(field)
    return int(value) if value is not None else None


def parse_line(line: str) -> NetskopeEvent:
    """Parse one flattened Netskope event JSON line into metadata fields only."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ParseError(f"not valid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ParseError(f"expected a JSON object, got {type(obj).__name__}")

    try:
        when = parse_netskope_timestamp(_require(obj, "timestamp"))
    except (ValueError, OverflowError, TypeError) as exc:
        raise ParseError(f"unparseable timestamp {obj.get('timestamp')!r}: {exc}") from exc

    return NetskopeEvent(
        timestamp=when,
        user=obj.get("user") or None,
        device=obj.get("device") or None,
        app=obj.get("app") or None,
        domain=obj.get("domain") or None,
        url=obj.get("url") or None,
        numbytes=_optional_int(obj, "numbytes"),
        client_bytes=_optional_int(obj, "client_bytes"),
        server_bytes=_optional_int(obj, "server_bytes"),
        appcategory=obj.get("appcategory") or None,
        ccl=obj.get("ccl") or None,
        action=obj.get("action") or None,
        activity=obj.get("activity") or None,
    )


def extract_domain(event: NetskopeEvent) -> str | None:
    """The destination domain -- prefers `domain`, falls back to `url`'s host.

    Netskope documents `domain` as "domain name extracted from HTTP host
    header or SNI" -- already a bare host, never a path. `url` is used
    only when `domain` is absent, same fallback discipline as
    `cloudflare_one_neomundi.extract_http_domain`.
    """
    if event.domain:
        return event.domain.lower().rstrip(".")
    if not event.url:
        return None
    without_scheme = event.url.split("://", maxsplit=1)
    rest = without_scheme[1] if len(without_scheme) == 2 else without_scheme[0]
    authority = rest.split("/", maxsplit=1)[0]
    host = authority.rsplit("@", maxsplit=1)[-1].split(":", maxsplit=1)[0]
    return host.lower().rstrip(".") if host else None

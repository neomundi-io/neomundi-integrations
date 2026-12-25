"""Parse one Logpush NDJSON line into a `gateway_http` or `gateway_network` record.

Logpush delivers newline-delimited JSON (NDJSON), gzipped, to the
destination configured on the Logpush job -- one dataset per job
(https://developers.cloudflare.com/logs/get-started/, read 2026-12-25:
a Logpush job is created for exactly one dataset). This module therefore
never guesses which dataset a line belongs to: the caller names it,
matching how a real Logpush job is actually configured.

This module imports nothing from Cloudflare and executes no Cloudflare
code: it only ever reads text handed to it by the caller (see pipeline.py
for reading an actual downloaded batch file).
"""

from __future__ import annotations

import json

from cloudflare_one_neomundi.models import (
    GatewayHttpRecord,
    GatewayNetworkRecord,
    parse_cloudflare_datetime,
)


class ParseError(ValueError):
    """A line is not valid JSON, or is missing a field this module requires.

    Raised, never swallowed -- a caller that wants to skip unparseable
    lines decides that explicitly (see tailer.py), matching the `squid`
    connector's own refusal to misread or silently drop a line.
    """


def _load_object(line: str) -> dict:
    try:
        obj = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ParseError(f"not valid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ParseError(f"expected a JSON object, got {type(obj).__name__}")
    return obj


def _require(obj: dict, field: str) -> object:
    if field not in obj or obj[field] in (None, ""):
        raise ParseError(f"missing required field {field!r}")
    return obj[field]


def parse_http_line(line: str) -> GatewayHttpRecord:
    """Parse one `gateway_http` Logpush NDJSON line."""
    obj = _load_object(line)
    try:
        when = parse_cloudflare_datetime(_require(obj, "Datetime"))
    except (ValueError, OverflowError) as exc:
        raise ParseError(f"unparseable Datetime {obj.get('Datetime')!r}: {exc}") from exc

    status = obj.get("HTTPStatusCode")
    return GatewayHttpRecord(
        datetime=when,
        email=obj.get("Email") or None,
        user_id=obj.get("UserID") or None,
        device_id=obj.get("DeviceID") or None,
        action=str(_require(obj, "Action")),
        http_host=obj.get("HTTPHost") or None,
        url=obj.get("URL") or None,
        http_method=str(_require(obj, "HTTPMethod")),
        http_status_code=int(status) if status not in (None, "") else None,
        request_id=obj.get("RequestID") or None,
        session_id=obj.get("SessionID") or None,
    )


def parse_network_line(line: str) -> GatewayNetworkRecord:
    """Parse one `gateway_network` Logpush NDJSON line."""
    obj = _load_object(line)
    try:
        when = parse_cloudflare_datetime(_require(obj, "Datetime"))
    except (ValueError, OverflowError) as exc:
        raise ParseError(f"unparseable Datetime {obj.get('Datetime')!r}: {exc}") from exc

    return GatewayNetworkRecord(
        datetime=when,
        email=obj.get("Email") or None,
        user_id=obj.get("UserID") or None,
        device_id=obj.get("DeviceID") or None,
        action=str(_require(obj, "Action")),
        sni=obj.get("SNI") or None,
        resolved_fqdn=obj.get("ResolvedFQDN") or None,
        transport_protocol=obj.get("TransportProtocol") or None,
        session_id=obj.get("SessionID") or None,
    )


def extract_http_domain(record: GatewayHttpRecord) -> str | None:
    """The destination domain of a `gateway_http` record -- never a path.

    `HTTPHost` is preferred (the decrypted `Host` header, documented as
    "Content of the host header in the HTTP request"). `URL` is read only
    far enough to recover its host when `HTTPHost` is absent -- never far
    enough to read a path or query string, matching the `squid`
    connector's own `extract_domain` discipline.
    """
    if record.http_host:
        return record.http_host.lower().rstrip(".")
    if record.url:
        without_scheme = record.url.split("://", maxsplit=1)
        rest = without_scheme[1] if len(without_scheme) == 2 else without_scheme[0]
        host = rest.split("/", maxsplit=1)[0].split(":", maxsplit=1)[0].split("@")[-1]
        return host.lower().rstrip(".") if host else None
    return None


def extract_network_domain(record: GatewayNetworkRecord) -> str | None:
    """The destination domain of a `gateway_network` record.

    `SNI` is preferred (what Gateway actually observed on the wire,
    without decrypting); `ResolvedFQDN` ("the fully qualified domain name
    of the destination") is the fallback when a session carried no SNI
    (e.g. a non-TLS session).
    """
    if record.sni:
        return record.sni.lower().rstrip(".")
    if record.resolved_fqdn:
        return record.resolved_fqdn.lower().rstrip(".")
    return None

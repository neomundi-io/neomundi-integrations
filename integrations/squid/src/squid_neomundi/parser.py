"""Parse one line of Squid's native-format `access.log`.

The native format is Squid's compiled-in default (no `logformat` directive
needed): `%ts.%03tu %6tr %>a %Ss/%03>Hs %<st %rm %ru %[un %Sh/%<A %mt`
(https://www.squid-cache.org/Doc/config/access_log/, read 2026-12-25).
A deployment that overrides `logformat` (e.g. to the Apache `combined`
style some guides suggest) produces lines this parser will refuse rather
than misparse -- see `ParseError` below and LIMITATIONS.md #4.

This module imports nothing from Squid itself and executes no Squid code:
it only ever reads text lines handed to it by the caller (see tailer.py).
"""

from __future__ import annotations

from squid_neomundi.models import AccessLogLine, utc_from_squid_timestamp

#: Squid's own grammar for the hierarchy/status field: `%Ss/%03>Hs`. The
#: hyphen is documented as the value when no HTTP status was produced
#: (e.g. a blocked or failed request) -- kept as `0`, never guessed.
_NO_STATUS = "-"


class ParseError(ValueError):
    """A line does not match the native Squid access-log format.

    Raised, never swallowed: a caller that wants to skip unparseable lines
    (e.g. a stray blank line, or a deployment that logs a banner on
    rotation) decides that explicitly -- this module never discards a line
    silently, so a logformat mismatch is loud instead of a connector that
    quietly measures nothing and never says why.
    """


def parse_line(line: str) -> AccessLogLine:
    """Parse one native-format access-log line, or raise `ParseError`.

    Splits on whitespace into exactly the fields the native format
    declares, in order. `%ru` (the request URL) is the one field that can
    itself contain no whitespace by Squid's own construction (URLs are
    logged already escaped), so a fixed-count split from the left is safe
    -- confirmed against Squid's own source convention of space-joining
    these fields with no quoting, unlike `%rm` (method) or `%[un`
    (identity), both of which are single tokens by protocol construction
    too (`-` when absent).
    """
    raw = line.rstrip("\n")
    if not raw.strip():
        raise ParseError("blank line")

    parts = raw.split()
    if len(parts) != 10:
        raise ParseError(
            f"expected 10 whitespace-separated fields for the native Squid "
            f"logformat, got {len(parts)}: {raw[:200]!r}"
        )

    (
        ts_field,
        elapsed_field,
        client_address,
        result_status_field,
        bytes_field,
        method,
        url,
        ident,
        hierarchy_field,
        content_type,
    ) = parts

    try:
        timestamp = utc_from_squid_timestamp(ts_field)
    except (ValueError, OverflowError) as exc:
        raise ParseError(f"unparseable timestamp {ts_field!r}: {exc}") from exc

    try:
        elapsed_ms = int(elapsed_field)
    except ValueError as exc:
        raise ParseError(f"unparseable elapsed time {elapsed_field!r}: {exc}") from exc

    squid_result, _, status_raw = result_status_field.partition("/")
    if not squid_result or not status_raw:
        raise ParseError(f"malformed result/status field {result_status_field!r}")
    http_status = 0 if status_raw == _NO_STATUS else _parse_int(status_raw, "HTTP status")

    bytes_sent = _parse_int(bytes_field, "bytes_sent")

    hierarchy_code: str | None
    peer_host: str | None
    if hierarchy_field == _NO_STATUS:
        hierarchy_code, peer_host = None, None
    else:
        hierarchy_code, _, peer_host = hierarchy_field.partition("/")
        peer_host = peer_host or None

    return AccessLogLine(
        timestamp=timestamp,
        elapsed_ms=elapsed_ms,
        client_address=client_address,
        squid_result=squid_result,
        http_status=http_status,
        bytes_sent=bytes_sent,
        method=method,
        url=url,
        ident=None if ident == _NO_STATUS else ident,
        hierarchy_code=hierarchy_code,
        peer_host=peer_host,
        content_type=None if content_type == _NO_STATUS else content_type,
    )


def _parse_int(raw: str, field_name: str) -> int:
    try:
        return int(raw)
    except ValueError as exc:
        raise ParseError(f"unparseable {field_name} {raw!r}: {exc}") from exc


def extract_domain(entry: AccessLogLine) -> str | None:
    """The destination domain Squid actually saw -- never a path.

    For `CONNECT` (a TLS tunnel), `%ru` is logged as `host:port` by Squid's
    own construction: there is no path to read because Squid itself never
    saw one (see docs/ARCHITECTURE_DECISION.md #2). For a plain-HTTP
    request, `%ru` is a full URL and the path is deliberately discarded
    here -- read only far enough to get the host, never far enough to read
    a query string or path that could carry content.

    Returns `None` when no domain can be read at all (a malformed or
    non-HTTP-shaped URL) rather than guessing one.
    """
    if entry.is_connect:
        host, _, _port = entry.url.partition(":")
        return host.lower() if host else None

    # A plain HTTP request: Squid logs the request URL as given, which for
    # a forward-proxied client is an absolute URL (`GET http://...`).
    without_scheme = entry.url.split("://", maxsplit=1)
    if len(without_scheme) != 2:
        return None
    rest = without_scheme[1]
    host_and_rest = rest.split("/", maxsplit=1)[0]
    host = host_and_rest.split(":", maxsplit=1)[0].split("@")[-1]
    return host.lower() if host else None

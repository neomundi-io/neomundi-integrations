"""Parse one Microsoft Defender for Cloud Apps aggregated-report JSON payload.

This is a single JSON **document** -- the response body of one
`GET .../aggregatedAppsDetails(period='{duration}')` call, or an
equivalent exported file -- never an NDJSON stream. That is a
structural difference from `squid`/`cloudflare-one`/`palo-alto-ai-access`,
which all read one record per line; see models.py for why.
"""

from __future__ import annotations

import json

from defender_cloud_apps_neomundi.models import DiscoveredAppDetail, parse_defender_datetime


class ParseError(ValueError):
    """The payload is not valid JSON, or a row is missing a required field."""


def _require(obj: dict, field: str) -> object:
    if field not in obj or obj[field] in (None, ""):
        raise ParseError(f"missing required field {field!r}")
    return obj[field]


def _parse_row(obj: dict) -> DiscoveredAppDetail:
    if not isinstance(obj, dict):
        raise ParseError(f"expected a JSON object, got {type(obj).__name__}")

    try:
        last_seen = parse_defender_datetime(str(_require(obj, "lastSeenDateTime")))
    except (ValueError, OverflowError) as exc:
        raise ParseError(
            f"unparseable lastSeenDateTime {obj.get('lastSeenDateTime')!r}: {exc}"
        ) from exc

    domains_raw = obj.get("domains") or []
    if not isinstance(domains_raw, list):
        raise ParseError(f"'domains' must be a list, got {type(domains_raw).__name__}")

    tags_raw = obj.get("tags") if obj.get("tags") is not None else []
    if not isinstance(tags_raw, list):
        raise ParseError(f"'tags' must be a list, got {type(tags_raw).__name__}")

    return DiscoveredAppDetail(
        id=str(_require(obj, "id")),
        display_name=str(_require(obj, "displayName")),
        tags=tuple(str(t) for t in tags_raw),
        tags_reported=obj.get("tags") is not None,
        risk_score=int(_require(obj, "riskScore")),
        transaction_count=int(_require(obj, "transactionCount")),
        ip_address_count=int(_require(obj, "ipAddressCount")),
        user_count=int(_require(obj, "userCount")),
        last_seen=last_seen,
        domains=tuple(str(d) for d in domains_raw),
        category=str(obj["category"]) if obj.get("category") else None,
        upload_bytes=int(obj["uploadNetworkTrafficInBytes"])
        if obj.get("uploadNetworkTrafficInBytes") is not None
        else None,
        download_bytes=int(obj["downloadNetworkTrafficInBytes"])
        if obj.get("downloadNetworkTrafficInBytes") is not None
        else None,
    )


def parse_report(text: str) -> tuple[list[DiscoveredAppDetail], list[str]]:
    """Parse one aggregated-report JSON document into rows + unparseable rows.

    Accepts either the literal OData collection envelope Microsoft Graph
    returns (`{"value": [...]}`) or a bare JSON array of the same row
    shape (e.g. an already-unwrapped export). Each row is parsed
    independently -- one malformed row is skipped and recorded, never a
    reason to discard the rest of the report.
    """
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ParseError(f"not valid JSON: {exc}") from exc

    if isinstance(payload, dict):
        rows = payload.get("value")
        if not isinstance(rows, list):
            raise ParseError("expected a top-level 'value' list in the OData envelope")
    elif isinstance(payload, list):
        rows = payload
    else:
        raise ParseError(f"expected a JSON object or array, got {type(payload).__name__}")

    parsed: list[DiscoveredAppDetail] = []
    unparseable: list[str] = []
    for row in rows:
        try:
            parsed.append(_parse_row(row))
        except ParseError as exc:
            unparseable.append(f"{exc}: {row!r}")
    return parsed, unparseable


def extract_domains(app: DiscoveredAppDetail) -> tuple[str, ...]:
    """The app's own destination domains, lower-cased -- never a path or port.

    An app can legitimately carry several domains (e.g. a product's web
    front-end and its API host) -- unlike `palo_alto_ai_access_neomundi`'s
    single `url`, there is no one "the" domain here.
    """
    return tuple(d.lower().rstrip(".") for d in app.domains if d)

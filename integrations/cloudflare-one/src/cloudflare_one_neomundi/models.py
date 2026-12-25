"""Data shapes read from Cloudflare Gateway's own Logpush datasets.

Field names, types and descriptions are read directly from Cloudflare's
own field-reference pages (read 2026-12-25), not from memory or from
another connector's assumptions:
https://developers.cloudflare.com/logs/reference/log-fields/account/gateway_http/
https://developers.cloudflare.com/logs/reference/log-fields/account/gateway_network/

See ../../docs/ARCHITECTURE_DECISION.md for the full citation and for two
findings that shape everything in this module:

1. **Neither dataset's documented schema carries a byte-count field** for
   the request/session as a whole (`gateway_http` has per-file sizes for
   blocked/uploaded/downloaded files, never a total). Unlike this
   catalogue's `squid` connector (`bytes_sent` from Squid's own
   `access.log`), this connector cannot report traffic volume at all --
   not because it was left out, but because the field does not exist in
   either schema as documented.
2. **`Email`/`UserID`/`DeviceID` are present on both datasets**, unlike
   Squid's access log -- this is the structural advantage this connector
   has over `squid` and the reason it was built next, per the GTM
   recommendation in `neomundi-team` issue #20.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(frozen=True, slots=True)
class GatewayHttpRecord:
    """One row of a `gateway_http` Logpush dataset record.

    Only the fields this connector actually uses are modelled -- the full
    schema carries 60+ fields (DLP matches, file scans, header edits);
    adding a field nobody reads yet is exactly the premature abstraction
    this catalogue's own style avoids. `datetime` is kept as a Python
    `datetime` (UTC) after parsing `Datetime`, which Cloudflare documents
    as "int or string" -- see parser.py for how both forms are handled.
    """

    datetime: datetime
    email: str | None
    user_id: str | None
    device_id: str | None
    action: str
    http_host: str | None
    url: str | None
    http_method: str
    http_status_code: int | None
    request_id: str | None
    session_id: str | None

    @property
    def is_inspected(self) -> bool:
        """True when this record carries host/URL visibility at all.

        A `gateway_http` record only exists for traffic Gateway actually
        parsed at the HTTP layer -- see LIMITATIONS.md for what this
        connector could not independently confirm about exactly when
        Cloudflare emits this dataset versus `gateway_network` alone.
        """
        return bool(self.http_host or self.url)


@dataclass(frozen=True, slots=True)
class GatewayNetworkRecord:
    """One row of a `gateway_network` Logpush dataset record.

    The network-layer counterpart to `GatewayHttpRecord`: this is what
    Cloudflare Gateway sees for a TLS session it does not decrypt -- the
    SNI, never a path or header, by the same structural ceiling as
    Squid's `CONNECT` target (see ../../docs/ARCHITECTURE_DECISION.md).
    """

    datetime: datetime
    email: str | None
    user_id: str | None
    device_id: str | None
    action: str
    sni: str | None
    resolved_fqdn: str | None
    transport_protocol: str | None
    session_id: str | None


@dataclass(frozen=True, slots=True)
class NetworkAIAccessEvent:
    """One Gateway record that matched a known AI-service domain.

    Deliberately not a NeoMundi measurement: no token count, no model
    name, no content -- neither Logpush dataset carries any of those (see
    this module's docstring). A network *discovery* signal, named exactly
    that everywhere it surfaces, same vocabulary as the `squid` connector.
    """

    dataset: str  # "http" or "network"
    datetime: datetime
    email: str | None
    user_id: str | None
    device_id: str | None
    vendor: str
    domain: str
    kind: str  # "api" or "web", from the matched reference-list entry
    action: str
    request_or_session_id: str | None


def parse_cloudflare_datetime(raw: int | str) -> datetime:
    """Parse the `Datetime` field, documented by Cloudflare as "int or string".

    An `int` is treated as a Unix timestamp in seconds (Cloudflare's own
    Logpush documentation for other datasets uses Unix seconds for
    integer-typed time fields; not independently re-confirmed for this
    exact field in this session -- see LIMITATIONS.md). A `str` is parsed
    as RFC 3339 / ISO 8601, matching the example Cloudflare's own
    `gateway_network` field reference shows (`2021-07-27T00:01:07Z`).
    """
    if isinstance(raw, (int, float)):
        return datetime.fromtimestamp(raw, tz=UTC)
    text = str(raw).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)

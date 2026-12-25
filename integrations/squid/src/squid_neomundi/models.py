"""Data shapes read from Squid's own `access.log` -- nothing more.

Field names and the native logformat they come from are documented at
https://www.squid-cache.org/Doc/config/access_log/ (the `%ts.%03tu %6tr
%>a %Ss/%03>Hs %<st %rm %ru %[un %Sh/%<A %mt` default). See
../../docs/ARCHITECTURE_DECISION.md for the full citation and for why only
these fields are ever read: Squid's own default configuration never logs
request or response bodies, and without `ssl_bump` (deliberately never
assumed enabled by this connector -- see LIMITATIONS.md #1) a TLS-tunneled
request through `CONNECT` exposes only the destination `host:port`, never
a path.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass(frozen=True, slots=True)
class AccessLogLine:
    """One parsed line of Squid's native-format `access.log`.

    This is a transport-layer record, not an AI measurement: it carries
    the network-visible shape of one proxied request/response, and never
    carries anything that could be mistaken for an LLM interaction (no
    prompt, no response, no token count -- those do not exist at this
    layer, see models.py module docstring).
    """

    timestamp: datetime
    elapsed_ms: int
    client_address: str
    squid_result: str
    http_status: int
    bytes_sent: int
    method: str
    url: str
    ident: str | None
    hierarchy_code: str | None
    peer_host: str | None
    content_type: str | None

    @property
    def is_connect(self) -> bool:
        """True for a TLS tunnel, where `url` is `host:port`, not a full URL."""
        return self.method == "CONNECT"


@dataclass(frozen=True, slots=True)
class NetworkAIAccessEvent:
    """One Squid log line that matched a known AI-service domain.

    Deliberately NOT a NeoMundi measurement: it carries no token count, no
    model name and no cost, because Squid's access log never carries any
    of those -- see docs/ARCHITECTURE_DECISION.md for why that gap is
    structural and LIMITATIONS.md #1-#2 for its consequences. This is a
    network *discovery* signal, kept distinct in vocabulary and in type
    from the measurement objects every other connector in this catalogue
    produces, so the two are never confused by a reader or by downstream
    code.
    """

    timestamp: datetime
    client_address: str
    vendor: str
    domain: str
    kind: str  # "api" or "web", from the matched reference-list entry
    method: str
    http_status: int
    bytes_sent: int
    elapsed_ms: int

    @property
    def is_tls_tunnel(self) -> bool:
        return self.method == "CONNECT"


def utc_from_squid_timestamp(raw: str) -> datetime:
    """Parse Squid's `%ts.%03tu` field: Unix seconds, a dot, milliseconds.

    Example: `1735084800.123` -> 2024-12-25T00:00:00.123+00:00. Squid logs
    this in the server's local clock expressed as a Unix timestamp, which
    is already UTC-unambiguous (a Unix timestamp has no timezone of its
    own) -- so this never guesses a timezone.
    """
    seconds = float(raw)
    return datetime.fromtimestamp(seconds, tz=timezone.utc)

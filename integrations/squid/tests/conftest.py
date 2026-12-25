from __future__ import annotations

import pytest

#: A realistic native-format line for a TLS-tunneled (CONNECT) request --
#: the common case for any HTTPS AI API call through an unmodified Squid.
_CONNECT_DEFAULTS = dict(
    ts="1735084800.123",
    elapsed="245",
    client="10.0.0.5",
    result="TCP_TUNNEL/200",
    bytes_="5120",
    method="CONNECT",
    url="api.openai.com:443",
    ident="-",
    hierarchy="HIER_DIRECT/104.18.7.1",
    content_type="-",
)

#: A plain-HTTP request -- the uncommon case in practice for a real AI
#: vendor (nearly all of them are HTTPS-only), kept to exercise the other
#: branch of parser.extract_domain.
_HTTP_DEFAULTS = dict(
    ts="1735084801.000",
    elapsed="50",
    client="10.0.0.6",
    result="TCP_MISS/200",
    bytes_="1024",
    method="GET",
    url="http://example-internal.local/health",
    ident="-",
    hierarchy="HIER_DIRECT/10.1.1.1",
    content_type="text/plain",
)


def _render(fields: dict) -> str:
    return " ".join(
        [
            fields["ts"],
            fields["elapsed"],
            fields["client"],
            fields["result"],
            fields["bytes_"],
            fields["method"],
            fields["url"],
            fields["ident"],
            fields["hierarchy"],
            fields["content_type"],
        ]
    )


def connect_line(**overrides: str) -> str:
    fields = dict(_CONNECT_DEFAULTS)
    fields.update(overrides)
    return _render(fields)


def http_line(**overrides: str) -> str:
    fields = dict(_HTTP_DEFAULTS)
    fields.update(overrides)
    return _render(fields)


@pytest.fixture
def connect_line_factory():
    return connect_line


@pytest.fixture
def http_line_factory():
    return http_line

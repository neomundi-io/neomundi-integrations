from __future__ import annotations

from datetime import datetime, timezone

import pytest

from squid_neomundi.parser import ParseError, extract_domain, parse_line


def test_parses_a_connect_line(connect_line_factory):
    entry = parse_line(connect_line_factory())

    assert entry.timestamp == datetime.fromtimestamp(1735084800.123, tz=timezone.utc)
    assert entry.timestamp.tzinfo is timezone.utc
    assert entry.elapsed_ms == 245
    assert entry.client_address == "10.0.0.5"
    assert entry.squid_result == "TCP_TUNNEL"
    assert entry.http_status == 200
    assert entry.bytes_sent == 5120
    assert entry.method == "CONNECT"
    assert entry.url == "api.openai.com:443"
    assert entry.ident is None
    assert entry.hierarchy_code == "HIER_DIRECT"
    assert entry.peer_host == "104.18.7.1"
    assert entry.content_type is None
    assert entry.is_connect is True


def test_parses_a_plain_http_line(http_line_factory):
    entry = parse_line(http_line_factory())

    assert entry.method == "GET"
    assert entry.url == "http://example-internal.local/health"
    assert entry.content_type == "text/plain"
    assert entry.is_connect is False


def test_no_status_field_becomes_zero_not_guessed(connect_line_factory):
    entry = parse_line(connect_line_factory(result="TCP_DENIED/-"))
    assert entry.http_status == 0
    assert entry.squid_result == "TCP_DENIED"


def test_dash_ident_becomes_none(connect_line_factory):
    entry = parse_line(connect_line_factory(ident="jdoe"))
    assert entry.ident == "jdoe"
    entry2 = parse_line(connect_line_factory(ident="-"))
    assert entry2.ident is None


def test_dash_hierarchy_becomes_none_none(connect_line_factory):
    entry = parse_line(connect_line_factory(hierarchy="-"))
    assert entry.hierarchy_code is None
    assert entry.peer_host is None


@pytest.mark.parametrize(
    "broken",
    [
        "",
        "   ",
        "only three fields here",
        "1735084800.123 245 10.0.0.5 TCP_TUNNEL200 5120 CONNECT api.openai.com:443 - HIER_DIRECT/1.2.3.4 -",
        "not-a-timestamp 245 10.0.0.5 TCP_TUNNEL/200 5120 CONNECT api.openai.com:443 - HIER_DIRECT/1.2.3.4 -",
        "1735084800.123 not-an-int 10.0.0.5 TCP_TUNNEL/200 5120 CONNECT api.openai.com:443 - HIER_DIRECT/1.2.3.4 -",
    ],
)
def test_refuses_malformed_lines_rather_than_guessing(broken):
    with pytest.raises(ParseError):
        parse_line(broken)


def test_extract_domain_from_connect(connect_line_factory):
    entry = parse_line(connect_line_factory())
    assert extract_domain(entry) == "api.openai.com"


def test_extract_domain_is_case_insensitive(connect_line_factory):
    entry = parse_line(connect_line_factory(url="API.OpenAI.COM:443"))
    assert extract_domain(entry) == "api.openai.com"


def test_extract_domain_from_plain_http(http_line_factory):
    entry = parse_line(http_line_factory())
    assert extract_domain(entry) == "example-internal.local"


def test_extract_domain_from_plain_http_strips_port_and_path(http_line_factory):
    entry = parse_line(http_line_factory(url="http://api.mistral.ai:8080/v1/chat/completions"))
    assert extract_domain(entry) == "api.mistral.ai"


def test_extract_domain_none_for_unparseable_url(http_line_factory):
    entry = parse_line(http_line_factory(url="CONNECT_MALFORMED_NO_SCHEME"))
    assert extract_domain(entry) is None

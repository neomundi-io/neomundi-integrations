from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from cloudflare_one_neomundi.parser import (
    ParseError,
    extract_http_domain,
    extract_network_domain,
    parse_http_line,
    parse_network_line,
)


def test_parses_an_http_line(http_line_factory):
    record = parse_http_line(http_line_factory())

    assert record.datetime == datetime(2026, 12, 25, 9, 0, 0, tzinfo=UTC)
    assert record.email == "alice@example.com"
    assert record.user_id == "user-alice-001"
    assert record.device_id == "device-abc-123"
    assert record.action == "Allow"
    assert record.http_host == "api.openai.com"
    assert record.http_method == "POST"
    assert record.http_status_code == 200
    assert record.request_id == "req-0001"
    assert record.is_inspected is True


def test_parses_a_network_line(network_line_factory):
    record = parse_network_line(network_line_factory())

    assert record.datetime == datetime(2026, 12, 25, 9, 5, 0, tzinfo=UTC)
    assert record.sni == "api.anthropic.com"
    assert record.resolved_fqdn == "api.anthropic.com"
    assert record.transport_protocol == "tcp"
    assert record.session_id == "sess-0002"


def test_datetime_accepts_int_unix_seconds(http_line_factory):
    record = parse_http_line(http_line_factory(Datetime=1766653200))
    assert record.datetime == datetime.fromtimestamp(1766653200, tz=UTC)


def test_missing_identity_fields_become_none(http_line_factory):
    record = parse_http_line(http_line_factory(Email="", UserID="", DeviceID=""))
    assert record.email is None
    assert record.user_id is None
    assert record.device_id is None


def test_no_http_host_falls_back_to_url_host(http_line_factory):
    record = parse_http_line(http_line_factory(HTTPHost=""))
    assert extract_http_domain(record) == "api.openai.com"


def test_no_host_or_url_gives_none_not_guessed(http_line_factory):
    record = parse_http_line(http_line_factory(HTTPHost="", URL=""))
    assert extract_http_domain(record) is None
    assert record.is_inspected is False


def test_network_domain_prefers_sni_over_resolved_fqdn(network_line_factory):
    record = parse_network_line(network_line_factory(SNI="a.example", ResolvedFQDN="b.example"))
    assert extract_network_domain(record) == "a.example"


def test_network_domain_falls_back_to_resolved_fqdn(network_line_factory):
    record = parse_network_line(network_line_factory(SNI=""))
    assert extract_network_domain(record) == "api.anthropic.com"


def test_extract_domain_is_case_insensitive(http_line_factory):
    record = parse_http_line(http_line_factory(HTTPHost="API.OpenAI.COM."))
    assert extract_http_domain(record) == "api.openai.com"


@pytest.mark.parametrize(
    "broken",
    [
        "",
        "   ",
        "not json at all",
        "[1, 2, 3]",
        json.dumps({"Email": "a@b.com"}),  # missing Datetime and Action
        json.dumps({"Datetime": "2026-12-25T09:00:00Z", "Action": "Allow"}),  # missing HTTPMethod
    ],
)
def test_refuses_malformed_http_lines_rather_than_guessing(broken):
    with pytest.raises(ParseError):
        parse_http_line(broken)


def test_refuses_malformed_network_line_missing_action():
    broken = json.dumps({"Datetime": "2026-12-25T09:00:00Z"})
    with pytest.raises(ParseError):
        parse_network_line(broken)


def test_refuses_unparseable_datetime(http_line_factory):
    with pytest.raises(ParseError):
        parse_http_line(http_line_factory(Datetime="not-a-date"))

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from netskope_neomundi.models import parse_netskope_timestamp
from netskope_neomundi.parser import ParseError, extract_domain, parse_line


def test_parses_an_event(netskope_event_factory):
    event = parse_line(netskope_event_factory())
    assert event.timestamp == datetime(2026, 12, 25, 9, 0, 0, tzinfo=UTC)
    assert event.user == "alice@example.com"
    assert event.device == "laptop-001"
    assert event.app == "ChatGPT"
    assert event.domain == "chatgpt.com"
    assert event.url == "https://chatgpt.com/c/abc123"
    assert event.numbytes == 4096
    assert event.client_bytes == 1024
    assert event.server_bytes == 3072
    assert event.appcategory == "Generative AI"
    assert event.ccl == "excellent"
    assert event.action == "allow"
    assert event.activity == "Login"


def test_rejects_non_json():
    with pytest.raises(ParseError, match="not valid JSON"):
        parse_line("not json")


def test_rejects_non_object_json():
    with pytest.raises(ParseError, match="expected a JSON object"):
        parse_line("42")


def test_missing_timestamp_is_an_error(netskope_event_factory):
    event_json = netskope_event_factory()
    import json

    obj = json.loads(event_json)
    del obj["timestamp"]
    with pytest.raises(ParseError, match="missing required field"):
        parse_line(json.dumps(obj))


def test_unparseable_timestamp_is_an_error(netskope_event_factory):
    with pytest.raises(ParseError, match="unparseable timestamp"):
        parse_line(netskope_event_factory(timestamp="not-a-number"))


def test_missing_identity_fields_become_none(netskope_event_factory):
    event = parse_line(netskope_event_factory(user=None, device=None))
    assert event.user is None
    assert event.device is None


def test_missing_byte_fields_become_none_not_zero(netskope_event_factory):
    event = parse_line(netskope_event_factory(numbytes=None, client_bytes=None, server_bytes=None))
    assert event.numbytes is None
    assert event.client_bytes is None
    assert event.server_bytes is None


def test_byte_fields_are_coerced_to_int(netskope_event_factory):
    event = parse_line(netskope_event_factory(numbytes="4096"))
    assert event.numbytes == 4096


def test_parse_netskope_timestamp_accepts_int_and_float_and_str():
    assert parse_netskope_timestamp(1798189200) == datetime(2026, 12, 25, 9, 0, 0, tzinfo=UTC)
    assert parse_netskope_timestamp(1798189200.0) == datetime(2026, 12, 25, 9, 0, 0, tzinfo=UTC)
    assert parse_netskope_timestamp("1798189200") == datetime(2026, 12, 25, 9, 0, 0, tzinfo=UTC)


def test_extract_domain_prefers_domain_field(netskope_event_factory):
    event = parse_line(
        netskope_event_factory(domain="ChatGPT.com.", url="https://unrelated.example/x")
    )
    assert extract_domain(event) == "chatgpt.com"


def test_extract_domain_falls_back_to_url_host_when_domain_absent(netskope_event_factory):
    event = parse_line(netskope_event_factory(domain=None, url="https://api.openai.com/v1/chat"))
    assert extract_domain(event) == "api.openai.com"


def test_extract_domain_url_host_strips_port_and_userinfo(netskope_event_factory):
    event = parse_line(
        netskope_event_factory(domain=None, url="https://user:pw@api.openai.com:443/x")
    )
    assert extract_domain(event) == "api.openai.com"


def test_extract_domain_none_when_neither_domain_nor_url(netskope_event_factory):
    event = parse_line(netskope_event_factory(domain=None, url=None))
    assert extract_domain(event) is None

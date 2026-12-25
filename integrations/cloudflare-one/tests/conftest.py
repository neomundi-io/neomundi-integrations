from __future__ import annotations

import json

import pytest

_HTTP_DEFAULTS = dict(
    Datetime="2026-12-25T09:00:00Z",
    Email="alice@example.com",
    UserID="user-alice-001",
    DeviceID="device-abc-123",
    Action="Allow",
    HTTPHost="api.openai.com",
    URL="https://api.openai.com/v1/chat/completions",
    HTTPMethod="POST",
    HTTPStatusCode=200,
    RequestID="req-0001",
    SessionID="sess-0001",
)

_NETWORK_DEFAULTS = dict(
    Datetime="2026-12-25T09:05:00Z",
    Email="bob@example.com",
    UserID="user-bob-002",
    DeviceID="device-def-456",
    Action="Allow",
    SNI="api.anthropic.com",
    ResolvedFQDN="api.anthropic.com",
    TransportProtocol="tcp",
    SessionID="sess-0002",
)


def http_line(**overrides) -> str:
    fields = dict(_HTTP_DEFAULTS)
    fields.update(overrides)
    return json.dumps(fields)


def network_line(**overrides) -> str:
    fields = dict(_NETWORK_DEFAULTS)
    fields.update(overrides)
    return json.dumps(fields)


@pytest.fixture
def http_line_factory():
    return http_line


@pytest.fixture
def network_line_factory():
    return network_line

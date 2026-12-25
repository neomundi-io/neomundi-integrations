from __future__ import annotations

import json

import pytest
from netskope_neomundi.classifier import AIdomainClassifier

_DEFAULTS = dict(
    timestamp=1798189200,  # 2026-12-25T09:00:00Z
    user="alice@example.com",
    device="laptop-001",
    app="ChatGPT",
    domain="chatgpt.com",
    url="https://chatgpt.com/c/abc123",
    numbytes=4096,
    client_bytes=1024,
    server_bytes=3072,
    appcategory="Generative AI",
    ccl="excellent",
    action="allow",
    activity="Login",
)


def netskope_event(**overrides) -> str:
    fields = dict(_DEFAULTS)
    fields.update(overrides)
    for optional in (
        "user",
        "device",
        "app",
        "domain",
        "url",
        "numbytes",
        "client_bytes",
        "server_bytes",
        "appcategory",
        "ccl",
        "action",
        "activity",
    ):
        if fields.get(optional) is None:
            fields.pop(optional, None)
    return json.dumps(fields)


@pytest.fixture
def netskope_event_factory():
    return netskope_event


@pytest.fixture
def classifier() -> AIdomainClassifier:
    return AIdomainClassifier.from_default_list()

from __future__ import annotations

import json

import pytest
from defender_cloud_apps_neomundi.classifier import AIdomainClassifier

_DEFAULTS = dict(
    id="app-1",
    displayName="ChatGPT",
    riskScore=7,
    transactionCount=42,
    ipAddressCount=3,
    userCount=5,
    lastSeenDateTime="2026-12-20T00:00:00Z",
    domains=["chatgpt.com"],
    category="Generative AI",
    tags=[],
    uploadNetworkTrafficInBytes=1024,
    downloadNetworkTrafficInBytes=4096,
)


def app_row(**overrides) -> dict:
    fields = dict(_DEFAULTS)
    fields.update(overrides)
    for optional in (
        "category",
        "tags",
        "uploadNetworkTrafficInBytes",
        "downloadNetworkTrafficInBytes",
    ):
        if fields.get(optional) is None:
            fields.pop(optional, None)
    return fields


def envelope(rows: list[dict]) -> str:
    return json.dumps({"value": rows})


@pytest.fixture
def app_row_factory():
    return app_row


@pytest.fixture
def envelope_factory():
    return envelope


@pytest.fixture
def classifier() -> AIdomainClassifier:
    return AIdomainClassifier.from_default_list()

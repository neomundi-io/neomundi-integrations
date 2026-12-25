from __future__ import annotations

import pytest
from defender_cloud_apps_neomundi.classifier import (
    AIdomainClassifier,
    ReferenceListError,
    load_rules,
)

_MINIMAL_LIST = """
version: "test"
last_reviewed: "2026-12-25"
domains:
  - vendor: Acme AI
    domain: api.acme-ai.example
    kind: api
    source: https://acme-ai.example/docs
  - vendor: Wide Cloud
    domain_pattern: "bedrock-runtime.*.example-cloud.test"
    kind: api
    source: https://example-cloud.test/docs
"""


def _classifier() -> AIdomainClassifier:
    return AIdomainClassifier(load_rules(_MINIMAL_LIST))


def test_exact_domain_match():
    result = _classifier().classify("api.acme-ai.example")
    assert result is not None
    assert result.vendor == "Acme AI"


def test_subdomain_suffix_match():
    result = _classifier().classify("eu-west.api.acme-ai.example")
    assert result is not None


def test_unrelated_domain_is_not_classified():
    assert _classifier().classify("example-internal.local") is None
    assert _classifier().classify("acme-ai.example.evil.test") is None


def test_none_domain_is_not_classified():
    assert _classifier().classify(None) is None


def test_pattern_match_for_region_qualified_hostnames():
    result = _classifier().classify("bedrock-runtime.us-east-1.example-cloud.test")
    assert result is not None
    assert result.vendor == "Wide Cloud"


def test_classify_any_tries_each_domain_in_order():
    result = _classifier().classify_any(("example-internal.local", "api.acme-ai.example"))
    assert result is not None
    assert result.vendor == "Acme AI"
    assert result.matched_domain == "api.acme-ai.example"


def test_classify_any_returns_none_when_no_domain_matches():
    assert _classifier().classify_any(("example-internal.local", "also-unknown.test")) is None


def test_classify_any_empty_tuple_is_none():
    assert _classifier().classify_any(()) is None


@pytest.mark.parametrize(
    "broken_yaml",
    [
        "domains: not-a-list",
        "domains:\n  - vendor: X\n    kind: api\n    source: y\n",
        "domains:\n  - vendor: X\n    kind: unknown\n    source: y\n    domain: a.example\n",
    ],
)
def test_refuses_malformed_reference_list(broken_yaml):
    with pytest.raises(ReferenceListError):
        load_rules(broken_yaml)


def test_refuses_duplicate_exact_domain():
    duplicated = """
domains:
  - vendor: A
    domain: dup.example
    kind: api
    source: https://a.example
  - vendor: B
    domain: dup.example
    kind: web
    source: https://b.example
"""
    with pytest.raises(ReferenceListError):
        load_rules(duplicated)


def test_loads_from_the_shipped_default_list():
    classifier = AIdomainClassifier.from_default_list()
    result = classifier.classify("api.openai.com")
    assert result is not None
    assert result.vendor == "OpenAI"

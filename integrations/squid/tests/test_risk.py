from __future__ import annotations

from datetime import datetime, timezone

from squid_neomundi.models import NetworkAIAccessEvent
from squid_neomundi.risk import AccessPolicy, RiskQualifier


def _event(**overrides) -> NetworkAIAccessEvent:
    defaults = dict(
        timestamp=datetime(2026, 12, 25, 9, 0, tzinfo=timezone.utc),
        client_address="10.0.0.5",
        vendor="OpenAI",
        domain="api.openai.com",
        kind="api",
        method="CONNECT",
        http_status=200,
        bytes_sent=1000,
        elapsed_ms=100,
    )
    defaults.update(overrides)
    return NetworkAIAccessEvent(**defaults)


def test_empty_policy_treats_everything_as_unauthorized():
    report = RiskQualifier(AccessPolicy()).qualify([_event()])
    assert report.authorized == ()
    assert len(report.unauthorized) == 1
    assert report.unauthorized[0].vendor == "OpenAI"
    assert report.unauthorized[0].authorized_by_policy is False


def test_allowed_domain_is_reported_as_authorized():
    policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))
    report = RiskQualifier(policy).qualify([_event()])
    assert len(report.authorized) == 1
    assert report.unauthorized == ()


def test_policy_suffix_matches_subdomains():
    policy = AccessPolicy(allowed_domains=frozenset({"openai.azure.com"}))
    report = RiskQualifier(policy).qualify(
        [_event(vendor="Microsoft Azure OpenAI", domain="my-resource.openai.azure.com")]
    )
    assert len(report.authorized) == 1


def test_groups_by_vendor_and_domain_counts_and_bytes():
    events = [
        _event(client_address="10.0.0.1", bytes_sent=100),
        _event(client_address="10.0.0.2", bytes_sent=200),
        _event(client_address="10.0.0.1", bytes_sent=50),  # same client as the first
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert len(report.unauthorized) == 1
    summary = report.unauthorized[0]
    assert summary.event_count == 3
    assert summary.distinct_clients == 2
    assert summary.total_bytes == 350


def test_first_and_last_seen_span_the_group():
    events = [
        _event(timestamp=datetime(2026, 12, 25, 9, 0, tzinfo=timezone.utc)),
        _event(timestamp=datetime(2026, 12, 25, 11, 30, tzinfo=timezone.utc)),
        _event(timestamp=datetime(2026, 12, 25, 10, 0, tzinfo=timezone.utc)),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    summary = report.unauthorized[0]
    assert summary.first_seen == datetime(2026, 12, 25, 9, 0, tzinfo=timezone.utc)
    assert summary.last_seen == datetime(2026, 12, 25, 11, 30, tzinfo=timezone.utc)


def test_different_vendors_or_domains_stay_separate_rows():
    events = [
        _event(vendor="OpenAI", domain="api.openai.com"),
        _event(vendor="Anthropic", domain="api.anthropic.com"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert len(report.unauthorized) == 2


def test_unauthorized_sorted_by_event_count_descending():
    events = (
        [_event(vendor="Rare", domain="rare.example")]
        + [_event(vendor="Common", domain="common.example") for _ in range(5)]
    )
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert [s.vendor for s in report.unauthorized] == ["Common", "Rare"]


def test_no_events_gives_an_empty_report():
    report = RiskQualifier(AccessPolicy()).qualify([])
    assert report.authorized == ()
    assert report.unauthorized == ()
    assert report.total_events == 0

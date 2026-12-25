from __future__ import annotations

from datetime import UTC, datetime

from cloudflare_one_neomundi.models import NetworkAIAccessEvent
from cloudflare_one_neomundi.risk import AccessPolicy, RiskQualifier


def _event(**overrides) -> NetworkAIAccessEvent:
    defaults = dict(
        dataset="http",
        datetime=datetime(2026, 12, 25, 9, 0, tzinfo=UTC),
        email="alice@example.com",
        user_id="user-alice-001",
        device_id="device-abc-123",
        vendor="OpenAI",
        domain="api.openai.com",
        kind="api",
        action="Allow",
        request_or_session_id="req-0001",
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


def test_distinct_users_counted_by_email_then_user_id():
    events = [
        _event(email="alice@example.com", user_id="user-1"),
        _event(email="alice@example.com", user_id="user-1"),
        _event(email="bob@example.com", user_id="user-2"),
        _event(email=None, user_id="user-3"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    summary = report.unauthorized[0]
    assert summary.event_count == 4
    assert summary.distinct_users == 3


def test_distinct_devices_independent_of_distinct_users():
    events = [
        _event(email="alice@example.com", device_id="laptop-1"),
        _event(email="alice@example.com", device_id="phone-1"),  # same user, two devices
        _event(email="bob@example.com", device_id="laptop-1"),  # shared device, two users
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    summary = report.unauthorized[0]
    assert summary.distinct_users == 2
    assert summary.distinct_devices == 2


def test_no_identity_at_all_counts_zero_users():
    events = [_event(email=None, user_id=None)]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert report.unauthorized[0].distinct_users == 0


def test_different_vendors_or_domains_stay_separate_rows():
    events = [
        _event(vendor="OpenAI", domain="api.openai.com"),
        _event(vendor="Anthropic", domain="api.anthropic.com"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert len(report.unauthorized) == 2


def test_first_and_last_seen_span_the_group():
    events = [
        _event(datetime=datetime(2026, 12, 25, 9, 0, tzinfo=UTC)),
        _event(datetime=datetime(2026, 12, 25, 11, 30, tzinfo=UTC)),
        _event(datetime=datetime(2026, 12, 25, 10, 0, tzinfo=UTC)),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    summary = report.unauthorized[0]
    assert summary.first_seen == datetime(2026, 12, 25, 9, 0, tzinfo=UTC)
    assert summary.last_seen == datetime(2026, 12, 25, 11, 30, tzinfo=UTC)


def test_unauthorized_sorted_by_event_count_descending():
    events = [_event(vendor="Rare", domain="rare.example")] + [
        _event(vendor="Common", domain="common.example") for _ in range(5)
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert [s.vendor for s in report.unauthorized] == ["Common", "Rare"]


def test_no_events_gives_an_empty_report():
    report = RiskQualifier(AccessPolicy()).qualify([])
    assert report.authorized == ()
    assert report.unauthorized == ()
    assert report.total_events == 0

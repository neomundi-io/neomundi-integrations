from __future__ import annotations

from datetime import UTC, datetime

from netskope_neomundi.models import NetworkAIAccessEvent
from netskope_neomundi.risk import AccessPolicy, RiskQualifier


def _event(
    *,
    vendor: str = "OpenAI",
    domain: str = "chatgpt.com",
    user: str | None = "alice@example.com",
    device: str | None = "laptop-001",
    when: datetime = datetime(2026, 12, 25, 9, 0, 0, tzinfo=UTC),
    numbytes: int | None = 1000,
    client_bytes: int | None = None,
    server_bytes: int | None = None,
    kind: str = "web",
    action: str | None = "allow",
) -> NetworkAIAccessEvent:
    return NetworkAIAccessEvent(
        timestamp=when,
        user=user,
        device=device,
        vendor=vendor,
        domain=domain,
        kind=kind,
        action=action,
        numbytes=numbytes,
        client_bytes=client_bytes,
        server_bytes=server_bytes,
    )


def test_policy_permits_exact_and_subdomain():
    policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))
    assert policy.permits("api.openai.com")
    assert policy.permits("eu.api.openai.com")
    assert not policy.permits("chatgpt.com")


def test_groups_events_by_vendor_and_domain():
    events = [
        _event(user="alice@example.com"),
        _event(user="bob@example.com"),
        _event(vendor="Anthropic", domain="claude.ai", user="alice@example.com"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert report.total_events == 3
    assert len(report.unauthorized) == 2
    openai_summary = next(s for s in report.unauthorized if s.vendor == "OpenAI")
    assert openai_summary.event_count == 2
    assert openai_summary.distinct_users == 2


def test_distinct_devices_counted_separately_from_users():
    events = [
        _event(user="alice@example.com", device="laptop-A"),
        _event(user="alice@example.com", device="laptop-B"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    summary = report.unauthorized[0]
    assert summary.distinct_users == 1
    assert summary.distinct_devices == 2


def test_authorized_vs_unauthorized_split_by_policy():
    events = [_event(), _event(vendor="Anthropic", domain="claude.ai")]
    report = RiskQualifier(AccessPolicy(allowed_domains=frozenset({"chatgpt.com"}))).qualify(events)
    assert [s.vendor for s in report.authorized] == ["OpenAI"]
    assert [s.vendor for s in report.unauthorized] == ["Anthropic"]


def test_total_bytes_prefers_numbytes():
    events = [_event(numbytes=500, client_bytes=100, server_bytes=200)]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert report.unauthorized[0].total_bytes == 500


def test_total_bytes_falls_back_to_client_plus_server_when_numbytes_absent():
    events = [_event(numbytes=None, client_bytes=100, server_bytes=200)]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert report.unauthorized[0].total_bytes == 300


def test_total_bytes_sums_across_events():
    events = [_event(numbytes=100), _event(numbytes=250)]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert report.unauthorized[0].total_bytes == 350


def test_total_bytes_is_none_when_no_event_reports_any():
    events = [_event(numbytes=None, client_bytes=None, server_bytes=None)]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert report.unauthorized[0].total_bytes is None


def test_first_seen_and_last_seen_span_the_group():
    events = [
        _event(when=datetime(2026, 12, 20, 0, 0, tzinfo=UTC)),
        _event(when=datetime(2026, 12, 25, 0, 0, tzinfo=UTC)),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    summary = report.unauthorized[0]
    assert summary.first_seen == datetime(2026, 12, 20, 0, 0, tzinfo=UTC)
    assert summary.last_seen == datetime(2026, 12, 25, 0, 0, tzinfo=UTC)


def test_sorting_is_by_event_count_descending_then_vendor():
    events = [
        _event(vendor="OpenAI", domain="chatgpt.com"),
        _event(vendor="Anthropic", domain="claude.ai"),
        _event(vendor="Anthropic", domain="claude.ai"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(events)
    assert [s.vendor for s in report.unauthorized] == ["Anthropic", "OpenAI"]


def test_bytes_require_complete_evidence():
    def total(*events):
        return RiskQualifier(AccessPolicy()).qualify(list(events)).unauthorized[0].total_bytes

    partial = _event(numbytes=None, client_bytes=10)
    assert total(partial) is None
    assert total(_event(numbytes=1), partial) is None
    assert total(_event(numbytes=None, client_bytes=0, server_bytes=0)) == 0

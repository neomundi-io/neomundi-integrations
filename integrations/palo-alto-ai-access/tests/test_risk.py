from __future__ import annotations

from datetime import UTC, datetime

from palo_alto_ai_access_neomundi.models import AIConversationLogRecord
from palo_alto_ai_access_neomundi.risk import AccessPolicy, ClassifiedRecord, RiskQualifier


def _record(**overrides) -> AIConversationLogRecord:
    defaults = dict(
        time_generated=datetime(2026, 12, 25, 9, 0, tzinfo=UTC),
        time_generated_high_res=datetime(2026, 12, 25, 9, 0, 0, 123000, tzinfo=UTC),
        user_id="alice@example.com",
        app_name="openai-chatgpt",
        app_id="1",
        vendor_name="OpenAI",
        url="https://api.openai.com/v1/chat/completions",
        conversation_id="conv-1",
        session_key="sess-1",
        action="Allow",
        verdict="NOT_MATCHED",
        app_classification="Sanctioned",
        prompt_intents=(),
        prompt_topics=(),
        channel="prisma_access",
    )
    defaults.update(overrides)
    return AIConversationLogRecord(**defaults)


def _classified(
    vendor="OpenAI", domain="api.openai.com", kind="api", **overrides
) -> ClassifiedRecord:
    return ClassifiedRecord(record=_record(**overrides), vendor=vendor, domain=domain, kind=kind)


def test_empty_policy_treats_everything_as_unauthorized():
    report = RiskQualifier(AccessPolicy()).qualify([_classified()])
    assert report.authorized == ()
    assert len(report.unauthorized) == 1
    assert report.unauthorized[0].authorized_by_policy is False


def test_allowed_domain_is_reported_as_authorized():
    policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))
    report = RiskQualifier(policy).qualify([_classified()])
    assert len(report.authorized) == 1


def test_distinct_users_and_conversations_counted():
    items = [
        _classified(user_id="alice@example.com", conversation_id="conv-1"),
        _classified(user_id="alice@example.com", conversation_id="conv-2"),
        _classified(user_id="bob@example.com", conversation_id="conv-3"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(items)
    summary = report.unauthorized[0]
    assert summary.event_count == 3
    assert summary.distinct_users == 2
    assert summary.distinct_conversations == 3


def test_dlp_matched_count():
    items = [
        _classified(verdict="MATCHED"),
        _classified(verdict="MATCHED"),
        _classified(verdict="NOT_MATCHED"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(items)
    assert report.unauthorized[0].dlp_matched_count == 2


def test_sanctioned_unsanctioned_tolerated_counts():
    items = [
        _classified(app_classification="Sanctioned"),
        _classified(app_classification="Unsanctioned"),
        _classified(app_classification="Unsanctioned"),
        _classified(app_classification="Tolerated"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(items)
    summary = report.unauthorized[0]
    assert summary.sanctioned_count == 1
    assert summary.unsanctioned_count == 2
    assert summary.tolerated_count == 1


def test_disagrees_with_palo_alto_when_unauthorized_but_all_sanctioned():
    items = [_classified(app_classification="Sanctioned")]
    report = RiskQualifier(AccessPolicy()).qualify(items)  # not in our allow-list
    assert report.unauthorized[0].disagrees_with_palo_alto is True


def test_disagrees_with_palo_alto_when_authorized_but_some_unsanctioned():
    policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))
    items = [
        _classified(app_classification="Sanctioned"),
        _classified(app_classification="Unsanctioned"),
    ]
    report = RiskQualifier(policy).qualify(items)
    assert report.authorized[0].disagrees_with_palo_alto is True


def test_no_disagreement_when_unauthorized_and_mixed_classification():
    items = [
        _classified(app_classification="Sanctioned"),
        _classified(app_classification="Tolerated"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(items)
    # Not *every* event is Sanctioned, so this does not trip the flag.
    assert report.unauthorized[0].disagrees_with_palo_alto is False


def test_first_and_last_seen_span_the_group():
    items = [
        _classified(time_generated_high_res=datetime(2026, 12, 25, 9, 0, tzinfo=UTC)),
        _classified(time_generated_high_res=datetime(2026, 12, 25, 11, 30, tzinfo=UTC)),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(items)
    summary = report.unauthorized[0]
    assert summary.first_seen == datetime(2026, 12, 25, 9, 0, tzinfo=UTC)
    assert summary.last_seen == datetime(2026, 12, 25, 11, 30, tzinfo=UTC)


def test_different_vendors_or_domains_stay_separate_rows():
    items = [
        _classified(vendor="OpenAI", domain="api.openai.com"),
        _classified(vendor="Anthropic", domain="api.anthropic.com"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(items)
    assert len(report.unauthorized) == 2


def test_no_events_gives_an_empty_report():
    report = RiskQualifier(AccessPolicy()).qualify([])
    assert report.authorized == ()
    assert report.unauthorized == ()
    assert report.total_events == 0


def test_unknown_dlp_verdict_cannot_be_counted_as_a_negative():
    for value in (None, "UNKNOWN"):
        events = [
            _classified(verdict=value, app_classification=None),
            _classified(verdict="MATCHED"),
        ]
        summary = RiskQualifier(AccessPolicy()).qualify(events).unauthorized[0]
        assert summary.dlp_matched_count is None
        assert summary.disagrees_with_palo_alto is None

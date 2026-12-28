from __future__ import annotations

from defender_cloud_apps_neomundi.parser import parse_report
from defender_cloud_apps_neomundi.risk import AccessPolicy, ClassifiedApp, RiskQualifier


def _classify(app, vendor: str, domain: str, kind: str = "web") -> ClassifiedApp:
    return ClassifiedApp(app=app, vendor=vendor, matched_domain=domain, kind=kind)


def test_policy_permits_exact_and_subdomain():
    policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))
    assert policy.permits("api.openai.com")
    assert policy.permits("eu.api.openai.com")
    assert not policy.permits("chatgpt.com")


def test_groups_two_apps_of_the_same_vendor_into_one_summary(app_row_factory, envelope_factory):
    rows, _ = parse_report(
        envelope_factory(
            [
                app_row_factory(
                    id="app-1", displayName="ChatGPT", domains=["chatgpt.com"], userCount=5
                ),
                app_row_factory(
                    id="app-2",
                    displayName="ChatGPT Enterprise",
                    domains=["chatgpt.com"],
                    userCount=3,
                ),
            ]
        )
    )
    classified = [_classify(a, "OpenAI", "chatgpt.com") for a in rows]
    report = RiskQualifier(AccessPolicy()).qualify(classified)

    assert report.total_apps == 2
    assert len(report.unauthorized) == 1
    summary = report.unauthorized[0]
    assert summary.vendor == "OpenAI"
    assert summary.app_count == 2
    assert summary.user_count_sum == 8  # sum of independent per-app counts, not deduplicated


def test_authorized_vs_unauthorized_split_by_policy(app_row_factory, envelope_factory):
    rows, _ = parse_report(
        envelope_factory(
            [
                app_row_factory(id="app-1", domains=["chatgpt.com"]),
                app_row_factory(id="app-2", domains=["claude.ai"]),
            ]
        )
    )
    classified = [
        _classify(rows[0], "OpenAI", "chatgpt.com"),
        _classify(rows[1], "Anthropic", "claude.ai"),
    ]
    report = RiskQualifier(AccessPolicy(allowed_domains=frozenset({"chatgpt.com"}))).qualify(
        classified
    )

    assert [s.vendor for s in report.authorized] == ["OpenAI"]
    assert [s.vendor for s in report.unauthorized] == ["Anthropic"]


def test_byte_totals_sum_across_apps_when_present(app_row_factory, envelope_factory):
    rows, _ = parse_report(
        envelope_factory(
            [
                app_row_factory(
                    id="app-1",
                    domains=["chatgpt.com"],
                    uploadNetworkTrafficInBytes=100,
                    downloadNetworkTrafficInBytes=200,
                ),
                app_row_factory(
                    id="app-2",
                    domains=["chatgpt.com"],
                    uploadNetworkTrafficInBytes=50,
                    downloadNetworkTrafficInBytes=25,
                ),
            ]
        )
    )
    classified = [_classify(a, "OpenAI", "chatgpt.com") for a in rows]
    report = RiskQualifier(AccessPolicy()).qualify(classified)
    summary = report.unauthorized[0]
    assert summary.upload_bytes_total == 150
    assert summary.download_bytes_total == 225


def test_byte_totals_are_none_when_no_app_reports_them(app_row_factory, envelope_factory):
    row = app_row_factory(
        id="app-1",
        domains=["chatgpt.com"],
        uploadNetworkTrafficInBytes=None,
        downloadNetworkTrafficInBytes=None,
    )
    rows, _ = parse_report(envelope_factory([row]))
    classified = [_classify(a, "OpenAI", "chatgpt.com") for a in rows]
    report = RiskQualifier(AccessPolicy()).qualify(classified)
    summary = report.unauthorized[0]
    assert summary.upload_bytes_total is None
    assert summary.download_bytes_total is None


def test_disagrees_with_defender_when_unauthorized_but_all_apps_sanctioned(
    app_row_factory, envelope_factory
):
    rows, _ = parse_report(
        envelope_factory(
            [app_row_factory(id="app-1", domains=["chatgpt.com"], tags=["Sanctioned"])]
        )
    )
    classified = [_classify(a, "OpenAI", "chatgpt.com") for a in rows]
    report = RiskQualifier(AccessPolicy()).qualify(classified)
    assert report.unauthorized[0].disagrees_with_defender is True


def test_no_disagreement_when_unauthorized_and_unsanctioned(app_row_factory, envelope_factory):
    rows, _ = parse_report(
        envelope_factory([app_row_factory(id="app-1", domains=["chatgpt.com"], tags=[])])
    )
    classified = [_classify(a, "OpenAI", "chatgpt.com") for a in rows]
    report = RiskQualifier(AccessPolicy()).qualify(classified)
    assert report.unauthorized[0].disagrees_with_defender is False


def test_no_disagreement_check_in_the_authorized_direction(app_row_factory, envelope_factory):
    """One-directional by construction -- see risk.py's docstring. An
    authorized vendor is never flagged, even absent any confirmed
    "do not use" tag value to check against."""
    rows, _ = parse_report(
        envelope_factory([app_row_factory(id="app-1", domains=["chatgpt.com"], tags=[])])
    )
    classified = [_classify(a, "OpenAI", "chatgpt.com") for a in rows]
    report = RiskQualifier(AccessPolicy(allowed_domains=frozenset({"chatgpt.com"}))).qualify(
        classified
    )
    assert report.authorized[0].disagrees_with_defender is False


def test_max_risk_score_and_last_seen_take_the_max_across_apps(app_row_factory, envelope_factory):
    rows, _ = parse_report(
        envelope_factory(
            [
                app_row_factory(
                    id="app-1",
                    domains=["chatgpt.com"],
                    riskScore=3,
                    lastSeenDateTime="2026-12-01T00:00:00Z",
                ),
                app_row_factory(
                    id="app-2",
                    domains=["chatgpt.com"],
                    riskScore=9,
                    lastSeenDateTime="2026-12-20T00:00:00Z",
                ),
            ]
        )
    )
    classified = [_classify(a, "OpenAI", "chatgpt.com") for a in rows]
    report = RiskQualifier(AccessPolicy()).qualify(classified)
    summary = report.unauthorized[0]
    assert summary.max_risk_score == 9
    assert summary.last_seen.isoformat() == "2026-12-20T00:00:00+00:00"


def test_sorting_is_by_app_count_descending_then_vendor(app_row_factory, envelope_factory):
    rows, _ = parse_report(
        envelope_factory(
            [
                app_row_factory(id="a1", domains=["chatgpt.com"]),
                app_row_factory(id="a2", domains=["claude.ai"]),
                app_row_factory(id="a3", domains=["claude.ai"]),
            ]
        )
    )
    classified = [
        _classify(rows[0], "OpenAI", "chatgpt.com"),
        _classify(rows[1], "Anthropic", "claude.ai"),
        _classify(rows[2], "Anthropic", "claude.ai"),
    ]
    report = RiskQualifier(AccessPolicy()).qualify(classified)
    assert [s.vendor for s in report.unauthorized] == ["Anthropic", "OpenAI"]


def test_partial_app_group_does_not_claim_a_total_or_known_policy(
    app_row_factory, envelope_factory
):
    rows, _ = parse_report(
        envelope_factory(
            [
                app_row_factory(id="a", tags=["Sanctioned"], uploadNetworkTrafficInBytes=0),
                app_row_factory(id="b", tags=None, uploadNetworkTrafficInBytes=None),
            ]
        )
    )
    assert rows[1].sanctioned is None
    apps = [_classify(row, "OpenAI", "chatgpt.com") for row in rows]
    summary = RiskQualifier(AccessPolicy()).qualify(apps).unauthorized[0]
    assert summary.upload_bytes_total is None
    assert summary.disagrees_with_defender is None

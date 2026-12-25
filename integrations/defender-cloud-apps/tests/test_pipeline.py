from __future__ import annotations

import gzip

import pytest
from defender_cloud_apps_neomundi.parser import ParseError
from defender_cloud_apps_neomundi.pipeline import scan_file
from defender_cloud_apps_neomundi.risk import AccessPolicy


def test_scan_file_classifies_and_qualifies(
    tmp_path, classifier, app_row_factory, envelope_factory
):
    report_path = tmp_path / "report.json"
    report_path.write_text(
        envelope_factory(
            [
                app_row_factory(id="app-1", displayName="ChatGPT", domains=["chatgpt.com"]),
                app_row_factory(
                    id="app-2", displayName="Internal Wiki", domains=["wiki.internal.example"]
                ),
            ]
        ),
        encoding="utf-8",
    )

    result = scan_file(report_path, classifier=classifier, policy=AccessPolicy())

    assert result.apps_read == 2
    assert result.unparseable == ()
    # only the ChatGPT app matches the reference list -- the internal wiki is not an AI service
    assert len(result.classified) == 1
    assert result.classified[0].vendor == "OpenAI"
    assert result.report.total_apps == 1
    assert len(result.report.unauthorized) == 1


def test_scan_file_reads_gzip(tmp_path, classifier, app_row_factory, envelope_factory):
    report_path = tmp_path / "report.json.gz"
    payload = envelope_factory([app_row_factory(domains=["chatgpt.com"])]).encode("utf-8")
    with gzip.open(report_path, "wb") as handle:
        handle.write(payload)

    result = scan_file(report_path, classifier=classifier, policy=AccessPolicy())
    assert result.apps_read == 1
    assert len(result.classified) == 1


def test_scan_file_records_unparseable_rows_without_failing(
    tmp_path, classifier, app_row_factory, envelope_factory
):
    report_path = tmp_path / "report.json"
    bad_row = app_row_factory(id="broken")
    del bad_row["riskScore"]
    report_path.write_text(
        envelope_factory([app_row_factory(id="ok", domains=["chatgpt.com"]), bad_row]),
        encoding="utf-8",
    )

    result = scan_file(report_path, classifier=classifier, policy=AccessPolicy())
    assert result.apps_read == 1
    assert len(result.unparseable) == 1
    assert len(result.classified) == 1


def test_scan_file_raises_on_malformed_document(tmp_path, classifier):
    report_path = tmp_path / "report.json"
    report_path.write_text("not json at all", encoding="utf-8")

    with pytest.raises(ParseError, match="could not parse report"):
        scan_file(report_path, classifier=classifier, policy=AccessPolicy())


def test_scan_file_app_with_no_matching_domain_is_dropped_not_an_event(
    tmp_path, classifier, app_row_factory, envelope_factory
):
    report_path = tmp_path / "report.json"
    report_path.write_text(
        envelope_factory([app_row_factory(domains=["intranet.example"])]), encoding="utf-8"
    )

    result = scan_file(report_path, classifier=classifier, policy=AccessPolicy())
    assert result.apps_read == 1
    assert result.classified == ()
    assert result.report.total_apps == 0


def test_scan_file_matches_via_second_domain_when_first_is_unknown(
    tmp_path, classifier, app_row_factory, envelope_factory
):
    report_path = tmp_path / "report.json"
    report_path.write_text(
        envelope_factory([app_row_factory(domains=["intranet.example", "api.openai.com"])]),
        encoding="utf-8",
    )

    result = scan_file(report_path, classifier=classifier, policy=AccessPolicy())
    assert len(result.classified) == 1
    assert result.classified[0].vendor == "OpenAI"
    assert result.classified[0].matched_domain == "api.openai.com"


def test_never_opens_a_network_socket(
    tmp_path, classifier, app_row_factory, envelope_factory, monkeypatch
):
    import socket

    def _forbidden(*args, **kwargs):
        raise AssertionError("scan_file must never open a network socket")

    monkeypatch.setattr(socket.socket, "connect", _forbidden)

    report_path = tmp_path / "report.json"
    report_path.write_text(
        envelope_factory([app_row_factory(domains=["chatgpt.com"])]), encoding="utf-8"
    )
    scan_file(report_path, classifier=classifier, policy=AccessPolicy())

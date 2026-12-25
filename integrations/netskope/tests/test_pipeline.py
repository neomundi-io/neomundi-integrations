from __future__ import annotations

import gzip

from netskope_neomundi.pipeline import scan_file
from netskope_neomundi.risk import AccessPolicy


def test_scan_file_classifies_and_qualifies(tmp_path, classifier, netskope_event_factory):
    log_path = tmp_path / "events.ndjson"
    log_path.write_text(
        "\n".join(
            [
                netskope_event_factory(user="alice@example.com", domain="chatgpt.com"),
                netskope_event_factory(
                    user="bob@example.com", domain="intranet.corp.example", url=None
                ),
            ]
        ),
        encoding="utf-8",
    )

    result = scan_file(log_path, classifier=classifier, policy=AccessPolicy())

    assert result.lines_read == 2
    assert result.unparseable == ()
    assert len(result.events) == 1
    assert result.events[0].vendor == "OpenAI"
    assert result.report.total_events == 1


def test_scan_file_reads_gzip(tmp_path, classifier, netskope_event_factory):
    log_path = tmp_path / "events.ndjson.gz"
    payload = (netskope_event_factory(domain="chatgpt.com") + "\n").encode("utf-8")
    with gzip.open(log_path, "wb") as handle:
        handle.write(payload)

    result = scan_file(log_path, classifier=classifier, policy=AccessPolicy())
    assert result.lines_read == 1
    assert len(result.events) == 1


def test_scan_file_records_unparseable_lines_without_failing(
    tmp_path, classifier, netskope_event_factory
):
    log_path = tmp_path / "events.ndjson"
    log_path.write_text(
        "\n".join([netskope_event_factory(domain="chatgpt.com"), "this is not json"]),
        encoding="utf-8",
    )

    result = scan_file(log_path, classifier=classifier, policy=AccessPolicy())
    assert result.lines_read == 2
    assert len(result.unparseable) == 1
    assert len(result.events) == 1


def test_scan_file_skips_blank_lines(tmp_path, classifier, netskope_event_factory):
    log_path = tmp_path / "events.ndjson"
    log_path.write_text(
        "\n".join([netskope_event_factory(domain="chatgpt.com"), "", "   "]),
        encoding="utf-8",
    )

    result = scan_file(log_path, classifier=classifier, policy=AccessPolicy())
    assert result.lines_read == 1


def test_scan_file_event_with_no_matching_domain_is_dropped_not_an_event(
    tmp_path, classifier, netskope_event_factory
):
    log_path = tmp_path / "events.ndjson"
    log_path.write_text(netskope_event_factory(domain="intranet.corp.example"), encoding="utf-8")

    result = scan_file(log_path, classifier=classifier, policy=AccessPolicy())
    assert result.lines_read == 1
    assert result.events == ()
    assert result.report.total_events == 0


def test_never_opens_a_network_socket(tmp_path, classifier, netskope_event_factory, monkeypatch):
    import socket

    def _forbidden(*args, **kwargs):
        raise AssertionError("scan_file must never open a network socket")

    monkeypatch.setattr(socket.socket, "connect", _forbidden)

    log_path = tmp_path / "events.ndjson"
    log_path.write_text(netskope_event_factory(domain="chatgpt.com"), encoding="utf-8")
    scan_file(log_path, classifier=classifier, policy=AccessPolicy())

from __future__ import annotations

import gzip
from pathlib import Path

from palo_alto_ai_access_neomundi.classifier import AIdomainClassifier, load_rules
from palo_alto_ai_access_neomundi.pipeline import scan_file
from palo_alto_ai_access_neomundi.risk import AccessPolicy

_LIST = """
domains:
  - vendor: Acme AI
    domain: api.acme-ai.example
    kind: api
    source: https://acme-ai.example/docs
"""


def test_scan_file_end_to_end(tmp_path: Path, conversation_record_factory):
    log = tmp_path / "ai_conversation_log.ndjson"
    log.write_text(
        "\n".join(
            [
                conversation_record_factory(url="https://api.acme-ai.example/v1/chat"),
                conversation_record_factory(url="https://internal.corp.example/health"),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    classifier = AIdomainClassifier(load_rules(_LIST))
    result = scan_file(log, classifier=classifier, policy=AccessPolicy())

    assert result.lines_read == 2
    assert len(result.classified) == 1
    assert result.classified[0].vendor == "Acme AI"


def test_scan_file_reads_gzip_transparently(tmp_path: Path, conversation_record_factory):
    log = tmp_path / "ai_conversation_log.ndjson.gz"
    with gzip.open(log, "wt", encoding="utf-8") as handle:
        handle.write(conversation_record_factory(url="https://api.acme-ai.example/v1/chat") + "\n")

    classifier = AIdomainClassifier(load_rules(_LIST))
    result = scan_file(log, classifier=classifier, policy=AccessPolicy())
    assert len(result.classified) == 1


def test_scan_file_unparseable_lines_reported_not_raised(
    tmp_path: Path, conversation_record_factory
):
    log = tmp_path / "ai_conversation_log.ndjson"
    log.write_text(conversation_record_factory() + "\nnot json\n", encoding="utf-8")

    classifier = AIdomainClassifier.from_default_list()
    result = scan_file(log, classifier=classifier, policy=AccessPolicy())
    assert result.unparseable == ("not json",)


def test_scan_file_never_opens_a_network_socket(
    tmp_path: Path, conversation_record_factory, monkeypatch
):
    """The whole point of this connector: zero network I/O to run a scan."""
    import socket

    def _forbidden(*args, **kwargs):
        raise AssertionError("scan_file must never open a socket")

    monkeypatch.setattr(socket, "socket", _forbidden)

    log = tmp_path / "ai_conversation_log.ndjson"
    log.write_text(conversation_record_factory() + "\n", encoding="utf-8")

    result = scan_file(
        log,
        classifier=AIdomainClassifier.from_default_list(),
        policy=AccessPolicy(),
    )
    assert len(result.classified) == 1  # api.openai.com, from the default list


def test_scan_file_report_reflects_palo_alto_classification(
    tmp_path: Path, conversation_record_factory
):
    log = tmp_path / "ai_conversation_log.ndjson"
    log.write_text(
        conversation_record_factory(
            url="https://api.acme-ai.example/v1/chat",
            app_classification={"value": "Sanctioned"},
            verdict={"value": "MATCHED"},
        )
        + "\n",
        encoding="utf-8",
    )

    classifier = AIdomainClassifier(load_rules(_LIST))
    result = scan_file(log, classifier=classifier, policy=AccessPolicy())

    summary = result.report.unauthorized[0]
    assert summary.sanctioned_count == 1
    assert summary.dlp_matched_count == 1
    assert summary.disagrees_with_palo_alto is True  # Sanctioned by PA, not in our allow-list

from __future__ import annotations

import gzip
from pathlib import Path

from cloudflare_one_neomundi.classifier import AIdomainClassifier, load_rules
from cloudflare_one_neomundi.dedup_store import InMemoryDedupStore
from cloudflare_one_neomundi.pipeline import scan_file
from cloudflare_one_neomundi.risk import AccessPolicy

_LIST = """
domains:
  - vendor: Acme AI
    domain: api.acme-ai.example
    kind: api
    source: https://acme-ai.example/docs
"""


def test_scan_file_http_dataset_end_to_end(tmp_path: Path, http_line_factory):
    log = tmp_path / "gateway_http.ndjson"
    log.write_text(
        "\n".join(
            [
                http_line_factory(HTTPHost="api.acme-ai.example"),
                http_line_factory(HTTPHost="internal.corp.local", RequestID="req-0099"),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    classifier = AIdomainClassifier(load_rules(_LIST))
    result = scan_file(log, dataset="http", classifier=classifier, policy=AccessPolicy())

    assert result.lines_read == 2
    assert len(result.events) == 1
    assert result.events[0].vendor == "Acme AI"
    assert result.events[0].email == "alice@example.com"


def test_scan_file_network_dataset_end_to_end(tmp_path: Path, network_line_factory):
    log = tmp_path / "gateway_network.ndjson"
    log.write_text(network_line_factory(SNI="api.acme-ai.example") + "\n", encoding="utf-8")

    classifier = AIdomainClassifier(load_rules(_LIST))
    result = scan_file(log, dataset="network", classifier=classifier, policy=AccessPolicy())

    assert len(result.events) == 1
    assert result.events[0].dataset == "network"
    assert result.events[0].email == "bob@example.com"


def test_scan_file_reads_gzip_transparently(tmp_path: Path, http_line_factory):
    log = tmp_path / "gateway_http.ndjson.gz"
    with gzip.open(log, "wt", encoding="utf-8") as handle:
        handle.write(http_line_factory(HTTPHost="api.acme-ai.example") + "\n")

    classifier = AIdomainClassifier(load_rules(_LIST))
    result = scan_file(log, dataset="http", classifier=classifier, policy=AccessPolicy())
    assert len(result.events) == 1


def test_scan_file_deduplicates_redelivered_records(tmp_path: Path, http_line_factory):
    log = tmp_path / "gateway_http.ndjson"
    line = http_line_factory(HTTPHost="api.acme-ai.example", RequestID="req-dup")
    log.write_text(line + "\n" + line + "\n", encoding="utf-8")

    classifier = AIdomainClassifier(load_rules(_LIST))
    store = InMemoryDedupStore()
    result = scan_file(
        log, dataset="http", classifier=classifier, policy=AccessPolicy(), dedup_store=store
    )

    assert result.lines_read == 2
    assert result.duplicates_skipped == 1
    assert len(result.events) == 1


def test_scan_file_dedup_persists_across_calls(tmp_path: Path, http_line_factory):
    log = tmp_path / "gateway_http.ndjson"
    line = http_line_factory(HTTPHost="api.acme-ai.example", RequestID="req-dup")
    log.write_text(line + "\n", encoding="utf-8")

    classifier = AIdomainClassifier(load_rules(_LIST))
    store = InMemoryDedupStore()
    first = scan_file(
        log, dataset="http", classifier=classifier, policy=AccessPolicy(), dedup_store=store
    )
    second = scan_file(
        log, dataset="http", classifier=classifier, policy=AccessPolicy(), dedup_store=store
    )
    assert len(first.events) == 1
    assert len(second.events) == 0
    assert second.duplicates_skipped == 1


def test_scan_file_never_opens_a_network_socket(tmp_path: Path, http_line_factory, monkeypatch):
    """The whole point of this connector: zero network I/O to run a scan."""
    import socket

    def _forbidden(*args, **kwargs):
        raise AssertionError("scan_file must never open a socket")

    monkeypatch.setattr(socket, "socket", _forbidden)

    log = tmp_path / "gateway_http.ndjson"
    log.write_text(http_line_factory() + "\n", encoding="utf-8")

    result = scan_file(
        log,
        dataset="http",
        classifier=AIdomainClassifier.from_default_list(),
        policy=AccessPolicy(),
    )
    assert len(result.events) == 1  # api.openai.com, from the default list


def test_scan_file_unparseable_lines_reported_not_raised(tmp_path: Path, http_line_factory):
    log = tmp_path / "gateway_http.ndjson"
    log.write_text(http_line_factory() + "\nnot json\n", encoding="utf-8")

    classifier = AIdomainClassifier.from_default_list()
    result = scan_file(log, dataset="http", classifier=classifier, policy=AccessPolicy())
    assert result.unparseable == ("not json",)

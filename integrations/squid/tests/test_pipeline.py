from __future__ import annotations

from pathlib import Path

from squid_neomundi.classifier import AIdomainClassifier, load_rules
from squid_neomundi.pipeline import scan_once
from squid_neomundi.risk import AccessPolicy

_LIST = """
domains:
  - vendor: Acme AI
    domain: api.acme-ai.example
    kind: api
    source: https://acme-ai.example/docs
"""


def test_scan_once_end_to_end(tmp_path: Path, connect_line_factory, http_line_factory):
    log = tmp_path / "access.log"
    log.write_text(
        "\n".join(
            [
                connect_line_factory(url="api.acme-ai.example:443"),
                http_line_factory(),  # not an AI domain -- must not become an event
                connect_line_factory(url="api.acme-ai.example:443", client="10.0.0.9"),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    classifier = AIdomainClassifier(load_rules(_LIST))
    result = scan_once(str(log), classifier=classifier, policy=AccessPolicy())

    assert len(result.tail.lines) == 3
    assert len(result.events) == 2  # only the two acme-ai.example CONNECTs
    assert result.report.total_events == 2
    assert len(result.report.unauthorized) == 1
    assert result.report.unauthorized[0].distinct_clients == 2


def test_scan_once_never_opens_a_network_socket(tmp_path: Path, connect_line_factory, monkeypatch):
    """The whole point of this connector: zero network I/O to run a scan.

    Patches `socket.socket` to raise if ever constructed -- scan_once must
    never trip it, because it never calls the NeoMundi API (or anything
    else networked) by construction. See docs/ARCHITECTURE_DECISION.md.
    """
    import socket

    def _forbidden(*args, **kwargs):
        raise AssertionError("scan_once must never open a socket")

    monkeypatch.setattr(socket, "socket", _forbidden)

    log = tmp_path / "access.log"
    log.write_text(connect_line_factory() + "\n", encoding="utf-8")

    result = scan_once(
        str(log),
        classifier=AIdomainClassifier.from_default_list(),
        policy=AccessPolicy(),
    )
    assert len(result.events) == 1  # api.openai.com, from the default list


def test_scan_once_authorized_policy_produces_no_unauthorized_rows(
    tmp_path: Path, connect_line_factory
):
    log = tmp_path / "access.log"
    log.write_text(connect_line_factory(url="api.acme-ai.example:443") + "\n", encoding="utf-8")

    classifier = AIdomainClassifier(load_rules(_LIST))
    policy = AccessPolicy(allowed_domains=frozenset({"api.acme-ai.example"}))
    result = scan_once(str(log), classifier=classifier, policy=policy)

    assert len(result.report.authorized) == 1
    assert result.report.unauthorized == ()

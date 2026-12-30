"""The connector against a real, manager-written `alerts.json`.

🔴 This is the test that keeps the serialisation reserve lifted. The file it
reads was written by a Wazuh manager's own process — 0 bytes before the events
were injected, 430 326 after, owned `wazuh:wazuh` at
`/var/ossec/logs/alerts/alerts.json` — and is committed beside this suite
byte-for-byte. Full account: `campaign/ALERTS_JSON_RESULTS.md`.

⚠ The last line of that file is a **truncated JSON object**: a snapshot of a
live, continuously-appended file cuts the record being written. That is not a
defect to be tidied away — it is the realistic shape of the input, and the
reader must refuse it with a reason rather than lose the file. These tests
assert that it does.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from wazuh_neomundi import find_duplicates, read_alerts

REAL = Path(__file__).resolve().parents[1] / "campaign" / "alerts_json_real_20261230.json"
RECORD = Path(__file__).resolve().parents[1] / "campaign" / "alerts_json_lab_20261230.json"

#: 🔴 Asserts on artefacts of the REPOSITORY, absent from an installed wheel.
DANS_LE_DEPOT = REAL.is_file() and RECORD.is_file()

pytestmark = pytest.mark.skipif(
    not DANS_LE_DEPOT,
    reason="ce module eprouve des artefacts du DEPOT, absents d'une roue installee",
)


@pytest.fixture(scope="module")
def export():
    return read_alerts(REAL)


@pytest.fixture(scope="module")
def record() -> dict:
    return json.loads(RECORD.read_text(encoding="utf-8"))


def test_the_committed_file_carries_no_carriage_return() -> None:
    """🔴 Checked FIRST, because it is what makes the digest below portable.

    The manager wrote this file on Linux, so it is LF-only. This repository's
    `.gitattributes` sets `* text=auto eol=lf`, which keeps the checkout LF on
    every platform including Windows, where `core.autocrlf` would otherwise
    rewrite it and break a byte-for-byte digest.

    ⚠ Asserted separately so that if that attribute ever changes, the failure
    says *why* instead of only reporting a digest that no longer matches.
    """
    assert b"\r" not in REAL.read_bytes()


def test_the_committed_file_is_the_one_the_manager_wrote(record: dict) -> None:
    """🔴 The digest ties the committed bytes to the manager's own snapshot.

    It was taken inside the container, before the transfer, and compared after.
    If this fails, the file beside it is no longer the manager's file.
    """
    digest = hashlib.sha256(REAL.read_bytes()).hexdigest()
    assert digest == record["alerts_json"]["sha256"]
    assert digest == record["alerts_json"]["sha256_inside_container_before_transfer"]


def test_the_file_was_empty_before_the_events_were_injected(record: dict) -> None:
    """So its content cannot be something that shipped inside the image."""
    before = record["alerts_json"]["stat_before_injection"]
    assert "wazuh wazuh 0 " in before
    assert "/var/ossec/logs/alerts/alerts.json" in before


def test_the_connector_reads_every_document(export) -> None:
    assert len(export.alerts) == 191
    assert export.total_records == 192


def test_the_truncated_last_record_is_refused_with_a_reason(export) -> None:
    """⚠ A live file ends mid-line. Refused and named, never silently lost."""
    assert len(export.unparseable) == 1
    refusal = export.unparseable[0]
    assert refusal.line_number == 192
    assert "not valid JSON" in refusal.reason


def test_the_injected_events_produced_the_expected_rules(export) -> None:
    """Nine 5710 at level 5, and 5712 at level 10 on the eighth."""
    mine = [a for a in export.alerts if a.location == "/lab/auth.log"]
    assert len(mine) == 10
    assert [a.rule_id for a in mine].count(5710) == 9
    assert [a.rule_id for a in mine].count(5712) == 1
    brute = next(a for a in mine if a.rule_id == 5712)
    assert brute.rule_level == 10
    assert brute.rule_mitre_ids == ["T1110"]
    assert brute.src_ip == "203.0.113.42"
    assert brute.src_user == "badguy"
    assert brute.rule_groups == ["syslog", "sshd", "authentication_failures"]


def test_the_real_5712_matches_the_fixture_on_every_wazuh_field(export) -> None:
    """🟢 The fixture is confirmed against the real article.

    ⚠ `data.srcport` and `agent.id` are deliberately NOT compared: both are
    laboratory-authored, as `docs/PROVENANCE.md` declares, and the injected
    lines carry incrementing ports while events injected at the manager surface
    as agent 000.
    """
    fixture_path = Path(__file__).parent / "fixtures" / "lab_documented.json"
    fixture = read_alerts(fixture_path).alerts[0]
    real = next(a for a in export.alerts if a.rule_id == 5712 and a.location == "/lab/auth.log")
    for field in (
        "rule_id",
        "rule_level",
        "rule_description",
        "rule_groups",
        "rule_mitre_ids",
        "rule_firedtimes",
        "decoder_name",
        "src_ip",
        "src_user",
    ):
        assert getattr(real, field) == getattr(fixture, field), field


def test_the_managers_own_sca_alerts_are_read_too(export) -> None:
    """The file is the manager's, and our events are a subset of it."""
    sca = [a for a in export.alerts if a.location == "sca"]
    assert len(sca) == 181
    assert len(sca) + 10 == len(export.alerts)


def test_a_field_absent_from_a_real_alert_reads_as_none(export) -> None:
    """🔴 The invariant, on real data rather than on a fixture."""
    mine = [a for a in export.alerts if a.location == "/lab/auth.log"]
    assert any("dst_user" in a.absent_fields for a in mine)
    assert all(a.dst_user is None for a in mine if "dst_user" in a.absent_fields)


def test_real_alert_ids_are_unique(export) -> None:
    """A real export is not a redelivered one; `find_duplicates` says so."""
    assert find_duplicates(export.alerts) == {}


def test_raw_keeps_the_fields_the_dataclass_does_not(export) -> None:
    """Real alerts carry `previous_output`, which this reader does not lift."""
    brute = next(a for a in export.alerts if a.rule_id == 5712 and a.location == "/lab/auth.log")
    assert "previous_output" in brute.raw


def test_reading_the_real_file_opens_no_socket(no_socket: None) -> None:
    assert len(read_alerts(REAL).alerts) == 191

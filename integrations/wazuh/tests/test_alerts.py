"""The reader: what it keeps, what it refuses, and what it never invents."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import write_jsonl

from wazuh_neomundi import (
    UnparseableLine,
    WazuhAlert,
    find_duplicates,
    iter_alert_lines,
    parse_alert,
    read_alerts,
)


def test_reads_a_documented_alert(documented_alert: WazuhAlert) -> None:
    assert documented_alert.rule_id == 5712
    assert documented_alert.rule_level == 10
    assert documented_alert.rule_mitre_ids == ["T1110"]
    assert documented_alert.src_ip == "203.0.113.42"
    assert documented_alert.agent_name == "lab-rhel9"
    assert documented_alert.absent_fields == ["dst_user"]


def test_an_absent_field_is_none_not_a_placeholder(incomplete_alert: WazuhAlert) -> None:
    assert incomplete_alert.src_ip is None
    assert incomplete_alert.agent_ip is None
    assert incomplete_alert.rule_mitre_ids is None
    assert incomplete_alert.full_log is None
    assert set(incomplete_alert.absent_fields) == {
        "rule_mitre_ids",
        "agent_ip",
        "full_log",
        "src_ip",
        "src_user",
        "dst_user",
        "src_port",
    }


def test_a_recorded_zero_stays_zero() -> None:
    """🔴 Level 0 is a real Wazuh level. A reader that read it as missing
    would turn the quietest alert in the ruleset into an unknown."""
    document = {"rule": {"id": "5700", "level": 0, "firedtimes": 0}}
    alert = parse_alert(document)
    assert alert.rule_level == 0
    assert alert.rule_firedtimes == 0
    assert "rule_firedtimes" not in alert.absent_fields


def test_a_boolean_is_not_read_as_a_number() -> None:
    """``isinstance(True, int)`` is true in Python; a level of True is not 1."""
    with pytest.raises(ValueError, match="rule.level"):
        parse_alert({"rule": {"id": "5712", "level": True}})


def test_a_document_without_a_rule_is_refused() -> None:
    with pytest.raises(ValueError, match="rule.id"):
        parse_alert({"timestamp": "2026-12-30T11:00:00+0000", "full_log": "a log line"})


def test_a_level_that_cannot_be_read_is_refused() -> None:
    with pytest.raises(ValueError, match="severity"):
        parse_alert({"rule": {"id": "9999", "level": "not-a-number"}})


def test_rule_id_as_string_or_integer_both_read(tmp_path: Path) -> None:
    """Wazuh writes `rule.id` as a string; some exporters re-type it."""
    assert parse_alert({"rule": {"id": "5712", "level": "10"}}).rule_id == 5712
    assert parse_alert({"rule": {"id": 5712, "level": 10}}).rule_id == 5712
    del tmp_path


def test_a_single_mitre_id_is_read_as_a_list() -> None:
    alert = parse_alert({"rule": {"id": "5712", "level": 10, "mitre": {"id": "T1110"}}})
    assert alert.rule_mitre_ids == ["T1110"]


def test_malformed_lines_are_collected_not_dropped(fixtures_dir: Path) -> None:
    export = read_alerts(fixtures_dir / "lab_malformed.json")
    assert [alert.rule_id for alert in export.alerts] == [503, 5700]
    reasons = [item.reason for item in export.unparseable]
    assert len(reasons) == 4
    assert any("not valid JSON" in reason for reason in reasons)
    assert any("not an object" in reason for reason in reasons)
    assert any("rule.id" in reason for reason in reasons)
    assert any("severity" in reason for reason in reasons)
    assert export.total_records == 6


def test_a_bad_line_never_costs_the_rest_of_the_file(tmp_path: Path) -> None:
    path = tmp_path / "alerts.json"
    path.write_text(
        '{"rule":{"id":"5712","level":10}}\n{not json\n{"rule":{"id":"5715","level":3}}\n',
        encoding="utf-8",
    )
    export = read_alerts(path)
    assert [alert.rule_id for alert in export.alerts] == [5712, 5715]
    assert len(export.unparseable) == 1
    assert export.unparseable[0].line_number == 2


def test_a_missing_file_raises_rather_than_returning_empty(tmp_path: Path) -> None:
    """🔴 An empty result and a missing file are not the same answer."""
    with pytest.raises(FileNotFoundError, match="no Wazuh alert export"):
        read_alerts(tmp_path / "absent.json")


def test_an_empty_export_is_empty_not_an_error(tmp_path: Path) -> None:
    path = tmp_path / "alerts.json"
    path.write_text("", encoding="utf-8")
    export = read_alerts(path)
    assert export.alerts == []
    assert export.unparseable == []
    assert export.total_records == 0


def test_blank_lines_are_not_records(tmp_path: Path) -> None:
    path = write_jsonl(tmp_path / "alerts.json", [{"rule": {"id": "5712", "level": 10}}])
    path.write_text(path.read_text(encoding="utf-8") + "\n\n\n", encoding="utf-8")
    export = read_alerts(path)
    assert export.total_records == 1


def test_iter_alert_lines_reports_line_numbers() -> None:
    lines = ['{"rule":{"id":"5712","level":10}}', "", "{broken"]
    items = list(iter_alert_lines(lines))
    assert [number for number, _ in items] == [1, 3]
    assert isinstance(items[0][1], WazuhAlert)
    assert isinstance(items[1][1], UnparseableLine)


def test_raw_keeps_everything_the_dataclass_does_not(documented_alert: WazuhAlert) -> None:
    assert documented_alert.raw["rule"]["pci_dss"] == ["11.4", "10.2.4", "10.2.5"]
    assert documented_alert.raw["predecoder"]["hostname"] == "lab-rhel9"


def test_reading_opens_no_socket(fixtures_dir: Path, no_socket: None) -> None:
    export = read_alerts(fixtures_dir / "lab_documented.json")
    assert len(export.alerts) == 1


# ------------------------------------------------- redelivered exports


def test_a_redelivered_export_is_reported_as_duplicated(tmp_path: Path) -> None:
    """🔴 A replayed export costs money: the same alert triaged twice bills
    two measurements for one event."""
    line = '{"id":"1798934047.182344","rule":{"id":"5712","level":10}}'
    path = tmp_path / "alerts.json"
    path.write_text("\n".join([line, line]) + "\n", encoding="utf-8")
    export = read_alerts(path)
    assert len(export.alerts) == 2
    assert find_duplicates(export.alerts) == {"1798934047.182344": 2}


def test_distinct_alerts_are_not_reported_as_duplicates(
    documented_alert: WazuhAlert, incomplete_alert: WazuhAlert
) -> None:
    assert find_duplicates([documented_alert, incomplete_alert]) == {}


def test_an_absent_id_is_not_a_collision() -> None:
    """Two alerts with no `id` are two unknowns, not one repeated alert."""
    pair = [
        parse_alert({"rule": {"id": "5712", "level": 10}}),
        parse_alert({"rule": {"id": "5715", "level": 3}}),
    ]
    assert all(alert.alert_id is None for alert in pair)
    assert find_duplicates(pair) == {}


def test_find_duplicates_reports_and_does_not_drop(
    documented_alert: WazuhAlert,
) -> None:
    """⚠ It reports. A reader that silently halved somebody's file would be
    worse than one that says what it saw."""
    doubled = [documented_alert, documented_alert, documented_alert]
    assert find_duplicates(doubled) == {documented_alert.alert_id: 3}
    assert len(doubled) == 3

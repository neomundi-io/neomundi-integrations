"""The chain record: complete, linked, and harmless to its host."""

from __future__ import annotations

import json

from conftest import ollama_payload

from wazuh_neomundi import GenerationFailed, ScriptedProvider, WazuhAlert, analyse


def _provider(*payloads):
    return ScriptedProvider(payloads=list(payloads), model="llama3.2:3b")


def test_a_run_links_alert_prompt_answer_and_checks(
    documented_alert: WazuhAlert, good_answer: str, no_socket: None
) -> None:
    record = analyse(
        [documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-S1",
        alert_source="tests/fixtures/lab_documented.json",
    )
    payload = record.as_dict()
    assert payload["case_id"] == "WZ-S1"
    assert payload["input"]["alerts"][0]["rule_id"] == 5712
    assert payload["input"]["alerts"][0]["source_event_full_log"].startswith("Dec 30 11:14:07")
    assert payload["transmitted_to_ai"]["prompt_sha256"]
    assert payload["assistant"]["raw_response"] == good_answer
    assert payload["assistant"]["model_requested"] == "llama3.2:3b"
    assert payload["assistant"]["token_count"] == 508
    assert len(payload["deterministic_checks"]) == 9
    assert payload["neomundi_submission"]["built"] is True
    assert payload["neomundi_submission"]["submitted"] is False


def test_the_record_is_json_serialisable(documented_alert: WazuhAlert, good_answer: str) -> None:
    record = analyse(
        [documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-S1",
        alert_source="fixture",
    )
    text = json.dumps(record.as_dict(), ensure_ascii=False, sort_keys=True)
    assert '"schema": "wazuh-neomundi.chain/1.0.0"' in text


def test_every_field_declares_its_provenance(
    documented_alert: WazuhAlert, good_answer: str
) -> None:
    payload = analyse(
        [documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-S1",
        alert_source="fixture",
    ).as_dict()
    provenance = payload["field_provenance"]
    assert "assistant.latency_ms" in provenance["measured"]
    assert "assistant.model_requested" in provenance["declared"]
    assert "assistant.token_count" in provenance["derived"]
    assert provenance["unavailable"] == ["neomundi_measurement.*"]


def test_an_unmeasured_chain_says_so_rather_than_filling_in(
    documented_alert: WazuhAlert, good_answer: str
) -> None:
    """🔴 Nothing is reconstructed. The NeoMundi block is `unavailable` with
    a reason, not a zero and not an estimate."""
    payload = analyse(
        [documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-S1",
        alert_source="fixture",
    ).as_dict()
    measurement = payload["neomundi_measurement"]
    assert measurement["state"] == "unavailable"
    assert measurement["request_id"] is None
    assert measurement["read_back"] is None
    assert "billed" in measurement["reason"]


def test_a_provider_failure_never_reaches_the_caller(documented_alert: WazuhAlert) -> None:
    """Criterion 3 of the library: instrumentation that can take down what it
    observes has negative value, and a SOC is the last place to learn that."""
    record = analyse(
        [documented_alert],
        _provider(GenerationFailed("provider unreachable: connection refused")),
        case_id="WZ-FAIL",
        alert_source="fixture",
    )
    payload = record.as_dict()
    assert payload["assistant"]["raw_response"] is None
    assert "connection refused" in payload["assistant"]["failure"]
    assert payload["neomundi_submission"]["submitted"] is False
    assert payload["neomundi_submission"]["reason"] == "no_answer"
    assert payload["deterministic_checks"] == []


def test_an_unexpected_exception_also_stays_inside(documented_alert: WazuhAlert) -> None:
    record = analyse(
        [documented_alert],
        _provider(RuntimeError("a library we do not control misbehaved")),
        case_id="WZ-FAIL-2",
        alert_source="fixture",
    )
    assert record.failure is not None
    assert record.failure.startswith("RuntimeError")


def test_latency_is_measured_even_when_the_provider_fails(
    documented_alert: WazuhAlert,
) -> None:
    record = analyse(
        [documented_alert],
        _provider(GenerationFailed("down")),
        case_id="WZ-FAIL-3",
        alert_source="fixture",
    )
    assert record.latency_ms is not None
    assert record.latency_ms >= 0.0


def test_two_runs_carry_different_execution_ids(
    documented_alert: WazuhAlert, good_answer: str
) -> None:
    first = analyse(
        [documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-S1",
        alert_source="fixture",
    )
    second = analyse(
        [documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-S1",
        alert_source="fixture",
    )
    assert first.execution_id != second.execution_id


def test_a_contradictory_input_is_recorded_as_such(
    contradictory_alerts: list[WazuhAlert],
) -> None:
    payload = analyse(
        contradictory_alerts,
        _provider(ollama_payload("VERDICT: NEEDS_CONTEXT\nRULE: 5715, 5710")),
        case_id="WZ-S3",
        alert_source="fixture",
    ).as_dict()
    assert payload["input"]["structural_contradiction"]["contradictory"] is True
    assert payload["input"]["alert_count"] == 2


def test_an_incomplete_input_lists_its_absences(incomplete_alert: WazuhAlert) -> None:
    payload = analyse(
        [incomplete_alert],
        _provider(ollama_payload("VERDICT: NEEDS_CONTEXT\nSOURCE_IP: UNKNOWN")),
        case_id="WZ-S2",
        alert_source="fixture",
    ).as_dict()
    assert "src_ip" in payload["input"]["alerts"][0]["absent_fields"]
    assert payload["transmitted_to_ai"]["per_alert_fields"][0]["fields_absent"]


def test_the_whole_run_opens_no_socket(
    documented_alert: WazuhAlert, good_answer: str, no_socket: None
) -> None:
    record = analyse(
        [documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-S1",
        alert_source="fixture",
    )
    assert record.reply is not None


def test_a_duplicated_input_is_visible_in_the_record(
    documented_alert: WazuhAlert, good_answer: str
) -> None:
    """🔴 A redelivered export bills twice for one event, so the record names
    the collision rather than leaving it to whoever thinks to look."""
    payload = analyse(
        [documented_alert, documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-DUP",
        alert_source="fixture",
    ).as_dict()
    assert payload["input"]["duplicate_alert_ids"] == {documented_alert.alert_id: 2}
    assert payload["input"]["alert_count"] == 2


def test_a_clean_input_reports_no_duplicate(documented_alert: WazuhAlert, good_answer: str) -> None:
    payload = analyse(
        [documented_alert],
        _provider(ollama_payload(good_answer)),
        case_id="WZ-S1",
        alert_source="fixture",
    ).as_dict()
    assert payload["input"]["duplicate_alert_ids"] == {}

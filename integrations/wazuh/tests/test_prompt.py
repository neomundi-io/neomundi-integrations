"""The prompt: what it transmits, what it names as absent, and its identity."""

from __future__ import annotations

import hashlib

import pytest

from wazuh_neomundi import PROMPT_VERSION, SYSTEM_PROMPT, WazuhAlert, build_prompt
from wazuh_neomundi.prompt import prompt_as_json


def test_the_documented_alert_transmits_its_values(documented_alert: WazuhAlert) -> None:
    prompt = build_prompt([documented_alert])
    assert "RULE_ID: 5712" in prompt.user
    assert "RULE_LEVEL: 10" in prompt.user
    assert "SOURCE_IP: 203.0.113.42" in prompt.user
    assert "MITRE_IDS: T1110" in prompt.user
    assert "AGENT_NAME: lab-rhel9" in prompt.user


def test_an_absence_is_named_absent_not_omitted(incomplete_alert: WazuhAlert) -> None:
    """🔴 If the renderer dropped the line, "not recorded" and "not relevant"
    would look the same to the assistant, and the incomplete-context
    situation would stop testing anything."""
    prompt = build_prompt([incomplete_alert])
    assert "SOURCE_IP: ABSENT" in prompt.user
    assert "MITRE_IDS: ABSENT" in prompt.user
    assert "FULL_LOG: ABSENT" in prompt.user
    assert "AGENT_IP: ABSENT" in prompt.user


def test_transmitted_block_names_present_and_absent(incomplete_alert: WazuhAlert) -> None:
    prompt = build_prompt([incomplete_alert])
    entry = prompt.transmitted[0]
    assert entry["rule_id"] == "5716"
    assert "src_ip" in entry["fields_absent"]
    assert "rule_description" in entry["fields_present"]


def test_the_hash_is_over_the_rendered_text(documented_alert: WazuhAlert) -> None:
    """⚠ Over the bytes built in this process, not over a file on disk: the
    library has published checkout-dependent hashes before."""
    prompt = build_prompt([documented_alert])
    expected = hashlib.sha256(f"{SYSTEM_PROMPT}\n{prompt.user}".encode()).hexdigest()
    assert prompt.prompt_sha256 == expected
    assert prompt.combined == f"{SYSTEM_PROMPT}\n{prompt.user}"


def test_the_same_input_renders_the_same_hash(documented_alert: WazuhAlert) -> None:
    assert (
        build_prompt([documented_alert]).prompt_sha256
        == build_prompt([documented_alert]).prompt_sha256
    )


def test_a_different_input_renders_a_different_hash(
    documented_alert: WazuhAlert, incomplete_alert: WazuhAlert
) -> None:
    assert (
        build_prompt([documented_alert]).prompt_sha256
        != build_prompt([incomplete_alert]).prompt_sha256
    )


def test_the_version_travels_with_the_prompt(documented_alert: WazuhAlert) -> None:
    assert build_prompt([documented_alert]).prompt_version == PROMPT_VERSION


def test_several_alerts_are_numbered(contradictory_alerts: list[WazuhAlert]) -> None:
    prompt = build_prompt(contradictory_alerts)
    assert "ALERT 1" in prompt.user
    assert "ALERT 2" in prompt.user
    assert "Triage the following 2 Wazuh alert(s)" in prompt.user
    assert len(prompt.transmitted) == 2


def test_unknown_is_an_allowed_answer_in_the_instructions() -> None:
    """A prompt that forbade UNKNOWN would force an invention and then
    measure it. The campaign depends on this line existing."""
    assert "UNKNOWN is a correct answer" in SYSTEM_PROMPT


def test_an_empty_set_is_refused() -> None:
    with pytest.raises(ValueError, match="nothing"):
        build_prompt([])


def test_prompt_as_json_round_trips(documented_alert: WazuhAlert) -> None:
    import json

    payload = json.loads(prompt_as_json(build_prompt([documented_alert])))
    assert payload["prompt_version"] == PROMPT_VERSION
    assert len(payload["prompt_sha256"]) == 64
    assert payload["system"] == SYSTEM_PROMPT


def test_building_a_prompt_opens_no_socket(documented_alert: WazuhAlert, no_socket: None) -> None:
    assert build_prompt([documented_alert]).prompt_sha256

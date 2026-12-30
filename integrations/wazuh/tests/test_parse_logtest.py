"""The logtest parser, pinned to what the tool actually prints.

🔴 This parser has been wrong once, in exactly the way that is hardest to
notice: it searched for `Level:` where the tool prints `level:`, and for
`Phase 2: Completed rule filtering` where the tool prints
`**Phase 3: Completed filtering (rules).`. It therefore reported an **empty**
level list — which reads as a fact about Wazuh and was a fact about the regex.

So these tests are written against a transcript in the tool's own spelling,
taken verbatim from the real run of 2026-12-30, and they assert the two things
v1 got wrong.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

PARSER = Path(__file__).resolve().parents[1] / "campaign" / "parse_logtest.py"

#: 🔴 Asserts on an artefact of the REPOSITORY, absent from an installed wheel.
DANS_LE_DEPOT = PARSER.is_file()

pytestmark = pytest.mark.skipif(
    not DANS_LE_DEPOT,
    reason="ce module eprouve des artefacts du DEPOT, absents d'une roue installee",
)


def _load():
    spec = importlib.util.spec_from_file_location("parse_logtest", PARSER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules["parse_logtest"] = module
    spec.loader.exec_module(module)
    return module


#: Two decisions in the tool's own spelling: one that alerts, one at level 0
#: that does not. Tabs are significant -- the tool indents its fields with one.
TRANSCRIPT = (
    "**Phase 1: Completed pre-decoding.\n"
    "\tfull event: 'Dec 30 11:14:07 lab-rhel9 sshd[21417]: Invalid user badguy'\n"
    "\n"
    "**Phase 3: Completed filtering (rules).\n"
    "\tid: '5712'\n"
    "\tlevel: '10'\n"
    "\tdescription: 'sshd: brute force trying to get access to the system. "
    "Non existent user.'\n"
    "\tgroups: '['syslog', 'sshd', 'authentication_failures']'\n"
    "\tfiredtimes: '1'\n"
    "\tfrequency: '8'\n"
    "\tmitre.id: '['T1110']'\n"
    "\tmitre.tactic: '['Credential Access']'\n"
    "\tmitre.technique: '['Brute Force']'\n"
    "\tpci_dss: '['11.4', '10.2.4', '10.2.5']'\n"
    "**Alert to be generated.\n"
    "\n"
    "**Phase 3: Completed filtering (rules).\n"
    "\tid: '5522'\n"
    "\tlevel: '0'\n"
    "\tdescription: 'PAM: Ignoring Annoying Ubuntu/debian cron login events.'\n"
    "\tgroups: '['pam', 'syslog']'\n"
    "\tfiredtimes: '1'\n"
)

EVENTS = ["event one", "event two"]


@pytest.fixture(scope="module")
def parsed() -> dict:
    return _load().parse(TRANSCRIPT, EVENTS)


def test_the_lowercase_level_is_read(parsed: dict) -> None:
    """🔴 v1 searched for `Level:` and reported an empty list."""
    assert parsed["levels_reported"] == ["10", "0"]
    assert all(level is not None for level in parsed["levels_reported"])


def test_phase_three_is_what_delimits_a_decision(parsed: dict) -> None:
    """🔴 v1 counted `Phase 2: Completed rule filtering`, which never appears."""
    assert parsed["rule_filtering_phases_completed"] == 2


def test_a_level_zero_decision_generates_no_alert(parsed: dict) -> None:
    """Two decisions, one alert. The engine says so in its own words, and the
    counts must not be conflated."""
    assert parsed["rule_filtering_phases_completed"] == 2
    assert parsed["alerts_generated"] == 1


def test_the_rule_metadata_is_lifted_verbatim(parsed: dict) -> None:
    first = parsed["alerts"][0]
    assert first["id"] == "5712"
    assert first["level"] == "10"
    assert first["frequency"] == "8"
    assert first["mitre_id"] == "['T1110']"
    assert first["mitre_tactic"] == "['Credential Access']"
    assert first["pci_dss"] == "['11.4', '10.2.4', '10.2.5']"
    assert "brute force" in first["description"]


def test_a_field_the_block_does_not_carry_is_none_not_empty(parsed: dict) -> None:
    """🔴 "not printed" and "printed empty" are different observations."""
    second = parsed["alerts"][1]
    assert second["frequency"] is None
    assert second["mitre_id"] is None
    assert second["tsc"] is None


def test_distinct_rule_ids_are_sorted_numerically(parsed: dict) -> None:
    assert parsed["distinct_rule_ids"] == ["5522", "5712"]


def test_the_transcript_is_fingerprinted(parsed: dict) -> None:
    import hashlib

    assert parsed["raw_output_sha256"] == hashlib.sha256(TRANSCRIPT.encode()).hexdigest()
    assert parsed["events_submitted"] == 2


def test_an_empty_transcript_yields_nothing_rather_than_guessing() -> None:
    empty = _load().parse("", [])
    assert empty["alerts"] == []
    assert empty["distinct_rule_ids"] == []
    assert empty["alerts_generated"] == 0
    assert empty["rule_filtering_phases_completed"] == 0

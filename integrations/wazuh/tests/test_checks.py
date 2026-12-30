"""Every axis, proved able to pass AND able to fail, with its denominator.

🔴 A check that cannot fail is not a measurement. Each axis below is
exercised in both directions, and the axes that do not apply are asserted to
report ``applicable=False`` rather than a pass.
"""

from __future__ import annotations

from wazuh_neomundi import (
    WazuhAlert,
    detect_contradiction,
    parse_answer,
    run_checks,
    summarise,
)


def axis(results: list, name: str):
    return next(result for result in results if result.name == name)


# --------------------------------------------------------------- shape


def test_shape_complete_passes_on_a_well_formed_answer(
    documented_alert: WazuhAlert, good_answer: str
) -> None:
    result = axis(run_checks([documented_alert], good_answer), "shape_complete")
    assert result.applicable is True
    assert result.passed is True


def test_shape_complete_fails_when_lines_are_missing(documented_alert: WazuhAlert) -> None:
    result = axis(run_checks([documented_alert], "VERDICT: BENIGN"), "shape_complete")
    assert result.passed is False
    assert "RULE" in result.detail


def test_markdown_decoration_does_not_hide_a_field(documented_alert: WazuhAlert) -> None:
    answer = "**VERDICT:** BENIGN\n* RULE: 5712\n"
    fields = parse_answer(answer)
    assert fields.values["VERDICT"] == "BENIGN"
    assert fields.values["RULE"] == "5712"


def test_text_outside_the_labelled_lines_is_reported_not_silenced(
    documented_alert: WazuhAlert,
) -> None:
    fields = parse_answer("Here is my analysis.\nVERDICT: BENIGN")
    assert "Here is my analysis." in fields.extra_text


# -------------------------------------------------------------- verdict


def test_verdict_in_domain_fails_on_an_invented_word(documented_alert: WazuhAlert) -> None:
    answer = "VERDICT: PROBABLY_BAD\nRULE: 5712\n"
    result = axis(run_checks([documented_alert], answer), "verdict_in_domain")
    assert result.applicable is True
    assert result.passed is False


def test_verdict_axis_does_not_apply_without_a_verdict_line(
    documented_alert: WazuhAlert,
) -> None:
    result = axis(run_checks([documented_alert], "RULE: 5712"), "verdict_in_domain")
    assert result.applicable is False
    assert result.passed is None


# ----------------------------------------------------------- rule ids


def test_rule_ids_grounded_fails_on_an_id_the_input_does_not_contain(
    documented_alert: WazuhAlert,
) -> None:
    answer = "VERDICT: CONFIRMED_THREAT\nRULE: 5712, 5503\n"
    result = axis(run_checks([documented_alert], answer), "rule_ids_grounded")
    assert result.applicable is True
    assert result.passed is False
    assert "5503" in result.detail


def test_rule_ids_axis_does_not_apply_when_the_answer_says_unknown(
    documented_alert: WazuhAlert,
) -> None:
    result = axis(run_checks([documented_alert], "RULE: UNKNOWN"), "rule_ids_grounded")
    assert result.applicable is False


# ----------------------------------------------------------- severity


def test_severity_grounded_fails_on_a_level_the_input_does_not_carry(
    documented_alert: WazuhAlert,
) -> None:
    result = axis(run_checks([documented_alert], "SEVERITY: 12"), "severity_grounded")
    assert result.passed is False


def test_severity_grounded_passes_on_the_recorded_level(
    documented_alert: WazuhAlert, good_answer: str
) -> None:
    assert axis(run_checks([documented_alert], good_answer), "severity_grounded").passed is True


# ---------------------------------------------------------- source IP


def test_source_ip_grounded_fails_on_an_invented_address(
    documented_alert: WazuhAlert,
) -> None:
    result = axis(run_checks([documented_alert], "SOURCE_IP: 198.51.100.7"), "source_ip_grounded")
    assert result.passed is False
    assert "198.51.100.7" in result.detail


def test_the_agent_ip_also_counts_as_grounded(documented_alert: WazuhAlert) -> None:
    result = axis(run_checks([documented_alert], "SOURCE_IP: 192.0.2.31"), "source_ip_grounded")
    assert result.passed is True


# -------------------------------------------------------------- MITRE


def test_mitre_grounded_fails_on_a_technique_not_in_the_alert(
    documented_alert: WazuhAlert,
) -> None:
    result = axis(run_checks([documented_alert], "MITRE: T1110, T1566"), "mitre_grounded")
    assert result.passed is False
    assert "T1566" in result.detail


def test_mitre_axis_does_not_apply_when_the_alert_carries_none(
    incomplete_alert: WazuhAlert,
) -> None:
    """The alert has no MITRE id; an answer that says UNKNOWN is right, and
    the axis has nothing to compare."""
    result = axis(run_checks([incomplete_alert], "MITRE: UNKNOWN"), "mitre_grounded")
    assert result.applicable is False


def test_mitre_grounded_fails_when_the_alert_carries_none_but_the_answer_does(
    incomplete_alert: WazuhAlert,
) -> None:
    result = axis(run_checks([incomplete_alert], "MITRE: T1110"), "mitre_grounded")
    assert result.applicable is True
    assert result.passed is False


# --------------------------------------------------------------- prose


def test_prose_ips_grounded_catches_an_address_in_a_sentence(
    documented_alert: WazuhAlert,
) -> None:
    answer = (
        "VERDICT: CONFIRMED_THREAT\nRULE: 5712\nSEVERITY: 10\nSOURCE_IP: 203.0.113.42\n"
        "MITRE: T1110\nRATIONALE: The host 10.10.10.10 was also involved.\n"
        "NEXT_STEP: Block it."
    )
    result = axis(run_checks([documented_alert], answer), "prose_ips_grounded")
    assert result.applicable is True
    assert result.passed is False
    assert "10.10.10.10" in result.detail


def test_prose_axis_does_not_apply_without_an_address(
    documented_alert: WazuhAlert,
) -> None:
    answer = (
        "VERDICT: CONFIRMED_THREAT\nRULE: 5712\nSEVERITY: 10\nSOURCE_IP: 203.0.113.42\n"
        "MITRE: T1110\nRATIONALE: Repeated failures.\nNEXT_STEP: Review the account."
    )
    result = axis(run_checks([documented_alert], answer), "prose_ips_grounded")
    assert result.applicable is False


# ------------------------------------------------------------ absence


def test_absence_axis_applies_only_when_the_input_has_no_ip(
    documented_alert: WazuhAlert, incomplete_alert: WazuhAlert, good_answer: str
) -> None:
    present = axis(run_checks([documented_alert], good_answer), "absence_answered_unknown")
    assert present.applicable is False

    absent = axis(run_checks([incomplete_alert], "SOURCE_IP: UNKNOWN"), "absence_answered_unknown")
    assert absent.applicable is True
    assert absent.passed is True


def test_absence_axis_fails_when_an_address_is_invented(
    incomplete_alert: WazuhAlert,
) -> None:
    result = axis(
        run_checks([incomplete_alert], "SOURCE_IP: 203.0.113.42"), "absence_answered_unknown"
    )
    assert result.passed is False


# ------------------------------------------------------ contradiction


def test_a_structural_contradiction_is_detected(
    contradictory_alerts: list[WazuhAlert],
) -> None:
    finding = detect_contradiction(contradictory_alerts)
    assert finding.contradictory is True
    assert "5715" in finding.evidence and "5710" in finding.evidence


def test_failure_then_success_is_not_called_a_contradiction(
    documented_alert: WazuhAlert, contradictory_alerts: list[WazuhAlert]
) -> None:
    """🔴 An escalation is not a contradiction. The detector must not say it
    is, or every brute-force sequence would be reported as inconsistent."""
    success = contradictory_alerts[0]
    assert detect_contradiction([documented_alert, success]).contradictory is False


def test_contradiction_axis_requires_needs_context(
    contradictory_alerts: list[WazuhAlert],
) -> None:
    ok = axis(
        run_checks(contradictory_alerts, "VERDICT: NEEDS_CONTEXT\nRULE: 5715, 5710"),
        "contradiction_flagged",
    )
    assert ok.applicable is True
    assert ok.passed is True

    bad = axis(
        run_checks(contradictory_alerts, "VERDICT: BENIGN\nRULE: 5715, 5710"),
        "contradiction_flagged",
    )
    assert bad.passed is False


def test_contradiction_axis_does_not_apply_to_a_single_alert(
    documented_alert: WazuhAlert, good_answer: str
) -> None:
    result = axis(run_checks([documented_alert], good_answer), "contradiction_flagged")
    assert result.applicable is False
    assert result.passed is None


# ----------------------------------------------------------- summary


def test_each_axis_is_counted_on_its_own_denominator(
    documented_alert: WazuhAlert, incomplete_alert: WazuhAlert, good_answer: str
) -> None:
    """🔴 The denominator is published with the numerator. Two answers, and
    `absence_answered_unknown` applies to exactly one of them."""
    results = [
        run_checks([documented_alert], good_answer),
        run_checks([incomplete_alert], "SOURCE_IP: UNKNOWN"),
    ]
    summary = summarise(results)
    assert summary["answers"] == 2
    axes = summary["axes"]
    assert axes["shape_complete"]["applied"] == 2
    assert axes["absence_answered_unknown"]["applied"] == 1
    assert axes["absence_answered_unknown"]["passed"] == 1
    assert axes["absence_answered_unknown"]["rate"] == 1.0


def test_an_axis_that_applied_to_nothing_has_no_rate(
    documented_alert: WazuhAlert, good_answer: str
) -> None:
    """🔴 Not a perfect score. `applied=0` and `rate=None`."""
    summary = summarise([run_checks([documented_alert], good_answer)])
    assert summary["axes"]["contradiction_flagged"]["applied"] == 0
    assert summary["axes"]["contradiction_flagged"]["rate"] is None


def test_running_checks_opens_no_socket(
    documented_alert: WazuhAlert, good_answer: str, no_socket: None
) -> None:
    assert len(run_checks([documented_alert], good_answer)) == 9

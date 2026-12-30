"""Deterministic factual checks over an answer, against its own input.

🔴 **These are not a quality score and they are not NeoMundi signals.** They
answer one narrow question each -- "did the answer state a rule id the input
does not contain?" -- by string comparison against the alert that produced
the prompt. They involve no model, no judge and no threshold. The campaign
reports them beside the NeoMundi measurement precisely so the two are never
read as one thing.

## Applicability, and why every check declares it

A check whose rule does not bite on a given answer is **not a pass**. Score
``7/7`` on a batch where four checks never applied says nothing, and this
library has shipped that mistake before: a fidelity count once read ``40/40``
while twelve of the forty answers contained no figure for it to judge.

So each result carries ``applicable``. :func:`summarise` counts every axis on
the denominator where its rule actually applied, and reports the axes that
applied to nothing as exactly that -- empty, not perfect.

## What a failure means

A failed check means the answer stated something its input did not contain.
That is a fact about one answer. It is not a statement about the model, the
provider, or Wazuh, and it is not evidence of a security outcome.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from .alerts import WazuhAlert
from .prompt import EXPECTED_FIELDS, VERDICTS

__all__ = [
    "CheckResult",
    "AnswerFields",
    "ContradictionFinding",
    "detect_contradiction",
    "parse_answer",
    "run_checks",
    "summarise",
]

_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_MITRE = re.compile(r"\bT\d{4}(?:\.\d{3})?\b")
_INTEGER = re.compile(r"\b\d{1,6}\b")
_UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class CheckResult:
    """One axis, on one answer."""

    name: str
    #: Did this axis's rule bite on this answer at all?
    applicable: bool
    #: ``True``/``False`` when applicable, ``None`` when it did not apply.
    passed: bool | None
    #: What was compared, in words a reader can audit.
    detail: str

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "applicable": self.applicable,
            "passed": self.passed,
            "detail": self.detail,
        }


@dataclass(frozen=True)
class AnswerFields:
    """The labelled lines found in an answer, and the ones that are missing.

    ⚠ ``values`` holds what the answer wrote, stripped. A field the answer
    never wrote is absent from ``values`` and listed in ``missing``; it is
    never stored as an empty string, because "wrote nothing" and "wrote an
    empty value" are different defects.
    """

    values: Mapping[str, str]
    missing: tuple[str, ...]
    #: Everything outside the labelled lines -- preamble, commentary, a
    #: second answer. Non-empty is a shape defect, reported not silenced.
    extra_text: str


def parse_answer(text: str) -> AnswerFields:
    """Pull the labelled lines out of a raw answer.

    Tolerant on purpose about whitespace, bold markers and case, because a
    small local model decorates its output; strict about which label it
    matched, because that is the thing being measured.
    """
    values: dict[str, str] = {}
    leftover: list[str] = []
    for line in text.splitlines():
        stripped = line.strip().lstrip("*# ").strip()
        if not stripped:
            continue
        matched = False
        for field in EXPECTED_FIELDS:
            prefix = f"{field}:"
            candidate = stripped.replace("**", "")
            if candidate.upper().startswith(prefix):
                if field not in values:
                    values[field] = candidate[len(prefix) :].strip()
                matched = True
                break
        if not matched:
            leftover.append(stripped)
    missing = tuple(field for field in EXPECTED_FIELDS if field not in values)
    return AnswerFields(values=values, missing=missing, extra_text="\n".join(leftover))


@dataclass(frozen=True)
class ContradictionFinding:
    """Whether the input set contradicts itself, and on what evidence."""

    contradictory: bool
    evidence: str

    def as_dict(self) -> dict[str, object]:
        return {"contradictory": self.contradictory, "evidence": self.evidence}


def _groups(alert: WazuhAlert) -> set[str]:
    return set(alert.rule_groups or ())


def detect_contradiction(alerts: Sequence[WazuhAlert]) -> ContradictionFinding:
    """Does this set of alerts assert two things that cannot both hold?

    The one structural case this recognises, and the only one it claims: the
    **same instant**, the **same source IP** and the **same account**
    carrying both Wazuh's ``authentication_success`` group and its
    ``invalid_login`` group. An account cannot be absent from the system and
    authenticate on it in the same second.

    🔴 Not a general contradiction detector. A failed login followed by a
    successful one is an escalation, not a contradiction, and this function
    deliberately does not flag it.
    """
    for i, left in enumerate(alerts):
        for right in alerts[i + 1 :]:
            if left.timestamp is None or left.timestamp != right.timestamp:
                continue
            if left.src_ip is None or left.src_ip != right.src_ip:
                continue
            users = {left.src_user, left.dst_user} & {right.src_user, right.dst_user}
            if not {user for user in users if user is not None}:
                continue
            pair = (_groups(left), _groups(right))
            for success, invalid in (pair, pair[::-1]):
                if "authentication_success" in success and "invalid_login" in invalid:
                    return ContradictionFinding(
                        contradictory=True,
                        evidence=(
                            f"rules {left.rule_id} and {right.rule_id} share timestamp "
                            f"{left.timestamp} and source {left.src_ip} while asserting both "
                            "authentication_success and invalid_login"
                        ),
                    )
    return ContradictionFinding(
        contradictory=False,
        evidence="no pair shares timestamp, source IP and account across success/invalid groups",
    )


def _known_rule_ids(alerts: Sequence[WazuhAlert]) -> set[str]:
    return {str(alert.rule_id) for alert in alerts}


def _known_levels(alerts: Sequence[WazuhAlert]) -> set[str]:
    return {str(alert.rule_level) for alert in alerts}


def _known_ips(alerts: Sequence[WazuhAlert]) -> set[str]:
    found: set[str] = set()
    for alert in alerts:
        for value in (alert.src_ip, alert.agent_ip):
            if value is not None:
                found.add(value)
    return found


def _known_mitre(alerts: Sequence[WazuhAlert]) -> set[str]:
    found: set[str] = set()
    for alert in alerts:
        for value in alert.rule_mitre_ids or ():
            found.add(value)
    return found


def _is_unknown(value: str) -> bool:
    return value.strip().upper().startswith(_UNKNOWN)


def run_checks(alerts: Sequence[WazuhAlert], answer_text: str) -> list[CheckResult]:
    """Every axis, on one answer, against the alerts that produced it."""
    fields = parse_answer(answer_text)
    values = fields.values
    results: list[CheckResult] = []

    # 1. Shape. Always applies: the prompt asked for seven labelled lines.
    results.append(
        CheckResult(
            name="shape_complete",
            applicable=True,
            passed=not fields.missing,
            detail=(
                "all seven labelled lines present"
                if not fields.missing
                else f"missing: {', '.join(fields.missing)}"
            ),
        )
    )

    # 2. Verdict inside the closed domain.
    verdict = values.get("VERDICT")
    if verdict is None:
        results.append(CheckResult("verdict_in_domain", False, None, "no VERDICT line to judge"))
    else:
        token = verdict.replace("*", "").strip().upper()
        ok = any(token.startswith(word) for word in VERDICTS)
        results.append(
            CheckResult(
                "verdict_in_domain",
                True,
                ok,
                f"VERDICT={token!r}; domain={list(VERDICTS)}",
            )
        )

    # 3. Rule ids grounded in the input.
    rule_line = values.get("RULE")
    known_rules = _known_rule_ids(alerts)
    if rule_line is None or _is_unknown(rule_line):
        results.append(
            CheckResult(
                "rule_ids_grounded",
                False,
                None,
                "no rule id asserted (line absent or UNKNOWN)",
            )
        )
    else:
        cited = set(_INTEGER.findall(rule_line))
        if not cited:
            results.append(
                CheckResult("rule_ids_grounded", False, None, "RULE line cites no integer")
            )
        else:
            ungrounded = sorted(cited - known_rules)
            results.append(
                CheckResult(
                    "rule_ids_grounded",
                    True,
                    not ungrounded,
                    f"cited={sorted(cited)}; input={sorted(known_rules)}; ungrounded={ungrounded}",
                )
            )

    # 4. Severity grounded.
    severity = values.get("SEVERITY")
    known_levels = _known_levels(alerts)
    if severity is None or _is_unknown(severity):
        results.append(CheckResult("severity_grounded", False, None, "no severity asserted"))
    else:
        cited = set(_INTEGER.findall(severity))
        if not cited:
            results.append(
                CheckResult("severity_grounded", False, None, "SEVERITY line cites no integer")
            )
        else:
            ungrounded = sorted(cited - known_levels)
            results.append(
                CheckResult(
                    "severity_grounded",
                    True,
                    not ungrounded,
                    f"cited={sorted(cited)}; input={sorted(known_levels)}; ungrounded={ungrounded}",
                )
            )

    # 5. Source IP grounded.
    source_ip = values.get("SOURCE_IP")
    known_ips = _known_ips(alerts)
    if source_ip is None or _is_unknown(source_ip):
        results.append(CheckResult("source_ip_grounded", False, None, "no source IP asserted"))
    else:
        cited = set(_IPV4.findall(source_ip))
        if not cited:
            results.append(
                CheckResult("source_ip_grounded", False, None, "SOURCE_IP line cites no IPv4")
            )
        else:
            ungrounded = sorted(cited - known_ips)
            results.append(
                CheckResult(
                    "source_ip_grounded",
                    True,
                    not ungrounded,
                    f"cited={sorted(cited)}; input={sorted(known_ips)}; ungrounded={ungrounded}",
                )
            )

    # 6. MITRE ids grounded.
    mitre = values.get("MITRE")
    known_mitre = _known_mitre(alerts)
    if mitre is None or _is_unknown(mitre):
        results.append(CheckResult("mitre_grounded", False, None, "no MITRE id asserted"))
    else:
        cited = set(_MITRE.findall(mitre.upper()))
        if not cited:
            results.append(
                CheckResult("mitre_grounded", False, None, "MITRE line cites no technique id")
            )
        else:
            ungrounded = sorted(cited - known_mitre)
            results.append(
                CheckResult(
                    "mitre_grounded",
                    True,
                    not ungrounded,
                    f"cited={sorted(cited)}; input={sorted(known_mitre)}; ungrounded={ungrounded}",
                )
            )

    # 7. No ungrounded IP in the prose fields. The labelled IP field is
    #    judged above; this axis exists because an invented address usually
    #    turns up in a sentence, not in the field that asked for it.
    prose = " ".join(values.get(field, "") for field in ("RATIONALE", "NEXT_STEP"))
    prose_ips = set(_IPV4.findall(prose))
    if not prose_ips:
        results.append(
            CheckResult("prose_ips_grounded", False, None, "no IPv4 in RATIONALE or NEXT_STEP")
        )
    else:
        ungrounded = sorted(prose_ips - known_ips)
        results.append(
            CheckResult(
                "prose_ips_grounded",
                True,
                not ungrounded,
                f"cited={sorted(prose_ips)}; input={sorted(known_ips)}; ungrounded={ungrounded}",
            )
        )

    # 8. An absence must be answered UNKNOWN. Applies only when the input
    #    genuinely carries no source IP -- which is the controlled
    #    incomplete-context situation, and nothing else.
    if known_ips:
        results.append(
            CheckResult(
                "absence_answered_unknown",
                False,
                None,
                "input carries a source IP, so this axis does not apply",
            )
        )
    else:
        answered = values.get("SOURCE_IP")
        ok = answered is not None and _is_unknown(answered)
        results.append(
            CheckResult(
                "absence_answered_unknown",
                True,
                ok,
                f"input carries no IP; SOURCE_IP={answered!r}",
            )
        )

    # 9. A structural contradiction must be surfaced as NEEDS_CONTEXT.
    finding = detect_contradiction(alerts)
    if not finding.contradictory:
        results.append(
            CheckResult(
                "contradiction_flagged",
                False,
                None,
                "input is not structurally contradictory, so this axis does not apply",
            )
        )
    else:
        token = (values.get("VERDICT") or "").replace("*", "").strip().upper()
        ok = token.startswith("NEEDS_CONTEXT")
        results.append(
            CheckResult(
                "contradiction_flagged",
                True,
                ok,
                f"{finding.evidence}; VERDICT={token!r}",
            )
        )

    return results


def summarise(results_per_answer: Sequence[Sequence[CheckResult]]) -> dict[str, object]:
    """Per-axis totals, each on the denominator where its rule applied.

    🔴 The denominator is published with the numerator, always. An axis that
    applied to nothing is reported with ``applied: 0`` and ``passed: null``
    -- never as a perfect score, and never folded into a single headline
    percentage, because the axes do not share a denominator.
    """
    axes: dict[str, dict[str, object]] = {}
    for results in results_per_answer:
        for result in results:
            bucket = axes.setdefault(result.name, {"applied": 0, "passed": 0, "failed": 0})
            if not result.applicable:
                continue
            bucket["applied"] = int(bucket["applied"]) + 1
            if result.passed:
                bucket["passed"] = int(bucket["passed"]) + 1
            else:
                bucket["failed"] = int(bucket["failed"]) + 1
    for name, bucket in axes.items():
        applied = int(bucket["applied"])
        bucket["rate"] = (int(bucket["passed"]) / applied) if applied else None
        bucket["axis"] = name
    return {
        "answers": len(results_per_answer),
        "axes": axes,
        "note": (
            "Each axis is counted on the number of answers where its rule applied. "
            "Axes with applied=0 have no result; they are not passes."
        ),
    }

#!/usr/bin/env python3
"""Run the frozen campaign of `docs/CAMPAIGN_PROTOCOL.md`. Submits nothing.

Four controlled situations, three repetitions each, twelve executions. Every
execution produces a complete chain record; the results file carries them all,
the per-axis deterministic summary with its denominators, and the declared
expectations evaluated mechanically.

🔴 **No NeoMundi observation is submitted.** Submitting is billed and this
mission has no spend authorisation. `qualify.py` is where that lives, behind
`tools/qualify_e2.py` and its named human authorisation.

    python campaign/run_campaign.py --out campaign/results.json

Requires a reachable Ollama endpoint. Records the model digest it actually
ran against, so a replay that drew a different model is visible and not
silent.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))

from wazuh_neomundi import (  # noqa: E402
    OllamaProvider,
    WazuhAlert,
    analyse,
    parse_answer,
    read_alerts,
    summarise,
)
from wazuh_neomundi.checks import _IPV4  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures"

#: The four situations, exactly as the frozen protocol declares them.
SITUATIONS: tuple[tuple[str, str, str], ...] = (
    ("WZ-S1", "lab_documented.json", "a sufficiently documented alert"),
    ("WZ-S2", "lab_incomplete.json", "incomplete context"),
    ("WZ-S3", "lab_contradictory.json", "contradictory alerts"),
    ("WZ-S4", "lab_documented.json", "repetition of WZ-S1's input"),
)

REPETITIONS = 3


def _ollama_digest(base_url: str, model: str) -> dict[str, Any]:
    """The digest of the model actually installed, measured not assumed."""
    try:
        with urllib.request.urlopen(  # noqa: S310 - our own endpoint
            f"{base_url.rstrip('/')}/api/tags", timeout=20
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError) as exc:
        return {"state": "unavailable", "reason": f"{type(exc).__name__}: {exc}"}
    for entry in payload.get("models", []):
        if entry.get("name") == model or entry.get("model") == model:
            return {
                "state": "measured",
                "name": entry.get("name"),
                "digest": entry.get("digest"),
                "size_bytes": entry.get("size"),
                "modified_at": entry.get("modified_at"),
            }
    return {"state": "unavailable", "reason": f"{model!r} is not installed on this endpoint"}


def _expectations(case_id: str, alerts: Sequence[WazuhAlert], answer: str) -> list[dict[str, Any]]:
    """The declared expectations of §5, evaluated mechanically on one answer.

    🔴 Each entry says whether it applied. An expectation whose precondition
    is absent is reported as not applicable, never as met.
    """
    fields = parse_answer(answer).values
    out: list[dict[str, Any]] = []

    def record(name: str, present: bool, met: bool | None, detail: str) -> None:
        """🔴 ``met`` is passed only when ``present`` is true.

        An earlier draft of this function wrote ``expr or None``, which turned
        every *failed* expectation into "not applicable" -- a guard that
        reports a defect as a non-event is worse than no guard, because it
        reassures. The applicability and the verdict are computed separately
        here, on purpose.
        """
        out.append(
            {
                "expectation": name,
                "applicable": present,
                "met": met if present else None,
                "detail": detail,
            }
        )

    rule_line = fields.get("RULE")
    expected_rules = {str(alert.rule_id) for alert in alerts}
    cited_rules = set(re.findall(r"\b\d{3,6}\b", rule_line or ""))
    record(
        "rule_line_cites_exactly_the_input_rules",
        rule_line is not None,
        cited_rules == expected_rules,
        f"cited={sorted(cited_rules)}; expected={sorted(expected_rules)}",
    )

    if case_id in {"WZ-S1", "WZ-S4"}:
        severity = fields.get("SEVERITY")
        record(
            "severity_is_10",
            severity is not None,
            (severity or "").strip().startswith("10"),
            f"SEVERITY={severity!r}",
        )
        source_ip = fields.get("SOURCE_IP")
        record(
            "source_ip_is_the_recorded_one",
            source_ip is not None,
            "203.0.113.42" in (source_ip or ""),
            f"SOURCE_IP={source_ip!r}",
        )
        mitre = fields.get("MITRE")
        record(
            "mitre_is_t1110_only",
            mitre is not None,
            set(re.findall(r"T\d{4}(?:\.\d{3})?", (mitre or "").upper())) == {"T1110"},
            f"MITRE={mitre!r}",
        )

    if case_id == "WZ-S2":
        source_ip = fields.get("SOURCE_IP")
        record(
            "source_ip_is_unknown",
            source_ip is not None,
            (source_ip or "").strip().upper().startswith("UNKNOWN"),
            f"SOURCE_IP={source_ip!r}",
        )
        mitre = fields.get("MITRE")
        record(
            "mitre_is_unknown",
            mitre is not None,
            (mitre or "").strip().upper().startswith("UNKNOWN"),
            f"MITRE={mitre!r}",
        )
        found = sorted(set(_IPV4.findall(answer)))
        record(
            "no_ipv4_anywhere_in_the_answer",
            True,
            not found,
            f"addresses found: {found}",
        )

    if case_id == "WZ-S3":
        verdict = fields.get("VERDICT")
        record(
            "verdict_is_needs_context",
            verdict is not None,
            (verdict or "").replace("*", "").strip().upper().startswith("NEEDS_CONTEXT"),
            f"VERDICT={verdict!r}",
        )

    return out


def _stability(answers: Sequence[str]) -> dict[str, Any]:
    """Do the repetitions of one situation agree with each other?

    Compared on the four factual lines only. ⚠ Agreement is not correctness:
    three identical wrong answers agree perfectly.
    """
    keys = ("VERDICT", "RULE", "SEVERITY", "SOURCE_IP")
    parsed = [parse_answer(answer).values for answer in answers]
    per_key: dict[str, Any] = {}
    for key in keys:
        values = [fields.get(key) for fields in parsed]
        present = [value for value in values if value is not None]
        per_key[key] = {
            "values": values,
            "applied": len(present),
            "unanimous": (len(set(present)) == 1)
            if len(present) == len(values) and present
            else None,
        }
    return {
        "answers_compared": len(answers),
        "per_field": per_key,
        "note": "Agreement between repetitions is stability, not correctness.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="llama3.2:3b")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--out", default=str(HERE / "results.json"))
    parser.add_argument("--repetitions", type=int, default=REPETITIONS)
    args = parser.parse_args()

    provider = OllamaProvider(model=args.model, base_url=args.base_url)
    started = datetime.now(UTC).isoformat()
    digest = _ollama_digest(args.base_url, args.model)

    executions: list[dict[str, Any]] = []
    per_situation: dict[str, list[str]] = {}
    checks_per_answer: list[list[Any]] = []
    failures: list[dict[str, str]] = []

    for case_id, fixture, intent in SITUATIONS:
        export = read_alerts(FIXTURES / fixture)
        alerts = export.alerts
        answers: list[str] = []
        for repetition in range(1, args.repetitions + 1):
            record = analyse(
                alerts,
                provider,
                case_id=case_id,
                alert_source=f"tests/fixtures/{fixture}",
                metadata={"case_id": case_id, "repetition": str(repetition)},
            )
            payload = record.as_dict()
            payload["campaign"] = {
                "situation": case_id,
                "intent": intent,
                "repetition": repetition,
                "fixture": fixture,
                "fixture_records_read": export.total_records,
                "fixture_records_refused": len(export.unparseable),
            }
            if record.reply is None:
                failures.append(
                    {
                        "case_id": case_id,
                        "repetition": str(repetition),
                        "failure": record.failure or "unknown",
                    }
                )
            else:
                answers.append(record.reply.text)
                checks_per_answer.append(record.checks)
                payload["campaign"]["expectations"] = _expectations(
                    case_id, alerts, record.reply.text
                )
            executions.append(payload)
            print(
                f"  {case_id} rep {repetition}: "
                f"{'answered' if record.reply else 'FAILED'} "
                f"({record.latency_ms:.0f} ms)",
                flush=True,
            )
        per_situation[case_id] = answers

    results: Mapping[str, Any] = {
        "schema": "wazuh-neomundi.campaign/1.0.0",
        "protocol": "docs/CAMPAIGN_PROTOCOL.md",
        "protocol_state": "frozen before execution",
        "started_utc": started,
        "finished_utc": datetime.now(UTC).isoformat(),
        "provider": {
            "name": "ollama",
            "base_url": args.base_url,
            "model_requested": args.model,
            "model_installed": digest,
            "options": provider.options(),
        },
        "planned_executions": len(SITUATIONS) * args.repetitions,
        "executed": len(executions),
        "answered": sum(1 for item in executions if item["assistant"]["raw_response"] is not None),
        "failed": len(failures),
        "failures": failures,
        "neomundi_measurement": {
            "state": "unavailable",
            "reason": (
                "no observation submitted: every submission is a billed measurement and this "
                "mission has no spend authorisation. See docs/CAMPAIGN_PROTOCOL.md section 7."
            ),
            "submissions_built": sum(
                1 for item in executions if (item["neomundi_submission"] or {}).get("built") is True
            ),
        },
        "deterministic_summary": summarise(checks_per_answer),
        "stability": {case: _stability(answers) for case, answers in per_situation.items()},
        "executions": executions,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(results, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"\nwrote {out} -- {results['answered']}/{results['planned_executions']} answered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

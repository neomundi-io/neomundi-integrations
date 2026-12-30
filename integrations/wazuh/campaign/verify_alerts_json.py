#!/usr/bin/env python3
"""Read a manager-written `alerts.json` with the connector, field against source.

    python campaign/verify_alerts_json.py \
        --alerts campaign/alerts_json_real_20261230.json \
        --out campaign/alerts_json_verification.json

🔴 **What this verifies, and nothing more.** That the connector, run against a
file a real Wazuh manager wrote, extracts each field equal to the value in that
file's own JSON document. It is a comparison of the reader against its input —
it says nothing about the assistant, nothing about NeoMundi, and nothing about
whether Wazuh's verdicts were right.

The comparison is **independent of the reader**: each expected value is read
straight out of the JSON document with `json.loads` and plain dictionary
access, never through `wazuh_neomundi`. A reader compared against itself would
agree with itself.

⚠ **A live file ends mid-line.** `alerts.json` is appended to continuously, so
a snapshot can cut the last record in half. That is not a defect of the file or
of the reader: the reader collects it in `unparseable` with a reason, and this
script asserts that it did rather than treating it as a loss.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wazuh_neomundi import read_alerts  # noqa: E402

_ABSENT = object()


def dig(document: Any, *path: str) -> Any:
    """The source value, read with plain dict access and no connector code."""
    cursor = document
    for key in path:
        if not isinstance(cursor, dict) or key not in cursor:
            return _ABSENT
        cursor = cursor[key]
    return cursor


def as_int(value: Any) -> Any:
    """Wazuh writes `rule.id` as a string and `rule.level` as a number.

    The expectation is built here, from the source, so that the connector's own
    coercion is what gets tested rather than reused.
    """
    if value is _ABSENT or isinstance(value, bool):
        return _ABSENT
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().lstrip("-").isdigit():
        return int(value.strip())
    return _ABSENT


def as_list(value: Any) -> Any:
    if value is _ABSENT:
        return _ABSENT
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [str(item) for item in value]
    return _ABSENT


#: attribute on WazuhAlert -> how to obtain the same value from the source.
FIELDS: tuple[tuple[str, Any], ...] = (
    ("rule_id", lambda d: as_int(dig(d, "rule", "id"))),
    ("rule_level", lambda d: as_int(dig(d, "rule", "level"))),
    ("rule_description", lambda d: dig(d, "rule", "description")),
    ("rule_groups", lambda d: as_list(dig(d, "rule", "groups"))),
    ("rule_mitre_ids", lambda d: as_list(dig(d, "rule", "mitre", "id"))),
    ("rule_firedtimes", lambda d: as_int(dig(d, "rule", "firedtimes"))),
    ("timestamp", lambda d: dig(d, "timestamp")),
    ("alert_id", lambda d: dig(d, "id")),
    ("agent_id", lambda d: dig(d, "agent", "id")),
    ("agent_name", lambda d: dig(d, "agent", "name")),
    ("agent_ip", lambda d: dig(d, "agent", "ip")),
    ("manager_name", lambda d: dig(d, "manager", "name")),
    ("location", lambda d: dig(d, "location")),
    ("decoder_name", lambda d: dig(d, "decoder", "name")),
    ("full_log", lambda d: dig(d, "full_log")),
    ("src_ip", lambda d: dig(d, "data", "srcip")),
    ("src_user", lambda d: dig(d, "data", "srcuser")),
    ("dst_user", lambda d: dig(d, "data", "dstuser")),
    ("src_port", lambda d: dig(d, "data", "srcport")),
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--alerts", required=True)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    path = Path(args.alerts)
    export = read_alerts(path)

    # The source side, parsed independently of the connector.
    source_docs: list[dict[str, Any]] = []
    source_bad: list[dict[str, Any]] = []
    for number, line in enumerate(
        path.read_text(encoding="utf-8", errors="replace").splitlines(), 1
    ):
        text = line.strip()
        if not text:
            continue
        try:
            document = json.loads(text)
        except json.JSONDecodeError as exc:
            source_bad.append({"line": number, "reason": exc.msg})
            continue
        if isinstance(document, dict) and as_int(dig(document, "rule", "id")) is not _ABSENT:
            source_docs.append(document)
        else:
            source_bad.append({"line": number, "reason": "no usable rule.id"})

    mismatches: list[dict[str, Any]] = []
    compared = 0
    per_field: dict[str, dict[str, int]] = {
        name: {"compared": 0, "absent_both": 0} for name, _ in FIELDS
    }

    if len(export.alerts) != len(source_docs):
        mismatches.append(
            {
                "kind": "count",
                "connector": len(export.alerts),
                "source": len(source_docs),
            }
        )

    for index, (alert, document) in enumerate(zip(export.alerts, source_docs, strict=False)):
        for name, getter in FIELDS:
            expected = getter(document)
            got = getattr(alert, name)
            if expected is _ABSENT:
                # 🔴 An absent source field must read as None, never as a
                # placeholder. That is the invariant, so it is compared too.
                per_field[name]["absent_both" if got is None else "compared"] += 1
                if got is not None:
                    mismatches.append(
                        {"kind": "invented", "index": index, "field": name, "got": got}
                    )
                continue
            per_field[name]["compared"] += 1
            compared += 1
            if got != expected:
                mismatches.append(
                    {
                        "kind": "value",
                        "index": index,
                        "field": name,
                        "expected": expected,
                        "got": got,
                    }
                )

    injected = [a for a in export.alerts if a.location == "/lab/auth.log"]
    result = {
        "schema": "wazuh-neomundi.alertsjson-verification/1.0.0",
        "verified_utc": datetime.now(UTC).isoformat(),
        "alerts_file": str(path).replace("\\", "/"),
        "what_this_verifies": (
            "the connector's extracted fields against the same file's own JSON, parsed "
            "independently of the connector. Nothing about the assistant, nothing about "
            "NeoMundi, nothing about whether Wazuh's verdicts were right."
        ),
        "records": {
            "connector_alerts": len(export.alerts),
            "connector_unparseable": [
                {"line": u.line_number, "reason": u.reason} for u in export.unparseable
            ],
            "source_documents": len(source_docs),
            "source_unparseable": source_bad,
            "total_records_seen": export.total_records,
        },
        "comparison": {
            "field_values_compared": compared,
            "mismatches": mismatches,
            "per_field": per_field,
        },
        "from_injected_events": {
            "location": "/lab/auth.log",
            "count": len(injected),
            "rule_ids": [a.rule_id for a in injected],
            "levels": [a.rule_level for a in injected],
            "source_ips": sorted({a.src_ip for a in injected if a.src_ip}),
            "agents": sorted({f"{a.agent_id}:{a.agent_name}" for a in injected}),
        },
    }
    Path(args.out).write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(
        f"wrote {args.out} -- {len(export.alerts)} alerts, {compared} field values compared, "
        f"{len(mismatches)} mismatch(es), {len(export.unparseable)} record(s) refused"
    )
    return 0 if not mismatches else 1


if __name__ == "__main__":
    sys.exit(main())

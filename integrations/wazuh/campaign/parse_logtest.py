#!/usr/bin/env python3
"""Turn a `wazuh-logtest -v` transcript into a structured record.

    python campaign/parse_logtest.py <transcript> <events-file>   # -> JSON on stdout

Kept as its own file, not inlined in `lab_logtest.sh`, for one reason: a parser
embedded in a shell heredoc cannot be unit-tested, and this one has already
been wrong once.

🔴 **The field names are the tool's, verified against a real run.** A first
version searched for ``Level:`` and ``Phase 2: Completed rule filtering``.
`wazuh-logtest` prints ``level:`` in lowercase and
``**Phase 3: Completed filtering (rules).``. That version therefore reported an
**empty** level list -- which reads as a fact about Wazuh and was a fact about
the regex. Parse what the tool prints, never what you expect it to print.

⚠ **Decisions and alerts are not the same count.** A level-0 decision generates
no alert, and the engine says so in its own words, so both numbers are
reported.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

#: One block per rule-filtering decision, as the tool delimits them.
BLOCK = re.compile(r"\*\*Phase 3: Completed filtering \(rules\)\.\n(.*?)(?=\n\*\*|\Z)", re.S)

#: The fields lifted out of each block, spelled as the tool spells them.
FIELDS = (
    "id",
    "level",
    "description",
    "groups",
    "firedtimes",
    "frequency",
    "mitre.id",
    "mitre.tactic",
    "mitre.technique",
    "pci_dss",
    "gdpr",
    "hipaa",
    "nist_800_53",
    "tsc",
)


def field(block: str, name: str) -> str | None:
    """One field of one block, or ``None`` when the block does not carry it.

    🔴 ``None`` means the tool printed no such line. It is never an empty
    string: "not printed" and "printed empty" are different observations.
    """
    match = re.search(r"^\t" + re.escape(name) + r": '(.*)'$", block, re.M)
    return match.group(1) if match else None


def parse(raw: str, events: list[str]) -> dict[str, object]:
    blocks = BLOCK.findall(raw)
    alerts = [{name.replace(".", "_"): field(b, name) for name in FIELDS} for b in blocks]
    return {
        "schema": "wazuh-neomundi.logtest-lab/1.0.0",
        "parser_version": "2.0.0",
        "produced_utc": datetime.datetime.now(datetime.UTC).isoformat(),
        "tool": "wazuh-logtest -v, inside wazuh/wazuh-manager:4.14.12",
        "events_submitted": len(events),
        "events": events,
        "events_sha256": hashlib.sha256("\n".join(events).encode()).hexdigest(),
        "rule_filtering_phases_completed": len(blocks),
        "alerts_generated": raw.count("**Alert to be generated."),
        "alerts": alerts,
        "distinct_rule_ids": sorted({a["id"] for a in alerts if a["id"]}, key=int),
        "levels_reported": [a["level"] for a in alerts],
        "raw_output": raw,
        "raw_output_sha256": hashlib.sha256(raw.encode()).hexdigest(),
    }


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: parse_logtest.py <transcript> <events-file>", file=sys.stderr)
        return 2
    raw = Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace")
    events = [
        line for line in Path(sys.argv[2]).read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    print(json.dumps(parse(raw, events), ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

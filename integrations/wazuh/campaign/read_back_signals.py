#!/usr/bin/env python3
"""Re-read the E2 observations and reconcile the whole chain, phase by phase.

    export NEOMUNDI_VERIFICATION_KEY=...        # never on a command line
    python campaign/read_back_signals.py \
        --evidence evidence/e2_qualification_20261230T145221Z.json \
        --out campaign/e2_chain_reconciliation.json

🟢 **Reading costs nothing.** `GET /v1/govern/{request_id}` returns a stored
observation; it produces no new one. That is what makes this reconciliation
free to re-run, and re-runnable by anyone holding a key for the same account.

What it produces, per billed phase, is the thing the mission asked for and the
submission alone could not give: the alert, the exact prompt digest, the raw
answer, **the deterministic checks**, and **the NeoMundi signals the API
actually returned** -- kept apart, never merged.

🔴 The two are reported side by side and never summed. A deterministic check
is a string comparison against the alert. A NeoMundi signal is an evaluator's
output. Reading one as the other would attribute to NeoMundi a detection it
has not been shown to make.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

BASE_URL = "https://api.neomundi.io"

#: The signal names this script lifts out of a stored observation, as the API
#: spells them. ⚠ A name absent from a response is reported absent, never
#: filled in: an unmeasured signal and a zero are different answers.
SIGNAL_PATHS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("measurement_status", ("measurement", "status")),
    ("measurement_coverage", ("measurement", "coverage")),
    ("checks_attempted", ("measurement", "checks_attempted")),
    ("checks_succeeded", ("measurement", "checks_succeeded")),
    ("degraded_g_inputs", ("measurement", "degraded_g_inputs")),
    ("missing_required_signals", ("measurement", "missing_required_signals")),
    ("measured_signals", ("measured_signals",)),
    ("unmeasured_signals", ("unmeasured_signals",)),
    ("g_score", ("g_score",)),
    ("g_final", ("g_final",)),
    ("v_score", ("v_score",)),
    ("coherence_score", ("quality", "coherence_score")),
    ("semantic_risk", ("quality", "semantic_risk")),
    ("factual_hallucination_score", ("quality", "factual_hallucination_score")),
    ("semantic_instability_score", ("quality", "semantic_instability_score")),
    ("information_density", ("quality", "information_density")),
    ("stability_score", ("quality", "stability_score")),
    ("confidence", ("quality", "confidence")),
    ("suspect_phrases", ("quality", "suspect_phrases")),
    ("governance_decision", ("governance", "decision")),
    ("governance_decision_basis", ("governance", "decision_basis")),
    ("governance_reasons", ("governance", "reasons")),
    ("cost", ("cost",)),
    ("model", ("model",)),
    ("provider", ("provider",)),
    ("token_count_source", ("token_count_source",)),
    ("measurement_version", ("audit", "measurement_version")),
)

_ABSENT = object()


def _dig(document: Any, path: tuple[str, ...]) -> Any:
    """Walk ``path``; return the sentinel the moment it leaves the document.

    🔴 Absent and ``null`` are distinguished. The API returning `null` for a
    signal is an observation about that signal; the field not existing is an
    observation about the contract.
    """
    cursor = document
    for part in path:
        if not isinstance(cursor, dict) or part not in cursor:
            return _ABSENT
        cursor = cursor[part]
    return cursor


def fetch(request_id: str, api_key: str) -> tuple[int, dict[str, Any] | None]:
    """Read one stored observation. No observation is created by this."""
    # 🔴 THE `User-Agent` IS LOAD-BEARING, and an earlier version of this
    # comment blamed the wrong header.
    #
    # Measured by isolating the four combinations on 2026-12-30, against the
    # same stored observation:
    #
    #   403  X-API-Key alone, urllib's default UA ("Python-urllib/3.12")
    #   200  X-API-Key + an explicit User-Agent
    #   200  X-API-Key + Authorization: Bearer + an explicit User-Agent
    #   422  Authorization: Bearer alone + an explicit User-Agent  (no key)
    #
    # So a bare `urllib` client is refused **for its User-Agent**, with a 403
    # that reads exactly like a permissions problem and is not one. The
    # `Authorization: Bearer` header is harmless either way -- the first draft
    # of this file blamed it, which was wrong, and the table above is why.
    request = urllib.request.Request(  # noqa: S310 - our own host, fixed above
        f"{BASE_URL}/v1/govern/{request_id}",
        headers={
            "X-API-Key": api_key,
            "Accept": "application/json",
            "User-Agent": "wazuh-neomundi-readback/0.1.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        return exc.code, None
    except (urllib.error.URLError, json.JSONDecodeError, TimeoutError):
        return 0, None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", required=True, help="the E2 evidence file to reconcile")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    api_key = os.environ.get("NEOMUNDI_VERIFICATION_KEY", "").strip()
    if not api_key:
        raise SystemExit(
            "REFUSED: NEOMUNDI_VERIFICATION_KEY is not set.\n"
            "It lives in the Windows USER scope, which a shell does not inherit."
        )

    evidence = json.loads(Path(args.evidence).read_text(encoding="utf-8"))
    rows: list[dict[str, Any]] = []

    for record in evidence["records"]:
        if not record.get("submitted") or not record.get("request_id"):
            rows.append(
                {
                    "phase": record["phase"],
                    "billed": False,
                    "status": record["status"],
                    "reason": record.get("reason"),
                    "neomundi_signals": {
                        "state": "not_submitted",
                        "reason": "this phase submitted nothing, so there is nothing to read back",
                    },
                }
            )
            continue

        status, body = fetch(record["request_id"], api_key)
        signals: dict[str, Any] = {}
        absent: list[str] = []
        if body is not None:
            for name, path in SIGNAL_PATHS:
                value = _dig(body, path)
                if value is _ABSENT:
                    absent.append(name)
                else:
                    signals[name] = value

        checks = record.get("deterministic_checks") or []
        applied = [c for c in checks if c["applicable"]]
        failed = [c for c in applied if not c["passed"]]

        rows.append(
            {
                "phase": record["phase"],
                "billed": True,
                "request_id": record["request_id"],
                "chain_execution_id": record.get("chain_execution_id"),
                "prompt_sha256": record.get("prompt_sha256"),
                "model_served": record.get("model_served"),
                "token_count": record.get("token_count"),
                "latency_ms": record.get("latency_ms"),
                "raw_response": record.get("raw_response"),
                # --- kept apart, on purpose --------------------------------
                "deterministic_checks": {
                    "axes_total": len(checks),
                    "axes_applied": len(applied),
                    "axes_failed": [c["name"] for c in failed],
                    "detail": checks,
                },
                "neomundi_signals": {
                    "state": "read_back" if body is not None else "unavailable",
                    "http_status": status,
                    "fields_absent_from_response": absent,
                    "values": signals,
                },
            }
        )
        time.sleep(0.25)  # stay well under 60 req/min

    out = {
        "schema": "wazuh-neomundi.e2-reconciliation/1.0.0",
        "reconciled_utc": datetime.now(UTC).isoformat(),
        "api_base_url": BASE_URL,
        "source_evidence": args.evidence.replace("\\", "/"),
        "reading_is_free": (
            "GET /v1/govern/{request_id} returns a stored observation and creates none; "
            "this reconciliation billed nothing."
        ),
        "separation": (
            "deterministic_checks are string comparisons of an answer against its own alert. "
            "neomundi_signals are an evaluator's outputs. They are reported side by side and "
            "never merged, and no detection capability is attributed to NeoMundi that a signal "
            "here does not establish."
        ),
        "phases": rows,
    }
    Path(args.out).write_text(
        json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    billed = sum(1 for r in rows if r["billed"])
    read = sum(1 for r in rows if r["neomundi_signals"]["state"] == "read_back")
    print(f"wrote {args.out} -- {billed} billed phase(s), {read} read back")
    return 0 if billed == read else 1


if __name__ == "__main__":
    sys.exit(main())

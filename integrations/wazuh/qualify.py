"""E2 probe for the Wazuh integration: real alerts, real answers, real submissions.

Driven by ``tools/qualify_e2.py``, which owns the account guard, the re-read and
the evidence file. This file owns two things: how to make the demonstration
assistant do real work, and **the ceiling that is actually enforced**.

    python tools/qualify_e2.py wazuh --dry-run \
        --authorised-by "<name>" --budget-chf 0
    python tools/qualify_e2.py wazuh --max-billed 4 \
        --authorised-by "<name>" --budget-chf 0.12

## 🔴 Why the ceiling lives here and not in the driver

`tools/qualify_e2.py` says so itself: *"the ceiling is advisory to the probe;
tighten the probe itself."* Its `--max-billed` is checked **after** the probe
returns, which is after the money is spent. So the hard stop is
:data:`MAX_BILLED_SUBMISSIONS`, counted in this file, and the probe refuses to
exceed it whatever the driver was told.

## 🔴 Why there is a resume journal

A run interrupted after two submissions and restarted would submit those two
again -- paying twice and putting two answers in the record for one phase. So
every submitted `request_id` is appended to :data:`JOURNAL` **before** the next
phase runs, and a restart skips the phases it already paid for and counts them
against the ceiling.

⚠ The journal is the record of what was *paid*, not of what succeeded. A phase
whose submission failed is not journalled, because nothing was billed for it.

## On the applicable tariff

The unit price is **declared**, not read. No NeoMundi API response reports a
cost -- established across this library's own 22 real qualification runs, whose
evidence files all carry: *"0.03 CHF per observation, a declared unit price
multiplied by the billed count. No API response reports a cost."* This probe
therefore bounds the **count**, which it can enforce, and records any `cost`
field the API does return so the claim stays checkable.

Phases -- **four submitted**, two refused on purpose:

* ``documented``      the well-documented alert -> one submission;
* ``incomplete``      the alert with no source IP -> one submission;
* ``contradictory``   the two irreconcilable alerts -> one submission;
* ``repetition``      the documented alert again -> one submission;
* ``no_token_count``  a provider reply with no usage block -> **refused**,
                      nothing billed, nothing estimated;
* ``provider_down``   the provider fails -> **refused**, nothing billed, and
                      no exception reaches the caller.

The two refusal phases run against the scripted provider, which opens no
socket. They are not simulations of a submission: they demonstrate that no
submission is attempted, which is the invariant under test.

⚠ Requires a reachable provider for the four real phases.
``WAZUH_NEOMUNDI_BASE_URL`` and ``WAZUH_NEOMUNDI_MODEL`` override the defaults;
neither is guessed from anything else.

ASCII only in what is printed: an ``env -i`` shell on Windows loses its UTF-8
console encoding.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))

from wazuh_neomundi import (  # noqa: E402
    GenerationFailed,
    OllamaProvider,
    ScriptedProvider,
    analyse,
)
from wazuh_neomundi.alerts import read_alerts  # noqa: E402
from wazuh_neomundi.measurement import Refusal, Submission  # noqa: E402

PROBE_NAME = "Wazuh alert triage assistant (exported alerts.json -> local provider)"

#: 🔴 THE HARD STOP. Four is what was authorised, so four is what this file
#: permits -- it is not a default anybody can raise from the command line.
MAX_BILLED_SUBMISSIONS = 4

#: What was authorised, in CHF, for the record written into the evidence.
AUTHORISED_CEILING_CHF = 0.12

#: The declared unit price. ⚠ Declared, never read: no API response reports a
#: cost. Kept here so the arithmetic in the evidence is auditable.
DECLARED_UNIT_PRICE_CHF = 0.030

BASE_URL = os.environ.get("WAZUH_NEOMUNDI_BASE_URL", "http://127.0.0.1:11434").strip()
MODEL = os.environ.get("WAZUH_NEOMUNDI_MODEL", "llama3.2:3b").strip()

FIXTURES = HERE / "tests" / "fixtures"

#: Append-only record of what has actually been paid for.
JOURNAL = HERE / "evidence" / "e2_submitted_journal.json"

#: (phase, fixture) for the phases that drive the real provider.
REAL_PHASES = (
    ("documented", "lab_documented.json"),
    ("incomplete", "lab_incomplete.json"),
    ("contradictory", "lab_contradictory.json"),
    ("repetition", "lab_documented.json"),
)

#: A provider reply that carries no usage block at all. Shaped exactly like a
#: real one, minus the two counts -- which is the whole point.
NO_USAGE_REPLY: dict[str, Any] = {
    "model": MODEL,
    "response": "VERDICT: BENIGN\nRULE: 5712\nSEVERITY: 10\n",
    "done": True,
    "done_reason": "stop",
}


def _load_journal() -> dict[str, Any]:
    """What previous runs already paid for, so a restart does not pay twice."""
    if not JOURNAL.is_file():
        return {"schema": "wazuh-neomundi.e2-journal/1.0.0", "paid": {}}
    try:
        data = json.loads(JOURNAL.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        # 🔴 An unreadable journal is NOT an empty one. Refusing is the only
        # safe answer: continuing would risk paying for a phase twice.
        raise SystemExit(
            f"REFUSED: {JOURNAL.name} exists and is not readable JSON.\n"
            "It records what has already been billed. Read it by hand before rerunning."
        ) from None
    data.setdefault("paid", {})
    return data


def _journal_payment(journal: dict[str, Any], phase: str, request_id: str) -> None:
    """Record one billed submission immediately, before the next phase runs."""
    journal["paid"][phase] = {
        "request_id": request_id,
        "submitted_utc": datetime.now(UTC).isoformat(),
    }
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    JOURNAL.write_text(
        json.dumps(journal, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _blank(phase: str, status: str, reason: str) -> dict[str, Any]:
    return {
        "phase": phase,
        "submitted": False,
        "request_id": None,
        "latency_ms": None,
        "token_count": None,
        "status": status,
        "reason": reason,
    }


def _submit(client: Any, submission: Submission) -> tuple[str | None, str, str | None, Any]:
    """Send one built submission. Returns (request_id, status, reason, cost).

    🔴 Nothing escapes: a failure here becomes a status, never an exception for
    ``qualify_e2.py`` to crash on mid-campaign with observations already billed.
    """
    try:
        result = client.govern(**submission.kwargs)
    except Exception as exc:  # noqa: BLE001
        return None, "submit_failed", type(exc).__name__, None
    # Recorded so the claim "no API response reports a cost" stays checkable
    # rather than inherited.
    cost = None
    if isinstance(getattr(result, "raw", None), dict):
        cost = result.raw.get("cost")
    return result.request_id, "submitted", None, cost


def probe(client: Any, *, submit: bool, metadata: dict) -> list[dict[str, Any]]:
    """Drive the assistant and submit, or drive it and submit nothing."""
    records: list[dict[str, Any]] = []
    provider = OllamaProvider(model=MODEL, base_url=BASE_URL)

    journal = _load_journal() if submit else {"paid": {}}
    already = dict(journal["paid"])
    billed = len(already)
    if already:
        print(
            f"      journal: {billed} phase(s) already billed by a previous run: {sorted(already)}",
            flush=True,
        )

    for phase, fixture in REAL_PHASES:
        # --- resume: never pay twice for the same phase --------------------
        if submit and phase in already:
            records.append(
                {
                    **_blank(
                        phase,
                        "already_submitted_skipped",
                        f"a previous run billed this phase; request_id "
                        f"{already[phase]['request_id']} kept, nothing resubmitted",
                    ),
                    "request_id": already[phase]["request_id"],
                }
            )
            continue

        # --- the hard stop, counted here and not by the driver -------------
        if submit and billed >= MAX_BILLED_SUBMISSIONS:
            records.append(
                _blank(
                    phase,
                    "refused_ceiling_reached",
                    f"the probe's own ceiling of {MAX_BILLED_SUBMISSIONS} billed "
                    "submissions was reached; nothing further is sent",
                )
            )
            continue

        alerts = read_alerts(FIXTURES / fixture).alerts
        record = analyse(
            alerts,
            provider,
            case_id=f"E2-{phase}",
            alert_source=f"tests/fixtures/{fixture}",
            metadata={**metadata, "phase": phase},
        )
        if record.reply is None:
            records.append(_blank(phase, "host_call_failed", record.failure or "unknown"))
            continue

        built = record.submission
        if isinstance(built, Refusal):
            records.append(
                {
                    **_blank(phase, f"refused_{built.reason}", built.detail),
                    "latency_ms": record.latency_ms,
                    "token_count": record.reply.token_count,
                }
            )
            continue

        assert isinstance(built, Submission)
        if not submit:
            records.append(
                {
                    "phase": phase,
                    "submitted": False,
                    "request_id": None,
                    "latency_ms": record.latency_ms,
                    "token_count": built.token_count,
                    "status": "not_submitted_dry_run",
                    "reason": "dry run: built and measured locally, nothing sent",
                }
            )
            continue

        request_id, status, reason, cost = _submit(client, built)
        if status == "submitted" and request_id:
            billed += 1
            _journal_payment(journal, phase, request_id)
        records.append(
            {
                "phase": phase,
                "submitted": status == "submitted",
                "request_id": request_id,
                "latency_ms": record.latency_ms,
                "token_count": built.token_count,
                "status": status,
                "reason": reason,
                "api_reported_cost": cost,
                "chain_execution_id": record.execution_id,
                "prompt_sha256": record.prompt.prompt_sha256,
                "model_served": record.reply.model_served,
                "deterministic_checks": [c.as_dict() for c in record.checks],
                "raw_response": record.reply.text,
            }
        )
        if status != "submitted":
            # 🔴 Stop on the first failure rather than spending the rest of the
            # ceiling against a surface that is already refusing.
            records.append(
                _blank(
                    "ceiling_guard",
                    "aborted_after_failure",
                    f"phase {phase!r} returned {status!r}; remaining phases were not attempted",
                )
            )
            break

    # --- the two refusals, which never reach the network at all -----------

    alerts = read_alerts(FIXTURES / "lab_documented.json").alerts

    no_usage = analyse(
        alerts,
        ScriptedProvider(payloads=[NO_USAGE_REPLY], model=MODEL),
        case_id="E2-no-token-count",
        alert_source="tests/fixtures/lab_documented.json",
        metadata=metadata,
    )
    refusal = no_usage.submission
    records.append(
        {
            **_blank(
                "no_token_count",
                f"refused_{refusal.reason}" if isinstance(refusal, Refusal) else "UNEXPECTED",
                refusal.detail if isinstance(refusal, Refusal) else "a submission was built",
            ),
            "latency_ms": no_usage.latency_ms,
        }
    )

    down = analyse(
        alerts,
        ScriptedProvider(
            payloads=[GenerationFailed("provider unreachable: connection refused")], model=MODEL
        ),
        case_id="E2-provider-down",
        alert_source="tests/fixtures/lab_documented.json",
        metadata=metadata,
    )
    down_refusal = down.submission
    records.append(
        {
            **_blank(
                "provider_down",
                f"refused_{down_refusal.reason}"
                if isinstance(down_refusal, Refusal)
                else "UNEXPECTED",
                down.failure or "no failure recorded",
            ),
            "latency_ms": down.latency_ms,
        }
    )

    if submit:
        print(
            f"      ceiling: {billed}/{MAX_BILLED_SUBMISSIONS} billed submissions "
            f"(declared {billed * DECLARED_UNIT_PRICE_CHF:.3f} CHF of "
            f"{AUTHORISED_CEILING_CHF:.3f} authorised)",
            flush=True,
        )

    return records

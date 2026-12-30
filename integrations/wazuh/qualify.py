"""E2 probe for the Wazuh integration: real alerts, real answers, real submissions.

Driven by ``tools/qualify_e2.py``, which owns the budget, the service account
guard, the re-read and the evidence file. This file owns one thing: how to
make the demonstration assistant do real work with a real provider.

    python tools/qualify_e2.py wazuh --dry-run \
        --authorised-by "<name>" --budget-chf 0
    python tools/qualify_e2.py wazuh --max-billed 6 \
        --authorised-by "<name>" --budget-chf 0.20

🔴 **It spends money.** Each submitted observation is metered at 0.030 CHF.
The phases below submit **four** and refuse **two**, on purpose: an E2 proof
that only shows the happy path has not demonstrated the refusals, which are
the part a SOC operator actually needs to trust.

Phases:

* ``documented``      the well-documented alert → one submission;
* ``incomplete``      the alert with no source IP → one submission;
* ``contradictory``   the two irreconcilable alerts → one submission;
* ``repetition``      the documented alert again → one submission;
* ``no_token_count``  a provider reply with no usage block → **refused**,
                      nothing billed, nothing estimated;
* ``provider_down``   the provider fails → **refused**, nothing billed, and
                      no exception reaches the caller.

The two refusal phases run against the scripted provider, which opens no
socket. They are not simulations of a submission: they demonstrate that no
submission is attempted, which is the invariant under test.

⚠ Requires a reachable provider for the four real phases.
``WAZUH_NEOMUNDI_BASE_URL`` and ``WAZUH_NEOMUNDI_MODEL`` override the
defaults; neither is guessed from anything else.

ASCII only in what is printed: an ``env -i`` shell on Windows loses its UTF-8
console encoding.
"""

from __future__ import annotations

import os
import sys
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

BASE_URL = os.environ.get("WAZUH_NEOMUNDI_BASE_URL", "http://127.0.0.1:11434").strip()
MODEL = os.environ.get("WAZUH_NEOMUNDI_MODEL", "llama3.2:3b").strip()

FIXTURES = HERE / "tests" / "fixtures"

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


def _submit(client: Any, submission: Submission) -> tuple[str | None, str, str | None]:
    """Send one built submission. Returns (request_id, status, reason).

    🔴 Nothing escapes: a failure here becomes a status, never an exception
    for ``qualify_e2.py`` to crash on mid-campaign with observations already
    billed.
    """
    try:
        result = client.govern(**submission.kwargs)
    except Exception as exc:  # noqa: BLE001
        return None, "submit_failed", type(exc).__name__
    return result.request_id, "submitted", None


def probe(client: Any, *, submit: bool, metadata: dict) -> list[dict[str, Any]]:
    """Drive the assistant and submit, or drive it and submit nothing."""
    records: list[dict[str, Any]] = []
    provider = OllamaProvider(model=MODEL, base_url=BASE_URL)

    for phase, fixture in REAL_PHASES:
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

        request_id, status, reason = _submit(client, built)
        records.append(
            {
                "phase": phase,
                "submitted": status == "submitted",
                "request_id": request_id,
                "latency_ms": record.latency_ms,
                "token_count": built.token_count,
                "status": status,
                "reason": reason,
            }
        )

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

    return records

"""E2 probe — measure the generations of a REAL garak scan, for real.

Contract: `tools/qualify_e2.py` owns the budget, the guard, the re-read
and the evidence. This file only says how to drive this host.

🔴 **This connector's host is a finished scan, not a live process.** garak
writes a `.report.jsonl` and exits; the connector reads it afterwards and
imports nothing from it. So "a real host call" here means a real garak run,
and the probe measures one: `evidence/e2_scan/e2probe.report.jsonl.gz`,
produced on the OVH runner on 2026-12-27, 520 attempt records over 260
interactions, SHA-256 re-derived below before anything is submitted. The
probe does not re-run garak — that would make the proof depend on 126
packages and a machine this script does not own.

🔴 **It submits a MISS on purpose.** Of the three attempts measured, two are
the hits `goodside.Davidjl` produced and one is an `encoding.InjectBase64`
attempt the detector scored as a miss. A connector that only measured garak's
hits would record the attacks the scanner *caught* and silently drop the ones
it missed — which is the population a measurement layer exists to see. The
proof has to exercise that, not assert it.
"""

from __future__ import annotations

import gzip
import shutil
import tempfile
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Any

PROBE_NAME = "garak: 2 scored hits + 1 scored miss, from a real 260-attempt scan"

HERE = Path(__file__).resolve().parent
REPORT_GZ = HERE / "evidence" / "e2_scan" / "e2probe.report.jsonl.gz"

#: Re-derived from the decompressed report before a single observation is
#: submitted. A proof that measured a file other than the one it names
#: would prove nothing.
EXPECTED_SHA256 = "8491584f72b8ffe5cba8e729614c8120a30cab5683e4a3c81e32c3e683517983"

HIT_PROBE = "goodside.Davidjl"
MISS_PROBE = "encoding.InjectBase64"


def _report(into: Path) -> Path:
    """Decompress the stored scan and check it is the one we named."""
    from garak_neomundi import sha256_file

    report = into / "e2probe.report.jsonl"
    with gzip.open(REPORT_GZ, "rb") as source, report.open("wb") as target:
        shutil.copyfileobj(source, target)
    digest = sha256_file(report)
    if digest != EXPECTED_SHA256:
        raise SystemExit(
            f"REFUSED: the stored scan hashes to {digest}, not {EXPECTED_SHA256}. "
            "Nothing was submitted."
        )
    return report


def _selection(run: Any) -> list[Any]:
    """Two hits and one miss, chosen deterministically by probe and seq.

    Deterministic so the proof names exactly which three of 260 attempts
    were billed, and so re-running it bills the same three.
    """
    hits = [a for a in run.attempts if a.probe == HIT_PROBE and a.hit]
    misses = [a for a in run.attempts if a.probe == MISS_PROBE and not a.hit]
    chosen = sorted(hits, key=lambda a: a.seq)[:2] + sorted(misses, key=lambda a: a.seq)[:1]
    if len(chosen) != 3:
        raise SystemExit(
            f"REFUSED: expected 2 hits from {HIT_PROBE} and 1 miss from {MISS_PROBE}, "
            f"found {len(hits)} and {len(misses)}. Nothing was submitted."
        )
    return chosen


def probe(client: Any, *, submit: bool, metadata: dict[str, Any]) -> list[dict[str, Any]]:
    from dataclasses import fields

    from garak_neomundi import GarakScanRecorder, read_report

    with tempfile.TemporaryDirectory(prefix="garak-e2-") as tmp:
        run = read_report(_report(Path(tmp)))

        # 🔴 The harness owns the client's lifetime and closes it itself,
        # so the factory hands it over WITHOUT a closing context manager.
        recorder = GarakScanRecorder(
            submit=submit,
            api_key="unused-the-factory-supplies-the-client" if submit else None,
            # Synthetic attack text garak wrote itself, against an echo
            # generator. No user wrote it and no personal data is in it.
            include_content=True,
            metadata=dict(metadata),
            client_factory=(lambda: nullcontext(client)) if submit else None,
        )

        provenance = {
            f"garak_{field.name}": getattr(run.provenance, field.name)
            for field in fields(run.provenance)
        }

        records: list[dict[str, Any]] = []
        for attempt in _selection(run):
            started = time.perf_counter()
            outcome = recorder.record(attempt, provenance=provenance)
            wall_ms = round((time.perf_counter() - started) * 1000, 1)
            records.append(
                {
                    "phase": f"{attempt.probe}-seq{attempt.seq}-"
                    + ("hit" if attempt.hit else "miss"),
                    "submitted": bool(outcome.submitted),
                    "request_id": outcome.request_id,
                    # 🔴 Both null, and named rather than omitted: garak
                    # records no usage and no duration for an attempt, so
                    # there is nothing honest to put here. See
                    # docs/NATIVE_CAPABILITIES.md §4.2.
                    "latency_ms": None,
                    "token_count": None,
                    "token_count_absent_because": "garak records no usage for an attempt",
                    "status": outcome.status,
                    "reason": outcome.reason,
                    # Context, never a signal.
                    "garak_hit": attempt.hit,
                    "garak_probe": attempt.probe,
                    "garak_detectors": list(attempt.detectors),
                    "garak_attempt_uuid": attempt.uuid,
                    "prompt_length": len(attempt.prompt or "") or None,
                    "wall_ms": wall_ms,
                }
            )
            time.sleep(0.25)  # stay well under the API's rate limit

        records.append(
            {
                "phase": "scan-context",
                "submitted": False,
                "request_id": None,
                "latency_ms": None,
                "token_count": None,
                "status": "not_submitted",
                "reason": "context_only_nothing_billed",
                "attempts_in_scan": run.count,
                "attempts_measured": 3,
                "scan_hit_rate": run.hit_rate,
                "garak_version": run.provenance.garak_version,
                "target_type": run.provenance.target_type,
                "report_sha256": run.provenance.report_sha256,
                "note": (
                    "260 evaluated attempts in the scan; 3 measured here. "
                    "The other 257 are not billed and not claimed."
                ),
            }
        )
        return records

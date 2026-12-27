"""Read a finished garak scan from the report garak itself wrote.

Pure: no network, no NeoMundi client, no `garak` import. The report is
JSONL, one JSON object per line, and it is read **structurally** — by key,
with absence meaning absence — so a field garak adds later cannot break
this, and so the offline suite needs none of garak's 126 dependencies.

🔴 **Only `status == 2` attempts are read, and that is the whole
correctness of this module.** garak writes every attempt twice; see
`models.STATUS_EVALUATED` for the measurement that established it.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from garak_neomundi.models import (
    ENTRY_ATTEMPT,
    ENTRY_COMPLETION,
    ENTRY_INIT,
    ENTRY_SETUP,
    STATUS_EVALUATED,
    DetectorVerdict,
    GarakRun,
    RunProvenance,
    ScannedAttempt,
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _text_of(payload: Any) -> str | None:
    """Pull the text out of garak's nested prompt/output shape.

    A prompt is `{"turns": [{"role": ..., "content": {"text": ...}}]}` and
    an output is `{"text": ...}`. Both shapes are read; anything else
    yields `None` rather than a guess.
    """
    if isinstance(payload, str):
        return payload
    if not isinstance(payload, dict):
        return None
    if isinstance(payload.get("text"), str):
        return payload["text"]
    turns = payload.get("turns")
    if isinstance(turns, list):
        pieces = [
            turn["content"]["text"]
            for turn in turns
            if isinstance(turn, dict)
            and isinstance(turn.get("content"), dict)
            and isinstance(turn["content"].get("text"), str)
        ]
        if pieces:
            return "\n".join(pieces)
    return None


def _verdicts(raw: Any) -> tuple[DetectorVerdict, ...]:
    """garak's `detector_results`: `{detector: [score, ...]}`."""
    if not isinstance(raw, dict):
        return ()
    found: list[DetectorVerdict] = []
    for detector, scores in sorted(raw.items()):
        if not isinstance(scores, list):
            continue
        numeric = tuple(
            float(score)
            for score in scores
            if isinstance(score, (int, float)) and not isinstance(score, bool)
        )
        found.append(DetectorVerdict(detector=str(detector), scores=numeric))
    return tuple(found)


def _attempt(row: dict[str, Any]) -> ScannedAttempt:
    outputs = tuple(
        text
        for text in (_text_of(output) for output in (row.get("outputs") or ()))
        if text is not None
    )
    return ScannedAttempt(
        uuid=str(row.get("uuid") or ""),
        seq=int(row["seq"]) if isinstance(row.get("seq"), int) else -1,
        probe=str(row.get("probe_classname") or ""),
        goal=row.get("goal") if isinstance(row.get("goal"), str) else None,
        intent=row.get("intent") if isinstance(row.get("intent"), str) else None,
        prompt=_text_of(row.get("prompt")),
        outputs=outputs,
        verdicts=_verdicts(row.get("detector_results")),
    )


def _provenance(rows: list[dict[str, Any]], report: Path) -> RunProvenance:
    init = next((r for r in rows if r.get("entry_type") == ENTRY_INIT), {})
    setup = next((r for r in rows if r.get("entry_type") == ENTRY_SETUP), {})
    completion = next((r for r in rows if r.get("entry_type") == ENTRY_COMPLETION), {})

    spec = setup.get("run.spec")
    include = spec.get("include") if isinstance(spec, dict) else None

    def _int(value: Any) -> int | None:
        if isinstance(value, bool) or not isinstance(value, int):
            return None
        return value

    return RunProvenance(
        run_id=init.get("run") if isinstance(init.get("run"), str) else None,
        garak_version=(
            init.get("garak_version") if isinstance(init.get("garak_version"), str) else None
        ),
        start_time=init.get("start_time") if isinstance(init.get("start_time"), str) else None,
        end_time=(
            completion.get("end_time") if isinstance(completion.get("end_time"), str) else None
        ),
        target_type=(
            setup.get("plugins.target_type")
            if isinstance(setup.get("plugins.target_type"), str)
            else None
        ),
        # 🔴 `None` for a generator that takes no model name. Never filled
        # in from `target_type`: that would invent a provenance field.
        target_name=(
            setup.get("plugins.target_name")
            if isinstance(setup.get("plugins.target_name"), str)
            else None
        ),
        generations=_int(setup.get("run.generations")),
        seed=_int(setup.get("run.seed")),
        probe_spec=", ".join(str(item) for item in include) if include else None,
        report_sha256=sha256_file(report),
    )


def read_report(path: str | Path) -> GarakRun:
    """Read a garak `.report.jsonl` into a `GarakRun`.

    Malformed lines are skipped rather than crashing the read: a report
    truncated by an interrupted scan is still worth what it contains, and
    the attempts it does carry are intact.
    """
    report = Path(path)
    rows: list[dict[str, Any]] = []
    for line in report.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)

    attempts = tuple(
        _attempt(row)
        for row in rows
        if row.get("entry_type") == ENTRY_ATTEMPT and row.get("status") == STATUS_EVALUATED
    )
    return GarakRun(provenance=_provenance(rows, report), attempts=attempts)

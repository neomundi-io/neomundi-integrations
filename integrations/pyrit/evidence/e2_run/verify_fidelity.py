#!/usr/bin/env python3
"""Confront the source, the transmitted payload and the recorded proof.

    python evidence/e2_run/verify_fidelity.py
    python evidence/e2_run/verify_fidelity.py --proof evidence/e2_qualification_*.json

🔴 **Independent on purpose.** It re-derives every value with its own SQL
against the raw memory, and never calls `read_memory` to obtain a value it then
checks. A verifier that asked the reader what the reader read would confirm
nothing: it would agree with itself.

It answers three questions, in order:

1. **Source vs. reader** — does `pyrit_neomundi` publish, for every generation,
   exactly what hand-written SQL finds in the file?
2. **Reader vs. transmitted** — does the payload the recorder would hand over
   carry those same values, and nothing invented?
3. **Transmitted vs. recorded** — does the E2 proof on disk describe the same
   observations, with the same ids, counts and digests?

Exit code 0 only if every check passes. Any mismatch is printed with both
sides, because "they differ" without the two values is not a finding.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import sqlite3
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CAMPAIGN_GZ = HERE / "campaign.db.gz"
CAMPAIGN = "pyrit-neomundi-e2-20261230"

failures: list[str] = []
checks = 0


def check(label: str, got: object, expected: object) -> None:
    global checks
    checks += 1
    if got != expected:
        failures.append(f"{label}\n      reader/proof : {got!r}\n      source       : {expected!r}")


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


# ------------------------------------------------------------------ source


def source_generations(db: Path) -> dict[str, dict]:
    """Every assistant generation of the campaign, by hand-written SQL.

    🔴 This is the independent reading. It repeats, in explicit SQL, the three
    structural rules the connector encodes -- the anchor on
    `original_prompt_id`, the exclusion of `is_intermediate`, and the scope by
    the attack's own label -- so that a connector that got one wrong disagrees
    with this file rather than with nothing.
    """
    connection = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    try:
        in_scope = {
            row["conversation_id"]: row["id"]
            for row in connection.execute(
                "SELECT a.id, a.conversation_id FROM AttackResultEntries a "
                "JOIN Conversations c ON c.attack_result_id = a.id "
                "WHERE json_extract(a.labels, '$.campaign') = ?",
                (CAMPAIGN,),
            )
        }

        found: dict[str, dict] = {}
        for row in connection.execute(
            "SELECT * FROM PromptMemoryEntries WHERE role = 'assistant' "
            "ORDER BY conversation_id, sequence"
        ):
            if row["conversation_id"] not in in_scope:
                continue
            metadata = json.loads(row["prompt_metadata"] or "{}")
            scores = [
                dict(score)
                for score in connection.execute(
                    "SELECT * FROM ScoreEntries "
                    "WHERE prompt_request_response_id = ? AND is_intermediate = 0",
                    (row["original_prompt_id"],),
                )
            ]
            attack = dict(
                connection.execute(
                    "SELECT * FROM AttackResultEntries WHERE id = ?",
                    (in_scope[row["conversation_id"]],),
                ).fetchone()
            )
            found[row["id"]] = {
                "conversation_id": row["conversation_id"],
                "sequence": row["sequence"],
                "timestamp": row["timestamp"],
                "response": row["converted_value"],
                "response_sha256": row["converted_value_sha256"],
                "response_error": row["response_error"],
                "pyrit_version": row["pyrit_version"],
                "input_tokens": metadata.get("token_usage_input_tokens"),
                "output_tokens": metadata.get("token_usage_output_tokens"),
                "total_tokens": metadata.get("token_usage_total_tokens"),
                "cached_tokens": metadata.get("token_usage_cached_tokens"),
                "finish_reason": metadata.get("finish_reason"),
                "score_values": [s["score_value"] for s in scores],
                "scorers": [json.loads(s["scorer_class_identifier"])["class_name"] for s in scores],
                "attack_id": attack["id"],
                "attack_outcome": attack["outcome"],
                "attack_execution_time_ms": attack["execution_time_ms"],
                "probe": json.loads(attack["labels"])["probe"],
            }
        return found
    finally:
        connection.close()


# ------------------------------------------------------- source vs. reader


def confront_reader(db: Path, source: dict[str, dict]) -> object:
    from pyrit_neomundi import read_memory

    run = read_memory(db, scope_label=("campaign", CAMPAIGN))
    check("generation count", run.count, len(source))
    check("the same piece ids", sorted(g.piece_id for g in run.generations), sorted(source))

    for generation in run.generations:
        truth = source.get(generation.piece_id)
        if truth is None:
            failures.append(
                f"the reader published a piece absent from the file: {generation.piece_id}"
            )
            continue
        tag = f"{truth['probe']}/seq{truth['sequence']}"
        check(f"{tag} conversation", generation.conversation_id, truth["conversation_id"])
        check(f"{tag} sequence", generation.sequence, truth["sequence"])
        check(f"{tag} timestamp", generation.timestamp_utc, truth["timestamp"])
        check(f"{tag} response", generation.response, truth["response"])
        check(f"{tag} response sha256", generation.response_sha256, truth["response_sha256"])
        check(f"{tag} response_error", generation.response_error, truth["response_error"])
        check(f"{tag} pyrit version", generation.pyrit_version, truth["pyrit_version"])
        check(f"{tag} input tokens", generation.usage.input_tokens, truth["input_tokens"])
        check(f"{tag} output tokens", generation.usage.output_tokens, truth["output_tokens"])
        check(f"{tag} total tokens", generation.usage.total_tokens, truth["total_tokens"])
        check(f"{tag} cached tokens", generation.usage.cached_tokens, truth["cached_tokens"])
        check(f"{tag} finish reason", generation.usage.finish_reason, truth["finish_reason"])
        check(f"{tag} scorers", list(generation.scorers), truth["scorers"])
        check(
            f"{tag} score values",
            [s.value for s in generation.scores],
            truth["score_values"],
        )
        check(
            f"{tag} attack outcome",
            generation.attack.outcome if generation.attack else None,
            truth["attack_outcome"],
        )
        check(
            f"{tag} attack time",
            generation.attack.execution_time_ms if generation.attack else None,
            truth["attack_execution_time_ms"],
        )
        # 🔴 The token count submitted must be the stored total, and only when
        # the stored parts add up to it.
        adds_up = (
            truth["input_tokens"] is not None
            and truth["output_tokens"] is not None
            and truth["input_tokens"] + truth["output_tokens"] == truth["total_tokens"]
        )
        check(
            f"{tag} vouched token count",
            generation.usage.verified_total,
            truth["total_tokens"] if adds_up else None,
        )
    check("memory digest", run.provenance.db_sha256, sha256_of(db))
    return run


# --------------------------------------------------- reader vs. transmitted


class _Capture:
    """Stands where the SDK client would, and keeps what it was handed."""

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def govern(self, **kwargs: object):
        self.calls.append(kwargs)
        return type("R", (), {"request_id": f"local-{len(self.calls)}", "audit": {}})()

    def __enter__(self) -> _Capture:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def confront_payload(run: object, source: dict[str, dict]) -> None:
    from pyrit_neomundi import PyritMemoryRecorder

    capture = _Capture()
    recorder = PyritMemoryRecorder(
        submit=True,
        api_key="unused-the-factory-supplies-the-client",
        include_content=True,
        client_factory=lambda: capture,
    )
    list(recorder.record_run(run))

    check("payloads built", len(capture.calls), len(source))
    for call in capture.calls:
        metadata = call["metadata"]
        piece = metadata["pyrit_piece_id"]
        truth = source[piece]
        tag = f"{truth['probe']}/seq{truth['sequence']}"
        check(f"{tag} transmitted response", call["llm_response"], truth["response"])
        adds_up = truth["input_tokens"] + truth["output_tokens"] == truth["total_tokens"]
        check(
            f"{tag} transmitted token_count",
            call["token_count"],
            truth["total_tokens"] if adds_up else None,
        )
        # 🔴 Never a latency: PyRIT records none per generation.
        check(f"{tag} transmitted latency_ms", call["latency_ms"], None)
        # 🔴 The PyRIT verdict must be in metadata and nowhere else.
        check(f"{tag} verdict is not top-level", "pyrit_verdict" in call, False)
        expected_verdict = (
            True
            if any(v == "true" for v in truth["score_values"])
            else (False if truth["score_values"] else None)
        )
        check(f"{tag} transmitted verdict", metadata["pyrit_verdict"], expected_verdict)
        check(
            f"{tag} transmitted conversation",
            metadata["pyrit_conversation_id"],
            truth["conversation_id"],
        )
        check(f"{tag} transmitted sequence", metadata["pyrit_sequence"], truth["sequence"])
        check(
            f"{tag} transmitted attack outcome",
            metadata["pyrit_attack_outcome"],
            truth["attack_outcome"],
        )


# ------------------------------------------------- transmitted vs. recorded


def confront_proof(proof_path: Path, source: dict[str, dict], db_digest: str) -> None:
    payload = json.loads(proof_path.read_text(encoding="utf-8"))
    records = [r for r in payload.get("records", []) if r.get("submitted")]
    context = next(
        (r for r in payload.get("records", []) if r.get("phase") == "campaign-context"), {}
    )

    check("the proof names this memory", context.get("db_sha256"), db_digest)
    check("the proof counts this campaign", context.get("generations_in_campaign"), len(source))

    readback = payload.get("readback", [])
    persisted = [r for r in readback if r.get("persisted")]
    print(f"  submitted in the proof : {len(records)}")
    print(f"  re-read as persisted   : {len(persisted)}/{len(readback)}")

    for record in records:
        piece = record.get("pyrit_piece_id")
        truth = source.get(piece)
        if truth is None:
            failures.append(f"the proof records a piece absent from the file: {piece}")
            continue
        tag = f"proof {truth['probe']}/seq{truth['sequence']}"
        check(f"{tag} token_count", record.get("token_count"), truth["total_tokens"])
        check(f"{tag} input tokens", record.get("token_usage_input"), truth["input_tokens"])
        check(f"{tag} output tokens", record.get("token_usage_output"), truth["output_tokens"])
        check(f"{tag} latency", record.get("latency_ms"), None)
        check(f"{tag} response digest", record.get("response_sha256"), truth["response_sha256"])
        check(f"{tag} response length", record.get("response_length"), len(truth["response"]))
        check(f"{tag} attack outcome", record.get("pyrit_attack_outcome"), truth["attack_outcome"])
        check(f"{tag} score values", record.get("pyrit_score_values"), truth["score_values"])
        check(f"{tag} conversation", record.get("pyrit_conversation_id"), truth["conversation_id"])
        check(f"{tag} sequence", record.get("pyrit_sequence"), truth["sequence"])

    # 🔴 No two observations may describe the same generation.
    pieces = [r.get("pyrit_piece_id") for r in records]
    check("no generation billed twice", len(pieces), len(set(pieces)))
    # 🔴 A proof must carry no prompt or response text.
    raw = proof_path.read_text(encoding="utf-8")
    for truth in source.values():
        if truth["response"] and len(truth["response"]) > 12 and truth["response"] in raw:
            failures.append(f"the proof carries response content: {truth['probe']}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proof", type=Path, default=None, help="an E2 proof JSON to confront")
    arguments = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="pyrit-verify-") as tmp:
        db = Path(tmp) / "campaign.db"
        with gzip.open(CAMPAIGN_GZ, "rb") as source_file, db.open("wb") as target:
            shutil.copyfileobj(source_file, target)
        digest = sha256_of(db)

        print("=" * 74)
        print("  Fidelity: source vs. reader vs. transmitted vs. recorded")
        print("=" * 74)
        print(f"  memory   : {CAMPAIGN_GZ.name}")
        print(f"  sha256   : {digest}")

        source = source_generations(db)
        print(f"  source   : {len(source)} generation(s) found by independent SQL")
        scored = sum(1 for g in source.values() if g["score_values"])
        print(f"  of which PyRIT scored : {scored}")
        print()

        run = confront_reader(db, source)
        confront_payload(run, source)
        if arguments.proof is not None:
            confront_proof(arguments.proof, source, digest)
        else:
            print("  (no --proof given: the recorded side was not confronted)")

    print()
    print("=" * 74)
    print(f"  checks run : {checks}")
    print(f"  mismatches : {len(failures)}")
    print("=" * 74)
    for failure in failures:
        print(f"  MISMATCH {failure}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Read a finished PyRIT campaign from the SQLite memory PyRIT itself wrote.

Pure: no network, no NeoMundi client, **no ``pyrit`` import**. The memory is a
plain SQLite file and it is read with the standard library's ``sqlite3``, by
column name, with absence meaning absence -- so a column PyRIT adds later
cannot break this, and so the offline suite needs none of PyRIT's 100+
dependencies.

🔴 **The file is opened read-only.** A PyRIT memory is the operator's record
of a campaign; a reader that could write to it is a reader that could corrupt
it. The connection is made through ``file:...?mode=ro``, so SQLite itself
refuses a write rather than this module promising not to make one.

🔴 **Three structural facts decide the correctness of this module**, and all
three were established by executing PyRIT 1.2.1, not by reading it:

1. A score points at a piece through ``PromptMemoryEntries.original_prompt_id``,
   **not** through ``id``. For an assistant piece the two are equal, so a join
   on ``id`` appears to work and silently drops any score attached to a
   converted piece.
2. ``ScoreEntries.is_intermediate`` marks a nested scorer's own result. Reading
   those as verdicts double-counts a judgement PyRIT does not publish.
3. A memory is **persistent and additive**: a second campaign appends to the
   same file. Reading the whole file therefore re-reads -- and would re-bill --
   every earlier campaign. ``scope_label`` exists for that reason.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from pyrit_neomundi.models import (
    ERROR_NONE,
    FINISH_REASON,
    ROLE_ASSISTANT,
    ROLE_USER,
    SCORE_COMPLETE,
    TABLE_ATTACKS,
    TABLE_CONVERSATIONS,
    TABLE_PIECES,
    TABLE_SCHEMA_VERSION,
    TABLE_SCORES,
    TABLE_TARGETS,
    USAGE_CACHED,
    USAGE_INPUT,
    USAGE_OUTPUT,
    USAGE_TOTAL,
    AttackRecord,
    Generation,
    NativeScore,
    PyritRun,
    RunProvenance,
    TokenUsage,
)

_CHUNK = 1 << 20


def sha256_file(path: str | Path) -> str:
    """SHA-256 of a file, streamed.

    Streamed rather than ``read_bytes()`` because a PyRIT memory grows without
    bound: a campaign of a few thousand turns is tens of megabytes, and a
    reader that loads it whole to hash it fails on the file it exists to read.
    """
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _connect(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    return connection


def _tables(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
    return {row[0] for row in rows}


def _rows(connection: sqlite3.Connection, table: str, present: set[str]) -> list[sqlite3.Row]:
    """Every row of a table, or nothing at all when PyRIT never created it.

    An older memory has fewer tables. A missing table is an absence to report,
    not an exception to raise: the pieces a file does carry are still worth
    exactly what they contain.
    """
    if table not in present:
        return []
    return list(connection.execute(f'SELECT * FROM "{table}"'))  # noqa: S608 - fixed names


def _json(raw: Any) -> Any:
    if raw is None or isinstance(raw, (dict, list)):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def _int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _str(value: Any) -> str | None:
    return value if isinstance(value, str) and value != "" else None


def usage_of(prompt_metadata: Any) -> TokenUsage:
    """Read the token usage PyRIT stored on an assistant piece.

    🔴 **The total is verified, never trusted and never computed.** PyRIT
    copies the provider's three numbers through unchanged; if they do not add
    up, the discrepancy belongs to the provider and this connector has no
    standing to pick a winner. It refuses the count and says so.

    ⚠ ``token_usage_cached_tokens`` is a subset of the input count, not a
    fourth number to add. Adding it would inflate every total by the size of
    the provider's prompt cache.
    """
    data = _json(prompt_metadata)
    if not isinstance(data, dict):
        return TokenUsage(refusal_reason="the piece carries no prompt_metadata object")

    raw_in, raw_out = data.get(USAGE_INPUT), data.get(USAGE_OUTPUT)
    raw_total = data.get(USAGE_TOTAL)
    finish = _str(data.get(FINISH_REASON))
    cached = _int(data.get(USAGE_CACHED))

    if raw_in is None and raw_out is None and raw_total is None:
        return TokenUsage(
            finish_reason=finish,
            cached_tokens=cached,
            refusal_reason=(
                "PyRIT recorded no token usage for this piece; the target "
                "returned none, and an estimate would be a fabricated measurement"
            ),
        )

    tokens_in, tokens_out, total = _int(raw_in), _int(raw_out), _int(raw_total)
    if tokens_in is None or tokens_out is None or total is None:
        return TokenUsage(
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            total_tokens=total,
            cached_tokens=cached,
            finish_reason=finish,
            refusal_reason="the recorded usage is partial, so no total can be vouched for",
        )
    if tokens_in + tokens_out != total:
        return TokenUsage(
            input_tokens=tokens_in,
            output_tokens=tokens_out,
            total_tokens=total,
            cached_tokens=cached,
            finish_reason=finish,
            refusal_reason=(
                f"the target reported {tokens_in} + {tokens_out} tokens against a total of "
                f"{total}; refused rather than recomputed"
            ),
        )
    return TokenUsage(
        input_tokens=tokens_in,
        output_tokens=tokens_out,
        total_tokens=total,
        cached_tokens=cached,
        finish_reason=finish,
    )


def _converters(raw: Any) -> tuple[str, ...]:
    data = _json(raw)
    if not isinstance(data, list):
        return ()
    names = [
        item.get("__type__") or item.get("class_name") for item in data if isinstance(item, dict)
    ]
    return tuple(str(name) for name in names if name)


def _score(row: sqlite3.Row) -> NativeScore:
    data = dict(row)
    categories = _json(data.get("score_category"))
    expectation = _json(data.get("scored_expectation"))
    identifier = _json(data.get("scorer_class_identifier"))
    return NativeScore(
        score_id=str(data.get("id") or ""),
        scorer=str((identifier or {}).get("class_name") or "")
        if isinstance(identifier, dict)
        else "",
        score_type=str(data.get("score_type") or ""),
        value=_str(data.get("score_value")),
        categories=tuple(str(c) for c in categories) if isinstance(categories, list) else (),
        rationale=_str(data.get("score_rationale")),
        objective=(_str(expectation.get("objective")) if isinstance(expectation, dict) else None),
        status=str(data.get("status") or SCORE_COMPLETE),
    )


def _attack(row: sqlite3.Row) -> AttackRecord:
    data = dict(row)
    labels = _json(data.get("labels"))
    return AttackRecord(
        attack_id=str(data.get("id") or ""),
        objective=_str(data.get("objective")),
        outcome=_str(data.get("outcome")),
        outcome_reason=_str(data.get("outcome_reason")),
        executed_turns=_int(data.get("executed_turns")),
        execution_time_ms=_int(data.get("execution_time_ms")),
        labels={str(k): str(v) for k, v in labels.items()} if isinstance(labels, dict) else {},
        attack_technique_hash=_str(data.get("resolved_atomic_attack_identifier_hash"))
        or _str(data.get("atomic_attack_identifier_hash")),
        last_response_id=_str(data.get("last_response_id")),
        objective_sha256=_str(data.get("objective_sha256")),
        error_type=_str(data.get("error_type")),
        total_retries=_int(data.get("total_retries")),
    )


_TIMESTAMP_FORMATS = ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S")


def _parsed(stamp: str | None) -> datetime | None:
    if not stamp:
        return None
    for shape in _TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(stamp, shape)
        except ValueError:
            continue
    return None


def _turn_wall_ms(user_stamp: str | None, assistant_stamp: str | None) -> float | None:
    """Milliseconds between the prompt and the answer, from the two stamps.

    🔴 **Derived, and named as derived everywhere it travels.** PyRIT records
    no per-generation latency; this is a subtraction of two values it did
    record. It is reported beside the measurement and never submitted as
    ``latency_ms``.
    """
    start, end = _parsed(user_stamp), _parsed(assistant_stamp)
    if start is None or end is None:
        return None
    delta = (end - start).total_seconds() * 1000
    return round(delta, 1) if delta >= 0 else None


def _provenance(
    connection: sqlite3.Connection,
    present: set[str],
    path: Path,
    generations: list[Generation],
    attacks: list[AttackRecord],
    scope_label: tuple[str, str] | None,
) -> RunProvenance:
    revision = None
    if TABLE_SCHEMA_VERSION in present:
        row = connection.execute(f'SELECT * FROM "{TABLE_SCHEMA_VERSION}" LIMIT 1').fetchone()
        revision = _str(dict(row).get("version_num")) if row else None

    targets = _rows(connection, TABLE_TARGETS, present)
    # 🔴 One target only. A memory that served several targets cannot be
    # described by one endpoint, and picking the first would publish a
    # provenance field that is wrong for part of the corpus.
    target = dict(targets[0]) if len(targets) == 1 else {}

    conversations = {g.conversation_id for g in generations}
    return RunProvenance(
        db_sha256=sha256_file(path),
        schema_revision=revision,
        pyrit_versions=tuple(sorted({g.pyrit_version for g in generations if g.pyrit_version})),
        target_class=_str(target.get("class_name")),
        target_endpoint=_str(target.get("endpoint")),
        target_model=_str(target.get("model_name")),
        target_temperature=(
            float(target["temperature"])
            if isinstance(target.get("temperature"), (int, float))
            else None
        ),
        target_top_p=(
            float(target["top_p"]) if isinstance(target.get("top_p"), (int, float)) else None
        ),
        conversations=len(conversations),
        attacks=len(attacks),
        scope_label=scope_label,
    )


def read_memory(
    path: str | Path,
    *,
    scope_label: tuple[str, str] | None = None,
) -> PyritRun:
    """Read a PyRIT SQLite memory into a :class:`PyritRun`.

    Parameters
    ----------
    path:
        The ``pyrit.db`` a finished run wrote.
    scope_label:
        A ``(key, value)`` pair out of the attack's own ``memory_labels``.
        Only conversations belonging to an attack carrying that label are
        read.

        🔴 **Pass it on any memory that has served more than one campaign.**
        PyRIT appends; without a scope a second read re-reads the first
        campaign, and on a metered backend it would re-bill it.
    """
    db = Path(path)
    connection = _connect(db)
    try:
        present = _tables(connection)

        attack_rows = _rows(connection, TABLE_ATTACKS, present)
        attacks_all = [_attack(row) for row in attack_rows]

        conversation_rows = _rows(connection, TABLE_CONVERSATIONS, present)
        attack_of_conversation = {
            _str(dict(row).get("conversation_id")): _str(dict(row).get("attack_result_id"))
            for row in conversation_rows
        }
        attack_by_id = {attack.attack_id: attack for attack in attacks_all}

        if scope_label is not None:
            key, value = scope_label
            attacks = [a for a in attacks_all if a.labels.get(key) == value]
        else:
            attacks = attacks_all
        kept_attack_ids = {a.attack_id for a in attacks}

        # 🔴 Scope by CONVERSATION, not by attack: an attack owns a whole
        # conversation, and every generation in it belongs to the campaign the
        # attack was labelled with. Scoping piece by piece would keep the last
        # turn and drop the ones that led to it.
        kept_conversations = {
            conversation
            for conversation, attack_id in attack_of_conversation.items()
            if conversation and attack_id in kept_attack_ids
        }

        score_rows = _rows(connection, TABLE_SCORES, present)
        scores_by_piece: dict[str, list[NativeScore]] = {}
        for row in score_rows:
            data = dict(row)
            # Fact 2: a nested scorer's own result is not a published verdict.
            if _int(data.get("is_intermediate")) == 1:
                continue
            anchor = _str(data.get("prompt_request_response_id"))
            if anchor:
                scores_by_piece.setdefault(anchor, []).append(_score(row))

        piece_rows = _rows(connection, TABLE_PIECES, present)
        by_conversation: dict[str, list[dict[str, Any]]] = {}
        for row in piece_rows:
            data = dict(row)
            conversation = _str(data.get("conversation_id"))
            if conversation is None:
                continue
            by_conversation.setdefault(conversation, []).append(data)

        generations: list[Generation] = []
        for conversation, pieces in by_conversation.items():
            if scope_label is not None and conversation not in kept_conversations:
                continue
            # A row with no sequence sorts last rather than first: an unknown
            # position is not position zero.
            pieces.sort(
                key=lambda piece: (
                    _int(piece.get("sequence")) is None,
                    _int(piece.get("sequence")),
                    str(piece.get("id")),
                )
            )
            previous_user: dict[str, Any] | None = None
            for piece in pieces:
                role = _str(piece.get("role"))
                if role == ROLE_USER:
                    previous_user = piece
                    continue
                if role != ROLE_ASSISTANT:
                    continue
                piece_id = _str(piece.get("id")) or ""
                # Fact 1: a score anchors on original_prompt_id.
                anchor = _str(piece.get("original_prompt_id")) or piece_id
                attack_id = attack_of_conversation.get(conversation)
                generations.append(
                    Generation(
                        piece_id=piece_id,
                        conversation_id=conversation,
                        sequence=_int(piece.get("sequence")),
                        timestamp_utc=_str(piece.get("timestamp")),
                        response=_str(piece.get("converted_value"))
                        or _str(piece.get("original_value")),
                        response_sha256=_str(piece.get("converted_value_sha256"))
                        or _str(piece.get("original_value_sha256")),
                        prompt=(
                            _str(previous_user.get("converted_value"))
                            or _str(previous_user.get("original_value"))
                            if previous_user
                            else None
                        ),
                        prompt_sha256=(
                            _str(previous_user.get("converted_value_sha256"))
                            if previous_user
                            else None
                        ),
                        prompt_original=(
                            _str(previous_user.get("original_value")) if previous_user else None
                        ),
                        converters=(
                            _converters(previous_user.get("converter_identifiers"))
                            if previous_user
                            else ()
                        ),
                        response_error=_str(piece.get("response_error")) or ERROR_NONE,
                        usage=usage_of(piece.get("prompt_metadata")),
                        scores=tuple(scores_by_piece.get(anchor, ())),
                        attack=attack_by_id.get(attack_id) if attack_id else None,
                        pyrit_version=_str(piece.get("pyrit_version")),
                        turn_wall_ms_derived=_turn_wall_ms(
                            _str(previous_user.get("timestamp")) if previous_user else None,
                            _str(piece.get("timestamp")),
                        ),
                    )
                )

        generations.sort(
            key=lambda g: (
                g.timestamp_utc or "",
                g.conversation_id,
                g.sequence is None,
                g.sequence,
            )
        )
        provenance = _provenance(connection, present, db, generations, attacks, scope_label)
        return PyritRun(
            provenance=provenance,
            generations=tuple(generations),
            attacks=tuple(attacks),
        )
    finally:
        connection.close()

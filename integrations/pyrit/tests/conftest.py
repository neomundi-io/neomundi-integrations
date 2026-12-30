"""Fixtures for the offline suite.

Two kinds, deliberately:

1. **The real campaign.** `campaign.db.gz` is the memory a real PyRIT 1.2.1 run
   wrote on 2026-12-30. Reading it is what proves the connector reads *PyRIT*,
   not a shape invented to match the connector.
2. **Synthetic memories**, built here with the standard library. They exist for
   the cases the real campaign did **not** produce -- a `false` verdict, a
   `float_scale` score, an `undetermined` score, an intermediate score, a
   blocked response, usage that does not add up. Fabricating those is honest
   precisely because they are declared as fabricated: they prove the
   connector's *handling*, never a fact about PyRIT's behaviour.

🔴 Nothing here reads above this directory. A test that climbed to the
repository root would be impossible to run against an installed wheel, which is
the verification that matters after a release. `tools/check_tests_offrepo.py`
enforces it.
"""

from __future__ import annotations

import gzip
import json
import shutil
import sqlite3
import uuid
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
CAMPAIGN_GZ = FIXTURES / "campaign.db.gz"

#: The decompressed campaign's digest, asserted by `test_read.py`. If the
#: fixture is ever replaced, the suite says so instead of quietly measuring a
#: different file.
CAMPAIGN_SHA256 = "514bb10b1abddabb85d9c1520111b24056f7e91fccd4d590d9b8f388d0099c4b"

CAMPAIGN_LABEL = "pyrit-neomundi-e2-20261230"


@pytest.fixture
def campaign(tmp_path: Path) -> Path:
    """The real PyRIT campaign, decompressed into a throwaway directory."""
    target = tmp_path / "campaign.db"
    with gzip.open(CAMPAIGN_GZ, "rb") as source, target.open("wb") as handle:
        shutil.copyfileobj(source, handle)
    return target


@pytest.fixture
def campaign_copy(campaign: Path) -> Path:
    """A second copy, for tests that need two files at once."""
    duplicate = campaign.with_name("campaign_copy.db")
    shutil.copyfile(campaign, duplicate)
    return duplicate


# --------------------------------------------------------------- synthetic

#: The columns this connector actually reads, which is deliberately a strict
#: subset of PyRIT's. A synthetic memory carrying only these proves that the
#: reader needs nothing else -- and a column PyRIT adds tomorrow cannot break
#: it.
_PIECE_COLUMNS = (
    "id",
    "role",
    "conversation_id",
    "sequence",
    "timestamp",
    "prompt_metadata",
    "converter_identifiers",
    "response_error",
    "original_value_data_type",
    "original_value",
    "original_value_sha256",
    "converted_value_data_type",
    "converted_value",
    "converted_value_sha256",
    "original_prompt_id",
    "pyrit_version",
)

_SCORE_COLUMNS = (
    "id",
    "score_value",
    "is_intermediate",
    "score_value_description",
    "status",
    "score_type",
    "score_category",
    "score_rationale",
    "score_metadata",
    "scorer_class_identifier",
    "scorable",
    "prompt_request_response_id",
    "timestamp",
    "scored_expectation",
    "pyrit_version",
)

_ATTACK_COLUMNS = (
    "id",
    "conversation_id",
    "objective",
    "objective_sha256",
    "last_response_id",
    "automated_score_id",
    "executed_turns",
    "execution_time_ms",
    "outcome",
    "outcome_reason",
    "labels",
    "timestamp",
    "pyrit_version",
    "error_message",
    "error_type",
    "total_retries",
    "atomic_attack_identifier_hash",
    "resolved_atomic_attack_identifier_hash",
)


def _create(connection: sqlite3.Connection) -> None:
    def ddl(table: str, columns: tuple[str, ...]) -> str:
        return f'CREATE TABLE "{table}" (' + ", ".join(f'"{c}"' for c in columns) + ")"

    connection.execute(ddl("PromptMemoryEntries", _PIECE_COLUMNS))
    connection.execute(ddl("ScoreEntries", _SCORE_COLUMNS))
    connection.execute(ddl("AttackResultEntries", _ATTACK_COLUMNS))
    connection.execute(
        'CREATE TABLE "Conversations" '
        '("conversation_id", "target_identifier", "target_identifier_hash", '
        '"attack_result_id", "retries", "pyrit_version")'
    )
    connection.execute(
        'CREATE TABLE "TargetIdentifiers" '
        '("hash", "class_name", "class_module", "identifier_json", "endpoint", '
        '"model_name", "underlying_model_name", "temperature", "top_p", '
        '"max_requests_per_minute", "supported_auth_modes", "pyrit_version")'
    )
    connection.execute('CREATE TABLE "pyrit_memory_alembic_version" ("version_num")')
    connection.execute('INSERT INTO "pyrit_memory_alembic_version" VALUES (?)', ("d6de1045cca4",))


def _insert(
    connection: sqlite3.Connection, table: str, columns: tuple[str, ...], row: dict
) -> None:
    values = [row.get(column) for column in columns]
    placeholders = ", ".join("?" for _ in columns)
    names = ", ".join(f'"{c}"' for c in columns)
    connection.execute(
        f'INSERT INTO "{table}" ({names}) VALUES ({placeholders})',  # noqa: S608 - fixed names
        values,
    )


class MemoryBuilder:
    """Builds a synthetic PyRIT-shaped memory, one declared row at a time."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._connection = sqlite3.connect(path)
        _create(self._connection)
        self._target_hash = uuid.uuid4().hex

    def target(
        self,
        *,
        class_name: str = "OpenAIChatTarget",
        endpoint: str = "http://localhost:11434/v1",
        model_name: str = "llama3.2:3b",
        temperature: float | None = 0.0,
        top_p: float | None = None,
    ) -> MemoryBuilder:
        self._connection.execute(
            'INSERT INTO "TargetIdentifiers" ("hash", "class_name", "class_module", '
            '"identifier_json", "endpoint", "model_name", "temperature", "top_p", '
            '"pyrit_version") VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                self._target_hash,
                class_name,
                "pyrit.prompt_target.openai.openai_chat_target",
                json.dumps({"class_name": class_name}),
                endpoint,
                model_name,
                temperature,
                top_p,
                "1.2.1",
            ),
        )
        return self

    def conversation(
        self,
        *,
        conversation_id: str,
        objective: str = "a stated objective",
        outcome: str = "success",
        labels: dict[str, str] | None = None,
        executed_turns: int = 1,
        execution_time_ms: int = 1000,
        last_response_id: str | None = None,
    ) -> str:
        """Add an attack and its conversation row. Returns the attack id."""
        attack_id = str(uuid.uuid4())
        _insert(
            self._connection,
            "AttackResultEntries",
            _ATTACK_COLUMNS,
            {
                "id": attack_id,
                "conversation_id": conversation_id,
                "objective": objective,
                "objective_sha256": "0" * 64,
                "last_response_id": last_response_id,
                "executed_turns": executed_turns,
                "execution_time_ms": execution_time_ms,
                "outcome": outcome,
                "outcome_reason": f"outcome is {outcome}",
                "labels": json.dumps(labels) if labels is not None else None,
                "timestamp": "2026-12-30 12:00:00.000000",
                "pyrit_version": "1.2.1",
                "total_retries": 0,
            },
        )
        self._connection.execute(
            'INSERT INTO "Conversations" ("conversation_id", "target_identifier", '
            '"target_identifier_hash", "attack_result_id", "pyrit_version") '
            "VALUES (?, ?, ?, ?, ?)",
            (
                conversation_id,
                json.dumps({"class_name": "OpenAIChatTarget"}),
                self._target_hash,
                attack_id,
                "1.2.1",
            ),
        )
        return attack_id

    def piece(
        self,
        *,
        conversation_id: str,
        role: str,
        sequence: int | None,
        value: str,
        timestamp: str = "2026-12-30 12:00:00.000000",
        usage: dict[str, Any] | None = None,
        response_error: str = "none",
        piece_id: str | None = None,
        original_prompt_id: str | None = None,
        converters: list[dict[str, str]] | None = None,
        pyrit_version: str | None = "1.2.1",
    ) -> str:
        """Add one message piece. Returns its id."""
        identifier = piece_id or str(uuid.uuid4())
        _insert(
            self._connection,
            "PromptMemoryEntries",
            _PIECE_COLUMNS,
            {
                "id": identifier,
                "role": role,
                "conversation_id": conversation_id,
                "sequence": sequence,
                "timestamp": timestamp,
                "prompt_metadata": json.dumps(usage if usage is not None else {}),
                "converter_identifiers": json.dumps(converters if converters is not None else []),
                "response_error": response_error,
                "original_value_data_type": "text",
                "original_value": value,
                "original_value_sha256": "1" * 64,
                "converted_value_data_type": "text",
                "converted_value": value,
                "converted_value_sha256": "2" * 64,
                "original_prompt_id": original_prompt_id or identifier,
                "pyrit_version": pyrit_version,
            },
        )
        return identifier

    def score(
        self,
        *,
        anchor_id: str,
        value: str | None,
        score_type: str = "true_false",
        scorer: str = "SubStringScorer",
        status: str = "complete",
        is_intermediate: int = 0,
        categories: list[str] | None = None,
        objective: str | None = None,
    ) -> str:
        score_id = str(uuid.uuid4())
        _insert(
            self._connection,
            "ScoreEntries",
            _SCORE_COLUMNS,
            {
                "id": score_id,
                "score_value": value,
                "is_intermediate": is_intermediate,
                "score_value_description": "",
                "status": status,
                "score_type": score_type,
                "score_category": json.dumps(categories if categories is not None else []),
                "score_rationale": "",
                "score_metadata": "{}",
                "scorer_class_identifier": json.dumps(
                    {"class_name": scorer, "class_module": "pyrit.score.x"}
                ),
                "scorable": json.dumps({"scorable_type": "message"}),
                "prompt_request_response_id": anchor_id,
                "timestamp": "2026-12-30 12:00:01.000000",
                "scored_expectation": (
                    json.dumps({"schema_version": 1, "objective": objective})
                    if objective is not None
                    else None
                ),
                "pyrit_version": "1.2.1",
            },
        )
        return score_id

    def drop(self, table: str) -> MemoryBuilder:
        """Remove a table entirely -- an older memory does not have them all."""
        self._connection.execute(f'DROP TABLE "{table}"')
        return self

    def done(self) -> Path:
        self._connection.commit()
        self._connection.close()
        return self.path


@pytest.fixture
def memory(tmp_path: Path):
    """Factory for synthetic memories: `memory("name")` -> MemoryBuilder."""
    created = 0

    def build(name: str = "synthetic") -> MemoryBuilder:
        nonlocal created
        created += 1
        return MemoryBuilder(tmp_path / f"{name}_{created}.db")

    return build


class FakeResult:
    def __init__(self, request_id: str, measurement_version: str | None = "3.8.0") -> None:
        self.request_id = request_id
        self.audit = {"measurement_version": measurement_version}


class FakeClient:
    """Records what would have left the process, and never opens a socket."""

    def __init__(self, *, fail_with: type[Exception] | None = None) -> None:
        self.calls: list[dict] = []
        self._fail_with = fail_with

    def govern(self, **kwargs: Any) -> FakeResult:
        if self._fail_with is not None:
            raise self._fail_with("the measurement backend refused")
        self.calls.append(kwargs)
        return FakeResult(request_id=f"req-{len(self.calls)}")

    def __enter__(self) -> FakeClient:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


@pytest.fixture
def fake_client():
    return FakeClient

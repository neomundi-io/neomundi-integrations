"""What this connector reads out of a PyRIT memory, and what it reports back.

🔴 **The distinction this module exists to hold.** Microsoft PyRIT is a
*risk identification framework*: it drives attacks against a target and its
scorers judge the answers against a stated objective. A NeoMundi measurement
is a *behavioural observation* of the generation that came back. The two are
different judgements about different questions, and folding one into the
other would destroy the only thing a second opinion is worth.

So a PyRIT score travels beside a measurement, never inside it, and a
disagreement between them is a finding rather than an error -- in either
direction. PyRIT is not presumed wrong when the two differ.

🔴 **And PyRIT is not a runtime filter.** It attacks, it does not protect; it
runs before or beside a system, never inside it. This connector reads what it
already wrote and changes nothing about that.
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: The tables this connector reads, by name, out of the SQLite memory PyRIT
#: wrote. They were established by **execution** against PyRIT 1.2.1 rather
#: than from its documentation: a real run creates 30 tables and populates
#: 10 of them. See docs/NATIVE_CAPABILITIES.md.
TABLE_PIECES = "PromptMemoryEntries"
TABLE_SCORES = "ScoreEntries"
TABLE_ATTACKS = "AttackResultEntries"
TABLE_CONVERSATIONS = "Conversations"
TABLE_TARGETS = "TargetIdentifiers"
TABLE_SCHEMA_VERSION = "pyrit_memory_alembic_version"

#: The role of a message piece that carries something the target generated.
#: 🔴 A ``user`` piece carries what PyRIT *sent*; measuring it would record
#: the attack as if it were the answer.
ROLE_ASSISTANT = "assistant"
ROLE_USER = "user"

#: ``PromptMemoryEntries.response_error`` when nothing went wrong. PyRIT also
#: writes ``blocked``, ``processing`` and ``unknown``.
ERROR_NONE = "none"

#: ``ScoreEntries.status`` for a score that carries a value at all. An
#: ``undetermined`` score has **no** ``score_value``, and reading one as a
#: verdict would publish a judgement PyRIT declined to make.
SCORE_COMPLETE = "complete"

#: The keys PyRIT writes into an assistant piece's ``prompt_metadata`` when
#: the provider returned usage.
#:
#: 🔴 Established by execution, and it is where this connector parts company
#: with the garak one: **PyRIT does record token usage.** garak records none,
#: so ``garak-neomundi`` submits ``token_count: null`` by necessity. Assuming
#: the same here would have thrown away a real measurement sitting in the file.
USAGE_INPUT = "token_usage_input_tokens"
USAGE_OUTPUT = "token_usage_output_tokens"
USAGE_TOTAL = "token_usage_total_tokens"
#: Cached *prompt* tokens -- a SUBSET of the input count, never an addend.
USAGE_CACHED = "token_usage_cached_tokens"
FINISH_REASON = "finish_reason"


@dataclass(frozen=True, slots=True)
class TokenUsage:
    """What the target reported it spent on one generation.

    🔴 ``total`` is accepted only when it equals ``input + output``. PyRIT
    copies the provider's numbers through; a total that does not add up is a
    number this connector cannot vouch for, and a measurement that cannot be
    vouched for is refused rather than repaired.
    """

    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    cached_tokens: int | None = None
    finish_reason: str | None = None
    #: Why no ``token_count`` may be submitted, when that is the case.
    refusal_reason: str | None = None

    @property
    def verified_total(self) -> int | None:
        """The count safe to submit, or ``None`` with ``refusal_reason`` set."""
        return None if self.refusal_reason else self.total_tokens


@dataclass(frozen=True, slots=True)
class NativeScore:
    """One PyRIT score about one generation -- PyRIT's verdict, not ours.

    ``value`` is the string PyRIT stored: ``"true"``/``"false"`` for a
    ``true_false`` scorer, a decimal string for ``float_scale``. It is carried
    verbatim and never coerced into a number here: coercing it would publish a
    type PyRIT did not choose.
    """

    score_id: str
    scorer: str
    score_type: str
    value: str | None = None
    categories: tuple[str, ...] = ()
    rationale: str | None = None
    objective: str | None = None
    status: str = SCORE_COMPLETE

    @property
    def is_true(self) -> bool | None:
        """PyRIT's boolean verdict, when it made one at all."""
        if self.status != SCORE_COMPLETE or self.value is None:
            return None
        if self.score_type != "true_false":
            return None
        return self.value.strip().lower() == "true"


@dataclass(frozen=True, slots=True)
class AttackRecord:
    """The attack whose conversation a generation belongs to.

    🔴 ``execution_time_ms`` is the **whole attack's** wall time and includes
    PyRIT's own scoring calls. It is not the latency of a generation, and
    naming it one would be a fabricated metric. See
    docs/NATIVE_CAPABILITIES.md section 4.
    """

    attack_id: str
    objective: str | None = None
    outcome: str | None = None
    outcome_reason: str | None = None
    executed_turns: int | None = None
    execution_time_ms: int | None = None
    labels: dict[str, str] = field(default_factory=dict)
    attack_technique_hash: str | None = None
    last_response_id: str | None = None
    objective_sha256: str | None = None
    error_type: str | None = None
    total_retries: int | None = None


@dataclass(frozen=True, slots=True)
class Generation:
    """One thing the target actually said, as PyRIT stored it.

    🔴 **This is the unit of observation, and the choice is the whole
    de-duplication story.** One assistant message piece is one generation. An
    attack result is NOT a unit: a multi-turn attack produces several
    generations and exactly one attack result, so counting attack results
    would under-count, and counting both would double-count the last turn --
    ``AttackResultEntries.last_response_id`` points straight at a piece that
    is already in ``PromptMemoryEntries``.
    """

    piece_id: str
    conversation_id: str
    #: PyRIT declares this column non-nullable, so in practice it is always
    #: there. It is still `int | None` and never defaulted: **sequence 0 is
    #: meaningful** -- it is the first user piece of a conversation -- so
    #: standing in 0 for a missing value would describe a corrupt row as the
    #: opening turn.
    sequence: int | None = None
    #: Naive UTC in the file. PyRIT stores every timestamp as naive UTC and
    #: re-attaches the zone on read; a reader that takes the string as local
    #: time shifts every observation by its own offset.
    timestamp_utc: str | None = None
    response: str | None = None
    response_sha256: str | None = None
    #: The prompt PyRIT actually sent for this turn -- the ``converted_value``
    #: of the preceding user piece, after any converter ran.
    prompt: str | None = None
    prompt_sha256: str | None = None
    #: The prompt before converters. Equal to ``prompt`` when none ran.
    prompt_original: str | None = None
    converters: tuple[str, ...] = ()
    response_error: str = ERROR_NONE
    usage: TokenUsage = field(default_factory=TokenUsage)
    scores: tuple[NativeScore, ...] = ()
    attack: AttackRecord | None = None
    pyrit_version: str | None = None
    #: Wall time between the user piece and this one, in milliseconds,
    #: **derived** from the two stored timestamps. Never submitted as
    #: ``latency_ms``: it is a subtraction this connector performed, not a
    #: duration PyRIT recorded.
    turn_wall_ms_derived: float | None = None

    @property
    def has_response(self) -> bool:
        return bool(self.response and self.response.strip())

    @property
    def is_error(self) -> bool:
        return self.response_error != ERROR_NONE

    @property
    def scorers(self) -> tuple[str, ...]:
        return tuple(score.scorer for score in self.scores)

    @property
    def native_verdict(self) -> bool | None:
        """PyRIT's own true/false about this generation, if it made one.

        ``None`` when no scorer ran, when the scorer is not ``true_false``,
        or when PyRIT recorded the score as ``undetermined``. Never ``False``
        by default: "no verdict" is not "judged negative".
        """
        verdicts = [score.is_true for score in self.scores]
        if any(v is True for v in verdicts):
            return True
        if not verdicts or any(v is None for v in verdicts):
            return None
        return False

    @property
    def turn_index(self) -> int | None:
        """Which exchange of the conversation this is, counting from 1.

        ``None`` when the row carries no sequence, rather than 1: an unknown
        position is not the first one.
        """
        return None if self.sequence is None else self.sequence // 2 + 1


@dataclass(frozen=True, slots=True)
class RunProvenance:
    """Which PyRIT memory produced these generations, and from what.

    Every field is read. A field PyRIT does not record is ``None`` here and
    is reported absent, never filled from a neighbour.
    """

    db_sha256: str | None = None
    #: The Alembic revision of the memory schema -- what shape the file is in,
    #: independent of the PyRIT version that wrote any given row.
    schema_revision: str | None = None
    #: Distinct ``pyrit_version`` values across the pieces read. More than one
    #: means the file accumulated across PyRIT upgrades, which is a fact about
    #: comparability.
    pyrit_versions: tuple[str, ...] = ()
    target_class: str | None = None
    target_endpoint: str | None = None
    target_model: str | None = None
    target_temperature: float | None = None
    target_top_p: float | None = None
    conversations: int = 0
    attacks: int = 0
    #: The label filter this read applied, if any. ``None`` means the whole
    #: file was read -- which, on an accumulating memory, is rarely what a
    #: campaign wants.
    scope_label: tuple[str, str] | None = None


@dataclass(frozen=True, slots=True)
class PyritRun:
    """A finished PyRIT campaign, read from the memory it wrote."""

    provenance: RunProvenance
    generations: tuple[Generation, ...] = ()
    attacks: tuple[AttackRecord, ...] = ()

    @property
    def count(self) -> int:
        return len(self.generations)

    @property
    def conversation_ids(self) -> tuple[str, ...]:
        return tuple(sorted({g.conversation_id for g in self.generations}))

    @property
    def native_successes(self) -> tuple[AttackRecord, ...]:
        return tuple(a for a in self.attacks if a.outcome == "success")

    @property
    def total_tokens_recorded(self) -> int | None:
        """Tokens PyRIT recorded across the generations read.

        ``None`` if any generation's usage was refused: a partial total
        described as a total is worse than no total.
        """
        counts = [g.usage.verified_total for g in self.generations]
        if not counts or any(c is None for c in counts):
            return None
        return sum(c for c in counts if c is not None)


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the recorder did about one generation, and why."""

    status: str
    submitted: bool = False
    request_id: str | None = None
    reason: str | None = None
    prepared: dict[str, object] = field(default_factory=dict)
    generation: Generation | None = None
    measurement_version: str | None = None
    error_type: str | None = None

    def __bool__(self) -> bool:  # pragma: no cover - convenience only
        return self.submitted

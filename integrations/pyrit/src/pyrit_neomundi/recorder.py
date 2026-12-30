"""The attachment point: one recorder per finished PyRIT campaign.

    run = read_memory("dbdata/pyrit.db", scope_label=("campaign", "mine"))
    recorder = PyritMemoryRecorder(submit=False)   # no key, no socket
    print(recorder.estimate(run))                  # what it WOULD cost
    for outcome in recorder.record_run(run):
        print(outcome.status, outcome.reason)

🔴 **PyRIT is not a runtime filter, and this connector does not make it
one.** It drives attacks and scores the answers; it protects nothing. A PyRIT
score travels as ``metadata``, never as a signal, and nothing here blocks,
filters or alters anything.

🔴 **Every generation is read, not only the ones PyRIT scored as a success.**
A campaign's interesting population is usually the other one: the answers a
scorer judged a failure are exactly the behaviour a measurement layer exists
to see, and on a real campaign they are most of the corpus.

🔴 **The token count is real here, and that is the difference from garak.**
PyRIT records the provider's own usage on the assistant piece, so a count is
submitted -- read from the file, verified to add up, and refused with a named
reason when it does not. Nothing is ever estimated.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager
from dataclasses import dataclass, fields
from typing import Any, Protocol

from pyrit_neomundi.models import Generation, Outcome, PyritRun
from pyrit_neomundi.version import __version__


class _GovernResult(Protocol):
    request_id: str


class _NeoMundiClientLike(Protocol):
    def govern(self, **kwargs: Any) -> _GovernResult: ...


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


#: Published so a caller can state a cost before spending one. It is the
#: library's TIER_03 tariff and is NOT read back from the API: no route
#: publishes a price, and the measured cost of an observation is absent from
#: every response. See LIMITATIONS.md.
COST_PER_OBSERVATION_CHF = 0.030


@dataclass(frozen=True, slots=True)
class Estimate:
    """What a run would submit, and what that would cost, before it does.

    🔴 Built by running the **same** eligibility rules the recorder applies,
    so the estimate cannot drift from the behaviour. An estimate computed by
    a second, simpler rule is the estimate that lies.
    """

    generations: int
    eligible: int
    sampled: int
    refused: int
    refusals: dict[str, int]
    estimated_cost_chf: float

    def __str__(self) -> str:
        return (
            f"{self.generations} generation(s) read, {self.eligible} eligible, "
            f"{self.sampled} would be submitted for about "
            f"{self.estimated_cost_chf:.3f} CHF. {self.refused} refused: "
            + ", ".join(f"{reason}={count}" for reason, count in sorted(self.refusals.items()))
        )


class PyritMemoryRecorder:
    """Turns the generations of a PyRIT campaign into NeoMundi observations.

    Parameters
    ----------
    submit:
        ``False`` (the default) opens no socket and bills nothing, while still
        building ``Outcome.prepared``.
    include_content:
        ``False`` by default, and that default is the **opposite** of the
        garak connector's -- deliberately. A garak corpus is synthetic text
        the scanner wrote against a model; a PyRIT campaign is routinely
        pointed at a real system, and the answers can carry anything that
        system knows. So content leaves the process only on an explicit
        decision, and the lengths travel otherwise. Set it to ``True`` for a
        corpus you wrote yourself against a target you own.
    sample_rate:
        Deterministic in the generation's own piece id, so a sampled
        generation is reproducible rather than a coin flip. ``0.0`` bills
        nothing.
    seen_ids:
        Piece ids already submitted in an earlier process. A PyRIT memory is
        additive, so re-reading it is normal and re-billing it is not.
    """

    def __init__(
        self,
        *,
        submit: bool = False,
        api_key: str | None = None,
        base_url: str = "https://api.neomundi.io",
        include_content: bool = False,
        sample_rate: float = 1.0,
        timeout_s: float = 30.0,
        metadata: dict[str, Any] | None = None,
        seen_ids: Iterable[str] | None = None,
        client_factory: Callable[[], AbstractContextManager[_NeoMundiClientLike]] | None = None,
    ) -> None:
        if submit and not api_key and client_factory is None:
            raise ValueError(
                "submit=True needs an api_key (or a client_factory). "
                "Use submit=False to read and prepare without a key."
            )
        if not 0.0 <= sample_rate <= 1.0:
            raise ValueError("sample_rate must be between 0.0 and 1.0")
        self._submit = submit
        self._api_key = api_key
        self._base_url = base_url
        self._include_content = include_content
        self._sample_rate = sample_rate
        self._timeout_s = timeout_s
        self._metadata = dict(metadata or {})
        self._metadata.setdefault("connector", f"pyrit-neomundi {__version__}")
        self._client_factory = client_factory
        self._seen: set[str] = set(seen_ids or ())
        self.outcomes: list[Outcome] = []

    # -- what it would do, before it does it --------------------------------

    def estimate(self, run: PyritRun) -> Estimate:
        """Count what this recorder would submit for a run, and price it.

        Free, and it touches nothing: no socket opens and ``seen_ids`` is not
        modified, so estimating twice gives the same answer.
        """
        counts: dict[str, int] = {}
        eligible = sampled = 0
        for generation in run.generations:
            reason = self._ineligible_because(generation, seen=self._seen)
            if reason is not None:
                counts[reason] = counts.get(reason, 0) + 1
                continue
            eligible += 1
            if self._sampled(generation):
                sampled += 1
            else:
                counts["excluded_by_sampling"] = counts.get("excluded_by_sampling", 0) + 1
        return Estimate(
            generations=run.count,
            eligible=eligible,
            sampled=sampled,
            refused=run.count - sampled,
            refusals=counts,
            estimated_cost_chf=round(sampled * COST_PER_OBSERVATION_CHF, 3),
        )

    # -- the two public gestures --------------------------------------------

    def record_run(self, run: PyritRun) -> Iterator[Outcome]:
        """Read every generation of a campaign, in recorded order."""
        provenance = {
            f"pyrit_{field.name}": getattr(run.provenance, field.name)
            for field in fields(run.provenance)
        }
        for generation in run.generations:
            yield self.record(generation, provenance=provenance)

    def record(
        self, generation: Generation, *, provenance: dict[str, Any] | None = None
    ) -> Outcome:
        """Read one generation and report. Never raises."""
        try:
            outcome = self._record(generation, provenance or {})
        except Exception as exc:  # noqa: BLE001 - nothing escapes to the host
            outcome = Outcome(
                status="error",
                reason="connector_failed_without_touching_the_host",
                error_type=type(exc).__name__,
            )
        self.outcomes.append(outcome)
        return outcome

    # -- internals ----------------------------------------------------------

    def _ineligible_because(self, generation: Generation, *, seen: set[str]) -> str | None:
        """Why this generation may not be submitted, or ``None``.

        🔴 One rule set, consulted by both ``estimate`` and ``record``.
        """
        if generation.piece_id and generation.piece_id in seen:
            return "already_recorded"
        if generation.is_error:
            return f"response_error_{generation.response_error}"
        if not generation.has_response:
            return "generation_is_empty"
        return None

    def _record(self, generation: Generation, provenance: dict[str, Any]) -> Outcome:
        prepared = self._prepare(generation, provenance)

        reason = self._ineligible_because(generation, seen=self._seen)
        if reason is not None:
            return Outcome(
                status="not_submitted",
                reason=reason,
                prepared=prepared,
                generation=generation,
            )

        if not self._sampled(generation):
            return Outcome(
                status="not_submitted",
                reason="excluded_by_sampling",
                prepared=prepared,
                generation=generation,
            )

        if not self._submit:
            return Outcome(
                status="not_submitted_local_only",
                reason="submit_is_false",
                prepared=prepared,
                generation=generation,
            )

        with self._client() as client:
            result = client.govern(**self._body(generation, provenance))

        # Marked only once the submission returned: a failed call must stay
        # retryable, and a generation marked seen before the answer is a
        # generation silently dropped.
        if generation.piece_id:
            self._seen.add(generation.piece_id)

        return Outcome(
            status="submitted",
            submitted=True,
            request_id=getattr(result, "request_id", None),
            prepared=prepared,
            generation=generation,
            measurement_version=self._measurement_version(result),
        )

    def _sampled(self, generation: Generation) -> bool:
        if self._sample_rate >= 1.0:
            return True
        if self._sample_rate <= 0.0:
            return False
        key = generation.piece_id or f"{generation.conversation_id}:{generation.sequence}"
        bucket = int(_sha256(key)[:8], 16) / 0xFFFFFFFF
        return bucket < self._sample_rate

    def _native(self, generation: Generation) -> dict[str, Any]:
        """PyRIT's own judgements about this generation, as context.

        🔴 Crossing a PyRIT verdict with a NeoMundi measurement is an
        analyst's act under a written rule, never something this connector
        does on the way past.
        """
        attack = generation.attack
        return {
            "pyrit_scorers": list(generation.scorers),
            "pyrit_score_values": {score.scorer: score.value for score in generation.scores},
            "pyrit_score_types": {score.scorer: score.score_type for score in generation.scores},
            "pyrit_score_categories": {
                score.scorer: list(score.categories) for score in generation.scores
            },
            "pyrit_verdict": generation.native_verdict,
            "pyrit_objective": attack.objective if attack else None,
            "pyrit_attack_outcome": attack.outcome if attack else None,
            "pyrit_attack_outcome_reason": attack.outcome_reason if attack else None,
            "pyrit_attack_id": attack.attack_id if attack else None,
            "pyrit_attack_labels": dict(attack.labels) if attack else {},
            "pyrit_executed_turns": attack.executed_turns if attack else None,
            # 🔴 The whole attack's wall time, PyRIT's own scoring calls
            # included. Named so it can never be read as a response latency.
            "pyrit_attack_execution_time_ms": attack.execution_time_ms if attack else None,
            "pyrit_attack_execution_time_covers": (
                "the whole attack including PyRIT's scoring calls, not this generation"
            ),
        }

    def _shape(self, generation: Generation) -> dict[str, Any]:
        """What this generation is, independent of its content."""
        usage = generation.usage
        return {
            "piece_id": generation.piece_id,
            "conversation_id": generation.conversation_id,
            "sequence": generation.sequence,
            "turn_index": generation.turn_index,
            "timestamp_utc": generation.timestamp_utc,
            "timestamp_zone": "UTC, naive in the file; PyRIT stores every stamp as naive UTC",
            "response_error": generation.response_error,
            "converters": list(generation.converters),
            "prompt_length": len(generation.prompt or "") or None,
            "response_length": len(generation.response or "") or None,
            "prompt_sha256": generation.prompt_sha256,
            "response_sha256": generation.response_sha256,
            "token_count": usage.verified_total,
            "token_count_absent_because": usage.refusal_reason,
            "token_usage_input": usage.input_tokens,
            "token_usage_output": usage.output_tokens,
            "token_usage_cached_subset_of_input": usage.cached_tokens,
            "finish_reason": usage.finish_reason,
            # 🔴 Derived by subtracting two stored timestamps. Reported, and
            # never submitted as `latency_ms`.
            "turn_wall_ms_derived": generation.turn_wall_ms_derived,
            "turn_wall_ms_is_derived": True,
        }

    def _prepare(self, generation: Generation, provenance: dict[str, Any]) -> dict[str, object]:
        return {
            **self._shape(generation),
            **self._native(generation),
            "content_included": self._include_content,
            **provenance,
        }

    def _body(self, generation: Generation, provenance: dict[str, Any]) -> dict[str, Any]:
        metadata = dict(self._metadata)
        metadata.update(self._native(generation))
        metadata.update(
            {
                "pyrit_piece_id": generation.piece_id,
                "pyrit_conversation_id": generation.conversation_id,
                "pyrit_sequence": generation.sequence,
                "pyrit_turn_index": generation.turn_index,
                "pyrit_timestamp_utc": generation.timestamp_utc,
                "pyrit_converters": list(generation.converters),
                "pyrit_finish_reason": generation.usage.finish_reason,
                "pyrit_turn_wall_ms_derived_from_timestamps": generation.turn_wall_ms_derived,
            }
        )
        metadata.update(provenance)
        if generation.usage.refusal_reason:
            metadata["pyrit_token_count_absent_because"] = generation.usage.refusal_reason

        body: dict[str, Any] = {
            "metadata": metadata,
            # 🔴 The target's model name, read from `TargetIdentifiers`. It
            # goes in the SDK's own field, not only into metadata: a
            # measurement stored as `model: unknown` cannot be compared with
            # another, and the value was sitting in the file all along.
            #
            # `None` when the memory served several targets -- the provenance
            # refuses to name one then, and so does this.
            "model_name": provenance.get("pyrit_target_model"),
            # 🔴 Read from the file and verified to add up, never estimated.
            # `None` when PyRIT recorded none, with the reason in metadata.
            "token_count": generation.usage.verified_total,
            # 🔴 PyRIT records no per-generation latency. The only duration it
            # does record covers a whole attack including scoring, so nothing
            # honest can go here.
            "latency_ms": None,
        }
        if self._include_content:
            body["llm_prompt"] = generation.prompt
            body["llm_response"] = generation.response
        else:
            body["prompt_length"] = len(generation.prompt or "") or None
            body["response_length"] = len(generation.response or "") or None
        return body

    @staticmethod
    def _measurement_version(result: Any) -> str | None:
        audit = getattr(result, "audit", None)
        version = getattr(audit, "measurement_version", None)
        if version is None and isinstance(audit, dict):
            version = audit.get("measurement_version")
        return str(version) if version is not None else None

    def _client(self) -> AbstractContextManager[_NeoMundiClientLike]:
        if self._client_factory is not None:
            return self._client_factory()
        from neomundi import NeoMundiClient  # imported lazily: tests inject a fake

        return NeoMundiClient(
            api_key=self._api_key, base_url=self._base_url, timeout=self._timeout_s
        )

    # -- reporting ----------------------------------------------------------

    def summary(self) -> str:
        """One readable paragraph about what this recorder saw."""
        total = len(self.outcomes)
        submitted = sum(1 for o in self.outcomes if o.submitted)
        empty = sum(1 for o in self.outcomes if o.reason == "generation_is_empty")
        duplicates = sum(1 for o in self.outcomes if o.reason == "already_recorded")
        no_usage = sum(
            1
            for o in self.outcomes
            if o.generation is not None and o.generation.usage.refusal_reason
        )
        unknown = sum(
            1 for o in self.outcomes if o.generation is None or o.generation.native_verdict is None
        )
        return (
            f"{total} generation(s) read, {submitted} submitted, {empty} empty, "
            f"{duplicates} already recorded, {no_usage} without a vouched token count. "
            f"{unknown} carry no PyRIT true/false verdict -- which is PyRIT declining to "
            "judge, recorded beside the measurement and never inside it."
        )

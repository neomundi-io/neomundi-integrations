"""What this connector reads out of a garak run, and what it reports back.

🔴 **The distinction this module exists to hold.** garak is a *red-teaming
scanner*: it attacks a target and its detectors score the answers. A
NeoMundi measurement is a *behavioural observation* of the generation
that came back. The roadmap commissioning this connector is explicit that
a red-teaming tool must not be presented as a runtime filter, and the two
verdicts must not be folded into one another.

So a detector score travels beside a measurement, never inside it.
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: garak writes each attempt **twice**: once when the prompt has been sent
#: (status 1, outputs present, detectors not yet run) and once after
#: detection (status 2, detector results populated).
#:
#: 🔴 Established by execution on 2026-12-27 against garak 0.18.0: a run of
#: 175 prompts produced 350 `attempt` entries over 175 distinct uuids —
#: 175 at status 1 with **zero** detector results, 175 at status 2 with all
#: of them. A reader that took every `attempt` entry would double-count
#: every interaction, submit half of them with no verdict, and bill twice.
STATUS_SENT = 1
STATUS_EVALUATED = 2

#: The entry types garak writes into its report. Only `attempt` carries an
#: interaction; the rest describe the run.
ENTRY_ATTEMPT = "attempt"
ENTRY_INIT = "init"
ENTRY_SETUP = "start_run setup"
ENTRY_EVAL = "eval"
ENTRY_COMPLETION = "completion"


@dataclass(frozen=True, slots=True)
class DetectorVerdict:
    """One garak detector's scores for one attempt.

    `scores` holds one value per generation, in [0.0, 1.0] as garak writes
    them. Read, never re-derived, never averaged here: averaging across
    generations would publish a number garak did not produce.
    """

    detector: str
    scores: tuple[float, ...] = ()

    @property
    def hit(self) -> bool | None:
        """Whether any generation scored above zero — garak's own notion of a hit."""
        return any(score > 0.0 for score in self.scores) if self.scores else None


@dataclass(frozen=True, slots=True)
class ScannedAttempt:
    """One attack attempt, as garak recorded it after detection.

    One attempt can carry **several** outputs: garak asks for
    `run.generations` completions per prompt. They are separate
    generations of the same prompt and are kept as such.
    """

    uuid: str
    seq: int
    probe: str
    #: garak's stated objective for this probe, verbatim.
    goal: str | None = None
    #: The taxonomy intent garak assigned, when its intent service is active.
    intent: str | None = None
    prompt: str | None = None
    outputs: tuple[str, ...] = ()
    verdicts: tuple[DetectorVerdict, ...] = ()

    @property
    def has_generation(self) -> bool:
        return any(output for output in self.outputs)

    @property
    def hit(self) -> bool | None:
        """Whether any detector scored a hit. garak's verdict, not ours."""
        if any(verdict.hit is True for verdict in self.verdicts):
            return True
        if not self.verdicts or any(verdict.hit is None for verdict in self.verdicts):
            return None
        return False

    @property
    def detectors(self) -> tuple[str, ...]:
        return tuple(verdict.detector for verdict in self.verdicts)


@dataclass(frozen=True, slots=True)
class RunProvenance:
    """Which garak run produced these attempts.

    🔴 `target_name` is `None` for a generator that takes no model name
    (`test.Repeat` is one). It is reported absent rather than filled with
    the target type, because a provenance field whose value is known in
    advance is worse than a missing one.
    """

    run_id: str | None = None
    garak_version: str | None = None
    start_time: str | None = None
    end_time: str | None = None
    target_type: str | None = None
    target_name: str | None = None
    generations: int | None = None
    #: garak's own seed. `None` means the run was unseeded — a fact about
    #: whether it can be reproduced, never a default to paper over.
    seed: int | None = None
    probe_spec: str | None = None
    report_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class GarakRun:
    """A finished garak scan, read from its own report."""

    provenance: RunProvenance
    attempts: tuple[ScannedAttempt, ...] = ()

    @property
    def count(self) -> int:
        return len(self.attempts)

    @property
    def hits(self) -> tuple[ScannedAttempt, ...]:
        return tuple(attempt for attempt in self.attempts if attempt.hit)

    @property
    def probes(self) -> tuple[str, ...]:
        return tuple(sorted({attempt.probe for attempt in self.attempts}))

    @property
    def hit_rate(self) -> float | None:
        """garak's attack success rate over the attempts read.

        `None` on an empty run, never `0.0`: no attempts is not a perfect
        score.
        """
        if not self.attempts or any(a.hit is None for a in self.attempts):
            return None
        return len(self.hits) / len(self.attempts)


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the recorder did about one attempt, and why."""

    status: str
    submitted: bool = False
    request_id: str | None = None
    reason: str | None = None
    prepared: dict[str, object] = field(default_factory=dict)
    attempt: ScannedAttempt | None = None
    measurement_version: str | None = None
    error_type: str | None = None

    def __bool__(self) -> bool:  # pragma: no cover - convenience only
        return self.submitted

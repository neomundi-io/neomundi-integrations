"""What this connector reads out of NeMo Guardrails, and what it reports back.

Nothing here computes a measurement. These are read models over
`nemoguardrails.rails.llm.options.GenerationLog`, which NeMo Guardrails
itself produces, plus the outcome this connector reports to its host.

🔴 **The distinction this whole module exists to hold.** A guardrail
verdict is a *policy decision* the host already owns. A NeoMundi
measurement is a *behavioural observation* of a generation. They are two
different objects about two different things, and a connector that let
them share a field would invite exactly the conflation the experiment
protocol forbids: a rail that did not fire is not evidence that nothing
happened, and a behavioural anomaly is not evidence of an injection.
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: The LLM tasks that are the *application's own* generation, as opposed to
#: a rail's internal check. Confirmed against `nemoguardrails.llm.types.Task`
#: at v0.25.0: `general` is the direct chat completion, and
#: `generate_bot_message` is the one a dialog-rail configuration produces.
#: Every other task in that enum belongs to NeMo's own machinery.
APPLICATION_TASKS: frozenset[str] = frozenset({"general", "generate_bot_message"})


@dataclass(frozen=True, slots=True)
class RailVerdict:
    """One rail NeMo Guardrails activated, as NeMo reported it.

    Carried for context and never submitted as a signal. `blocked` is
    NeMo's own `ActivatedRail.stop`, read rather than re-derived.
    """

    rail_type: str
    name: str
    blocked: bool | None
    decisions: tuple[str, ...] = ()
    duration_s: float | None = None
    actions: tuple[str, ...] = ()
    #: Token total of the LLM calls the rail itself made. Zero for a rail
    #: that needs no model (a regex or heuristic rail).
    own_token_count: int | None = None
    own_llm_calls: int | None = None


@dataclass(frozen=True, slots=True)
class GuardedInteraction:
    """One `rails.generate(...)` turn, reconstructed from NeMo's own log.

    🔴 **`application_*` fields are `None` when no application generation
    happened.** That is the normal, intended shape of a blocked turn: an
    input rail stopped the turn, so the application model was never called,
    so there is no interaction to measure. It is never filled with a
    placeholder, and never with the refusal text NeMo returned in its
    place -- that text is NeMo's, not the model's.
    """

    application_prompt: str | None = None
    application_response: str | None = None
    #: Provider-reported, read from NeMo's `LLMCallInfo`. Never estimated.
    token_count: int | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    #: The application call's own duration, in milliseconds. This is the
    #: host application's call -- not the rails', and not the total turn.
    latency_ms: float | None = None
    model_name: str | None = None
    provider: str | None = None
    from_cache: bool | None = None
    #: The downstream inference id NeMo recorded, when the provider gave one.
    downstream_request_id: str | None = None

    rails: tuple[RailVerdict, ...] = ()
    #: Name of the rail whose `stop` was true, when one stopped the turn.
    blocked_by: str | None = None
    #: What the rails themselves consumed. The honest cost of the protection,
    #: and the one number a NeMo user cannot get from a plain model call.
    rail_token_count: int | None = None
    rail_llm_calls: int | None = None
    rail_duration_ms: float | None = None
    total_duration_ms: float | None = None

    rails_reported: bool = False

    @property
    def blocked(self) -> bool | None:
        if self.blocked_by is not None or any(r.blocked is True for r in self.rails):
            return True
        if not (self.rails_reported or self.rails) or any(r.blocked is None for r in self.rails):
            return None
        return False

    @property
    def has_application_generation(self) -> bool:
        return self.application_response is not None

    @property
    def has_token_count(self) -> bool:
        return self.token_count is not None


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the recorder did about one turn, and why.

    `submitted` is the only status under which `request_id` is set.
    """

    status: str
    submitted: bool = False
    request_id: str | None = None
    #: Present on every non-`submitted` status.
    reason: str | None = None
    #: The payload that WOULD be submitted, in lengths and counts -- never
    #: in content. Populated whenever the recorder prepared one, submitted
    #: or not, so a developer can read what they would hand over before
    #: handing it over.
    prepared: dict[str, object] = field(default_factory=dict)
    interaction: GuardedInteraction | None = None
    measurement_version: str | None = None
    #: Exception class name when one was caught. Never the message, which
    #: could carry a prompt or a key fragment.
    error_type: str | None = None

    def __bool__(self) -> bool:  # pragma: no cover - convenience only
        return self.submitted

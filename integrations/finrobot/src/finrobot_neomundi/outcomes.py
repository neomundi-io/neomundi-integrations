"""What the recorder did about one model request, and why.

Every model request FinRobot makes yields exactly one :class:`Outcome`.
There is no silent path: a request that was not measured carries the
status that says why, and the application never learns about it by an
exception.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

__all__ = [
    "Outcome",
    "OUTCOMES",
    "SUBMITTED",
    "SKIPPED_SAMPLING",
    "NOT_SUBMITTED_LOCAL_ONLY",
    "NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT",
    "NOT_SUBMITTED_LOCAL_MODEL",
    "NOT_SUBMITTED_STREAMED",
    "NOT_SUBMITTED_APPLICATION_ERROR",
    "NOT_SUBMITTED_TRANSPORT_ERROR",
    "NOT_SUBMITTED_INTERNAL_ERROR",
    "TOKENS_PROVIDER_USAGE",
]

#: The request was measured and the API acknowledged an observation.
SUBMITTED = "submitted"
#: ``sample_rate`` excluded this request. No socket was opened, nothing billed.
SKIPPED_SAMPLING = "skipped_sampling"
#: ``submit=False``. Everything was captured locally; nothing left the process.
NOT_SUBMITTED_LOCAL_ONLY = "not_submitted_local_only"
#: The provider published no usable token count, or published a partial one.
#: Nothing is estimated and nothing is submitted.
NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT = "not_submitted_unverified_token_count"
#: The wrapped model fabricates its own replies (``TestModel``,
#: ``FunctionModel``). Its usage is computed in-process, not by a provider.
NOT_SUBMITTED_LOCAL_MODEL = "not_submitted_local_model"
#: A streamed request. Usage arrives incrementally and depends on the
#: provider being asked for it; this package does not measure streams.
NOT_SUBMITTED_STREAMED = "not_submitted_streamed"
#: FinRobot's own model call failed. There is no complete interaction.
NOT_SUBMITTED_APPLICATION_ERROR = "not_submitted_application_error"
#: The measurement API could not be reached, or refused the submission.
NOT_SUBMITTED_TRANSPORT_ERROR = "not_submitted_transport_error"
#: A defect in this package. Reported, never raised into FinRobot.
NOT_SUBMITTED_INTERNAL_ERROR = "not_submitted_internal_error"

OUTCOMES = (
    SUBMITTED,
    SKIPPED_SAMPLING,
    NOT_SUBMITTED_LOCAL_ONLY,
    NOT_SUBMITTED_UNVERIFIED_TOKEN_COUNT,
    NOT_SUBMITTED_LOCAL_MODEL,
    NOT_SUBMITTED_STREAMED,
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    NOT_SUBMITTED_INTERNAL_ERROR,
)

#: Provenance of a submitted token count: PydanticAI's ``RequestUsage``,
#: which for a provider-backed model is read from the provider's own
#: response body. Never a local tokenizer.
TOKENS_PROVIDER_USAGE = "pydantic_ai_request_usage"


@dataclass(frozen=True)
class Outcome:
    """One model request FinRobot made, and what became of it.

    ``request_id`` is set under ``submitted`` and nowhere else; it is the
    only reliable correlation key against the NeoMundi API. The join
    between an observation and a step of a FinRobot workflow is
    ``(run_id, step, sequence) -> request_id``, kept here, on your side:
    the API does not persist ``metadata``.
    """

    status: str
    #: Monotonic position of this request inside the recorder's life.
    #:
    #: 🔴 ``None`` only when a defect in this package lost it. It is NOT
    #: defaulted to ``0``: a fabricated position would silently collide
    #: with a real first request in the correlation key below, and
    #: `tools/test_missing_observations.py` is right to refuse that.
    sequence: int | None
    #: The workflow step that was open when the request was made, if the
    #: application declared one. ``None`` when it declared none.
    step: str | None = None
    #: The identifier the application gave this FinRobot run.
    run_id: str | None = None
    submitted: bool = False
    request_id: str | None = None
    #: Wall-clock duration of FinRobot's call to the provider, not of the
    #: measurement.
    latency_ms: float | None = None
    #: ``input_tokens + output_tokens`` exactly as the provider published
    #: them. ``None`` whenever either half is missing.
    token_count: int | None = None
    token_source: str | None = None
    #: What the model layer requested, and what the provider says served it.
    model_requested: str | None = None
    model_served: str | None = None
    #: Lengths only. No prompt and no response text is ever kept here.
    prompt_length: int | None = None
    response_length: int | None = None
    measurement_version: str | None = None
    measurement_version_verified: bool | None = None
    #: Why, in one sentence, for a status that is not ``submitted``.
    reason: str | None = None
    #: Exception class name only -- never its message, which can carry a
    #: prompt, a response or a key.
    error_type: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)

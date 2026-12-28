"""Read spans from Fiddler, measure them with NeoMundi, report every outcome.

The pipeline, in one sentence: pull the spans of a time window from one
Fiddler application, read each as one prompt and one completion, submit the
measurable ones, and return an explicit outcome for every single span --
submitted, refused, or skipped.

🔴 **Cost.** Every submitted observation is a billed NeoMundi measurement;
there is no trace-only route on the API. Two controls exist and both matter:

* ``submit=False`` measures nothing and opens no NeoMundi socket. It still
  reads Fiddler and still tells you, span by span, what *would* have been
  submitted. This is the free way to size a window before paying for it.
* ``sample_rate`` is applied **deterministically on the Fiddler trace id**,
  so the same window sampled twice selects the same traces. A sampled run is
  replayable rather than a coin flip nobody can reproduce.

🔴 **Nothing escapes.** Every NeoMundi failure and every Fiddler failure is
returned as an outcome. No exception from this module reaches the caller.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import neomundi
from neomundi import GovernResult, NeoMundiClient, NeoMundiError

from fiddler_neomundi.extract import (
    Refusal,
    extract,
)
from fiddler_neomundi.models import FiddlerSpan
from fiddler_neomundi.reader import FiddlerSpanReader, ReadOutcome

__all__ = [
    "FiddlerMeasurementPipeline",
    "MeasureOutcome",
    "RunSummary",
    "SUBMITTED",
    "SKIPPED_SAMPLING",
    "NOT_SUBMITTED_LOCAL_ONLY",
    "NOT_SUBMITTED_TRANSPORT_ERROR",
    "NOT_SUBMITTED_NO_CLIENT",
]

SUBMITTED = "submitted"
SKIPPED_SAMPLING = "skipped_sampling"
NOT_SUBMITTED_LOCAL_ONLY = "not_submitted_local_only"
NOT_SUBMITTED_TRANSPORT_ERROR = "not_submitted_transport_error"
NOT_SUBMITTED_NO_CLIENT = "not_submitted_no_client"


@dataclass(frozen=True)
class MeasureOutcome:
    """What happened to exactly one Fiddler span. Never silent."""

    span_id: str
    trace_id: str
    status: str
    reason: str | None = None
    submitted: bool = False
    request_id: str | None = None
    measurement_version: str | None = None
    measurement_version_verified: bool | None = None
    token_count: int | None = None
    token_source: str | None = None
    latency_ms: float | None = None
    model_name: str | None = None
    error_type: str | None = None
    #: The server's answer, kept so ``scores.py`` can write it back to
    #: Fiddler without a second NeoMundi call.
    result: GovernResult | None = None

    @property
    def measured(self) -> bool:
        return self.status == SUBMITTED


@dataclass(frozen=True)
class RunSummary:
    """The arithmetic of one run, so a reader never has to count by hand."""

    spans_read: int = 0
    unreadable_rows: int = 0
    submitted: int = 0
    refused: int = 0
    skipped: int = 0
    failed: int = 0
    read_statuses: tuple[str, ...] = field(default_factory=tuple)
    refusal_counts: Mapping[str, int] = field(default_factory=dict)

    @property
    def billed_observations(self) -> int:
        """Exactly the number of billed NeoMundi measurements this run caused."""
        return self.submitted


class FiddlerMeasurementPipeline:
    """Fiddler as a source of observations for the NeoMundi instrument.

    Nothing in the host's application changes: no instrumentation is added,
    no span is re-emitted, no code is deployed beside the agent. The spans
    Fiddler already stores are read back over its REST API, after the fact.

    ``client`` is a configured :class:`neomundi.NeoMundiClient`, or ``None``
    together with ``submit=False`` for the free local mode.
    """

    def __init__(
        self,
        reader: FiddlerSpanReader,
        client: NeoMundiClient | None = None,
        *,
        submit: bool = False,
        sample_rate: float = 1.0,
        mode: str = "OBS",
        source_type: str = "llm",
        application_id: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        on_outcome: Callable[[MeasureOutcome], None] | None = None,
        send_rag_context: bool = False,
    ) -> None:
        self._reader = reader
        self._client = client
        self._submit = bool(submit)
        self._sample_rate = float(sample_rate)
        self._mode = mode
        self._source_type = source_type
        self._application_id = application_id
        self._metadata = dict(metadata or {})
        self._on_outcome = on_outcome
        self._send_rag_context = bool(send_rag_context)
        self._outcomes: list[MeasureOutcome] = []

    # -- state -------------------------------------------------------------

    @property
    def outcomes(self) -> list[MeasureOutcome]:
        return list(self._outcomes)

    @property
    def last_outcome(self) -> MeasureOutcome | None:
        return self._outcomes[-1] if self._outcomes else None

    # -- running -----------------------------------------------------------

    def run(
        self,
        *,
        start_time: str,
        end_time: str,
        application_id: str | None = None,
        span_types: Sequence[str] | None = ("llm",),
        page_size: int = 50,
        max_spans: int | None = None,
    ) -> tuple[tuple[MeasureOutcome, ...], RunSummary]:
        """Measure one time window of one Fiddler application."""
        app_id = application_id or self._application_id
        outcomes: list[MeasureOutcome] = []
        read_statuses: list[str] = []
        unreadable = 0
        offset = 0
        spans_read = 0
        while True:
            read: ReadOutcome = self._reader.query(
                start_time=start_time,
                end_time=end_time,
                application_id=app_id,
                span_types=span_types,
                page_size=page_size,
                offset=offset,
            )
            read_statuses.append(read.status)
            unreadable += read.unreadable_rows
            if not read.ok or not read.spans:
                break
            for span in read.spans:
                if max_spans is not None and spans_read >= max_spans:
                    break
                outcomes.append(self.measure_span(span, application_id=app_id))
                spans_read += 1
            if max_spans is not None and spans_read >= max_spans:
                break
            if len(read.spans) < read.page_size:
                break
            offset += read.page_size
            if offset > 10_000:
                break
        return tuple(outcomes), _summarise(
            outcomes,
            spans_read=spans_read,
            unreadable_rows=unreadable,
            read_statuses=tuple(read_statuses),
        )

    def measure_spans(
        self, spans: Iterable[FiddlerSpan], *, application_id: str | None = None
    ) -> tuple[tuple[MeasureOutcome, ...], RunSummary]:
        """Measure spans already in hand -- a fixture, an export, a test."""
        outcomes = [self.measure_span(span, application_id=application_id) for span in spans]
        return tuple(outcomes), _summarise(
            outcomes, spans_read=len(outcomes), unreadable_rows=0, read_statuses=()
        )

    def measure_span(
        self, span: FiddlerSpan, *, application_id: str | None = None
    ) -> MeasureOutcome:
        """One span in, one outcome out. This method never raises."""
        try:
            outcome = self._measure_span(span, application_id=application_id)
        except Exception as exc:  # noqa: BLE001 -- criterion 3: nothing escapes
            outcome = MeasureOutcome(
                span_id=getattr(span, "span_id", "") or "",
                trace_id=getattr(span, "trace_id", "") or "",
                status=NOT_SUBMITTED_TRANSPORT_ERROR,
                reason="the connector failed while reading this span; the caller was not affected",
                error_type=type(exc).__name__,
            )
        self._record(outcome)
        return outcome

    # -- the body, guarded above -------------------------------------------

    def _measure_span(self, span: FiddlerSpan, *, application_id: str | None) -> MeasureOutcome:
        app_id = application_id or self._application_id
        read = extract(span)
        if isinstance(read, Refusal):
            return MeasureOutcome(
                span_id=read.span_id,
                trace_id=read.trace_id,
                status=read.status,
                reason=read.reason,
            )
        base: dict[str, Any] = {
            "span_id": read.span_id,
            "trace_id": read.trace_id,
            "token_count": read.token_count,
            "token_source": read.token_source,
            "latency_ms": read.latency_ms,
            "model_name": read.model_name,
        }
        if not self._should_sample(read.trace_id):
            return MeasureOutcome(
                **base,
                status=SKIPPED_SAMPLING,
                reason=(
                    f"excluded by sample_rate={self._sample_rate}; no socket opened "
                    "and nothing billed"
                ),
            )
        if not self._submit or self._client is None:
            return MeasureOutcome(
                **base,
                status=NOT_SUBMITTED_LOCAL_ONLY
                if self._submit is False
                else NOT_SUBMITTED_NO_CLIENT,
                reason=(
                    "submit=False: the span was read and found measurable, and nothing "
                    "left the process"
                    if self._submit is False
                    else "submit=True but no NeoMundi client was given; nothing was submitted"
                ),
            )
        metadata = dict(self._metadata)
        metadata.update(read.metadata(application_id=app_id))
        try:
            result = self._client.govern(
                token_count=read.token_count,
                latency_ms=read.latency_ms,
                prompt_length=len(read.prompt),
                response_length=len(read.response),
                model_name=read.model_name,
                llm_response=read.response,
                llm_prompt=read.prompt,
                source_type=self._source_type,
                mode=self._mode,
                rag_context=list(read.rag_context) if self._send_rag_context else None,
                metadata=metadata,
            )
        except NeoMundiError as exc:
            return MeasureOutcome(
                **base,
                status=NOT_SUBMITTED_TRANSPORT_ERROR,
                reason=(
                    "the measurement API could not be reached or refused the "
                    "submission; Fiddler and the host application were not affected"
                ),
                error_type=type(exc).__name__,
            )
        audit = getattr(result, "audit", None)
        version = getattr(audit, "measurement_version", None)
        verified = neomundi.API_CONTRACT.get("verified_measurement_versions", ())
        return MeasureOutcome(
            **base,
            status=SUBMITTED,
            submitted=True,
            request_id=getattr(result, "request_id", None),
            measurement_version=version,
            measurement_version_verified=(version in verified) if version else None,
            result=result,
        )

    # -- helpers ------------------------------------------------------------

    def _should_sample(self, trace_id: str) -> bool:
        """Deterministic in the Fiddler trace id, so a sampled run replays.

        The same rule as ``otel-neomundi`` -- SHA-256 of the trace id, first
        eight bytes, compared against the rate -- applied to Fiddler's hex
        trace id rather than an OTel integer. Two libraries sampling the same
        trace the same way is the point.
        """
        rate = self._sample_rate
        if rate >= 1.0:
            return True
        if rate <= 0.0:
            return False
        digest = hashlib.sha256(trace_id.encode("ascii", "ignore")).digest()[:8]
        return int.from_bytes(digest, "big") / float(1 << 64) < rate

    def _record(self, outcome: MeasureOutcome) -> None:
        self._outcomes.append(outcome)
        if self._on_outcome is not None:
            try:
                self._on_outcome(outcome)
            except Exception:  # noqa: BLE001 -- a caller's callback cannot break the run
                pass


def _summarise(
    outcomes: Sequence[MeasureOutcome],
    *,
    spans_read: int,
    unreadable_rows: int,
    read_statuses: tuple[str, ...],
) -> RunSummary:
    submitted = sum(1 for o in outcomes if o.status == SUBMITTED)
    skipped = sum(1 for o in outcomes if o.status == SKIPPED_SAMPLING)
    failed = sum(
        1 for o in outcomes if o.status in (NOT_SUBMITTED_TRANSPORT_ERROR, NOT_SUBMITTED_NO_CLIENT)
    )
    local = sum(1 for o in outcomes if o.status == NOT_SUBMITTED_LOCAL_ONLY)
    refusals: dict[str, int] = {}
    for outcome in outcomes:
        if outcome.status.startswith("not_measurable_"):
            refusals[outcome.status] = refusals.get(outcome.status, 0) + 1
    return RunSummary(
        spans_read=spans_read,
        unreadable_rows=unreadable_rows,
        submitted=submitted,
        refused=sum(refusals.values()),
        skipped=skipped + local,
        failed=failed,
        read_statuses=read_statuses,
        refusal_counts=refusals,
    )

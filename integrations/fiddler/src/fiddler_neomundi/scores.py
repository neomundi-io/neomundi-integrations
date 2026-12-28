"""Write NeoMundi's answer back onto the Fiddler span it came from.

``POST /v3/scores/bulk``, up to 100 scores per request, ``source: code``.
Fiddler's own evaluator scores are read-only through that API and this
package never attempts to write one -- it adds its scores beside them.

🔴 **The withholding rule is the whole point, and it is not ours.** A signal
the NeoMundi server did not declare measured gets **no numeric score**, not
even its conventional value. A coherence score of 1.0 for a check that never
ran is precisely what this refuses to transport into someone's dashboard.
The state comes from ``GovernResult.measurement_state(signal)``, which the
SDK derives only from ``measured_signals`` and ``unmeasured_signals``.

🔴 **Fiddler's score metadata is a string-to-string map.** Anything that is
not a string is JSON-encoded into one, and ``None`` is written as the string
``"null"`` rather than dropped -- a withheld signal must be legible as
withheld, not as absent.

Idempotence is Fiddler's: when no ``id`` is supplied the server derives a
deterministic UUID v5 from ``(application_id, target_id, name,
annotator_id)``, so writing the same measurement twice upserts the same rows
instead of duplicating them. This package therefore supplies no ``id``, and
that is a decision rather than an omission.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import httpx
from neomundi import COVERAGE_SIGNALS, GovernResult, MeasurementState

from fiddler_neomundi.reader import MAX_SCORES_PER_BULK, SCORES_BULK_PATH

__all__ = [
    "FiddlerScoreWriter",
    "PlannedScore",
    "WriteOutcome",
    "SCORE_PREFIX",
    "SUMMARY_SCORE",
    "ANNOTATOR_ID",
    "WRITTEN",
    "NOT_WRITTEN_NOTHING_TO_WRITE",
    "NOT_WRITTEN_NOT_CONFIGURED",
    "NOT_WRITTEN_TRANSPORT_ERROR",
    "NOT_WRITTEN_HTTP_ERROR",
    "NOT_WRITTEN_DRY_RUN",
]

#: Every score this package writes is prefixed, so a Fiddler user can tell at
#: a glance which rows are theirs and which are NeoMundi's.
SCORE_PREFIX = "neomundi"
SUMMARY_SCORE = f"{SCORE_PREFIX}.measurement"

#: ``annotator_id`` is required for ``source: code``. It names the writer, not
#: a person.
ANNOTATOR_ID = "neomundi"

WRITTEN = "written"
NOT_WRITTEN_NOTHING_TO_WRITE = "not_written_nothing_to_write"
NOT_WRITTEN_NOT_CONFIGURED = "not_written_not_configured"
NOT_WRITTEN_TRANSPORT_ERROR = "not_written_transport_error"
NOT_WRITTEN_HTTP_ERROR = "not_written_http_error"
NOT_WRITTEN_DRY_RUN = "not_written_dry_run"
NOT_WRITTEN_UNSUPPORTED_INPUT = "not_written_unsupported_input"


def _stringify(value: Any) -> str:
    """Fiddler's score metadata accepts strings only."""
    if isinstance(value, str):
        return value
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return repr(value) if isinstance(value, float) else str(value)
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        return str(value)


@dataclass(frozen=True)
class PlannedScore:
    """One score, built but not yet sent.

    Built separately from sending so a caller can see the exact rows a write
    would create without creating them -- that is what ``dry_run`` returns.
    """

    name: str
    span_id: str
    score_type: str
    value: float | None = None
    label: str | None = None
    reasoning: str | None = None
    metadata: Mapping[str, str] = field(default_factory=dict)

    def as_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": self.name,
            "span_id": self.span_id,
            "score_type": self.score_type,
            "source": "code",
            "annotator_id": ANNOTATOR_ID,
            "config_name": self.name,
        }
        if self.score_type == "numeric":
            if self.value is None:
                raise ValueError("A numeric score requires an observed value")
            payload["value"] = float(self.value)
        elif self.score_type == "categorical":
            payload["label"] = self.label or ""
        elif self.score_type == "text":
            payload["text"] = self.label or ""
        if self.reasoning:
            payload["reasoning"] = self.reasoning
        if self.metadata:
            payload["metadata"] = {str(k): _stringify(v) for k, v in self.metadata.items()}
        return payload


@dataclass(frozen=True)
class WriteOutcome:
    """What one write to Fiddler produced. Always explicit."""

    status: str
    span_id: str
    request_id: str | None = None
    planned: tuple[PlannedScore, ...] = ()
    signals_written: tuple[str, ...] = ()
    signals_withheld: Mapping[str, str] = field(default_factory=dict)
    created: int | None = None
    item_errors: tuple[str, ...] = ()
    reason: str | None = None
    http_status: int | None = None
    error_type: str | None = None

    @property
    def written(self) -> bool:
        return self.status == WRITTEN


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _nothing_attempted(result: GovernResult) -> bool:
    """The server attempted no check at all.

    Checked BEFORE ``measured_signals``: when nothing was attempted, a signal
    the server still lists as measured is not one.
    """
    measurement = getattr(result, "measurement", None)
    attempted = getattr(measurement, "checks_attempted", None) if measurement else None
    return attempted == 0


def _withhold_reason(result: GovernResult, signal: str) -> str | None:
    """Why a signal gets no numeric score, or ``None`` to write it."""
    if _nothing_attempted(result):
        return "the server attempted no check on this observation"
    state = result.measurement_state(signal)
    if state is not MeasurementState.MEASURED:
        server_reason = result.unmeasured_reason(signal)
        return f"{state.value}: {server_reason}" if server_reason else state.value
    quality = getattr(result, "quality", None)
    if quality is None:
        return "declared measured but the quality block is absent"
    value = getattr(quality, signal, None)
    if not _is_number(value):
        return "declared measured but the server published no number"
    return None


def plan_scores(
    result: GovernResult, span_id: str
) -> tuple[tuple[PlannedScore, ...], tuple[str, ...], dict[str, str]]:
    """Build the rows a write would create, without creating them.

    Returns ``(scores, signals_written, signals_withheld)``.
    """
    audit = getattr(result, "audit", None)
    base: dict[str, Any] = {
        "neomundi_request_id": getattr(result, "request_id", None),
        "measurement_version": getattr(audit, "measurement_version", None),
        "normalizer_version": getattr(audit, "normalizer_version", None),
    }
    scores: list[PlannedScore] = []
    written: list[str] = []
    withheld: dict[str, str] = {}

    for signal in COVERAGE_SIGNALS:
        reason = _withhold_reason(result, signal)
        if reason is not None:
            withheld[signal] = reason
            continue
        value = getattr(result.quality, signal)
        metadata = dict(base)
        metadata["measurement_state"] = MeasurementState.MEASURED.value
        provenance = result.evaluator_of(signal) or {}
        if provenance:
            metadata["evaluator"] = provenance
        scores.append(
            PlannedScore(
                name=f"{SCORE_PREFIX}.{signal}",
                span_id=span_id,
                score_type="numeric",
                value=float(value),
                reasoning=(
                    f"NeoMundi request_id {base['neomundi_request_id']}, server-declared measured"
                ),
                metadata={k: _stringify(v) for k, v in metadata.items()},
            )
        )
        written.append(signal)

    governance = getattr(result, "governance", None)
    measurement = getattr(result, "measurement", None)
    summary_meta = dict(base)
    summary_meta["signals_written"] = list(written)
    summary_meta["signals_withheld"] = dict(withheld)
    summary_meta["decision"] = getattr(governance, "decision", None) if governance else None
    summary_meta["decision_basis"] = (
        getattr(governance, "decision_basis", None) if governance else None
    )
    reasons = getattr(governance, "reasons", None)
    summary_meta["reasons"] = list(reasons) if reasons is not None else None
    if measurement is not None:
        summary_meta["coverage"] = (
            None if _nothing_attempted(result) else getattr(measurement, "coverage", None)
        )
        summary_meta["missing_required_signals"] = getattr(
            measurement, "missing_required_signals", None
        )
    label = (
        getattr(measurement, "status", None)
        if measurement is not None and getattr(measurement, "status", None)
        else "unknown"
    )
    scores.append(
        PlannedScore(
            name=SUMMARY_SCORE,
            span_id=span_id,
            score_type="categorical",
            label=str(label),
            reasoning=(
                f"{len(written)} signal(s) written, {len(withheld)} withheld; "
                f"NeoMundi request_id {base['neomundi_request_id']}"
            ),
            metadata={k: _stringify(v) for k, v in summary_meta.items()},
        )
    )
    return tuple(scores), tuple(written), withheld


class FiddlerScoreWriter:
    """Write NeoMundi signals onto Fiddler spans, as Fiddler scores.

    ``dry_run=True`` builds every row and sends none. It is not the same
    gesture as ``submit=False`` in :mod:`fiddler_neomundi.measure`: that one
    suspends the NeoMundi measurement, this one suspends only the write
    *towards Fiddler*. A caller can therefore inspect the exact shape of the
    scores before any appear in someone's Explorer.
    """

    def __init__(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        application_id: str | None = None,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
        http_client: httpx.Client | None = None,
        dry_run: bool = False,
        user_agent: str = "fiddler-neomundi",
    ) -> None:
        self._application_id = application_id
        self._dry_run = bool(dry_run)
        self._owns_client = http_client is None
        if http_client is not None:
            self._client: httpx.Client | None = http_client
        elif base_url:
            headers = {"user-agent": user_agent, "content-type": "application/json"}
            if api_key:
                headers["authorization"] = f"Bearer {api_key}"
            self._client = httpx.Client(
                base_url=base_url.rstrip("/"),
                headers=headers,
                timeout=timeout,
                transport=transport,
            )
        else:
            self._client = None
        self._outcomes: list[WriteOutcome] = []

    def close(self) -> None:
        if self._client is not None and self._owns_client:
            self._client.close()

    def __enter__(self) -> FiddlerScoreWriter:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @property
    def outcomes(self) -> list[WriteOutcome]:
        return list(self._outcomes)

    @property
    def last_outcome(self) -> WriteOutcome | None:
        return self._outcomes[-1] if self._outcomes else None

    def write(
        self,
        result: Any,
        span_id: str | None = None,
        *,
        application_id: str | None = None,
    ) -> WriteOutcome:
        """Write one measurement's signals onto one Fiddler span.

        ``result`` is a :class:`neomundi.GovernResult`, or a
        :class:`fiddler_neomundi.measure.MeasureOutcome`, from which both the
        result and the span id are read.
        """
        try:
            return self._write(result, span_id, application_id=application_id)
        except Exception as exc:  # noqa: BLE001 -- criterion 3: nothing escapes
            outcome = WriteOutcome(
                status=NOT_WRITTEN_TRANSPORT_ERROR,
                span_id=span_id or "",
                reason="the writer failed; Fiddler and the caller were not affected",
                error_type=type(exc).__name__,
            )
            self._outcomes.append(outcome)
            return outcome

    def _write(
        self, result: Any, span_id: str | None, *, application_id: str | None
    ) -> WriteOutcome:
        govern_result, resolved_span = _resolve(result, span_id)
        if govern_result is None or not resolved_span:
            outcome = WriteOutcome(
                status=NOT_WRITTEN_UNSUPPORTED_INPUT,
                span_id=resolved_span or "",
                reason=(
                    "no NeoMundi measurement and Fiddler span id could be read from "
                    "this input; nothing was written and nothing was invented"
                ),
            )
            self._outcomes.append(outcome)
            return outcome

        planned, written, withheld = plan_scores(govern_result, resolved_span)
        request_id = getattr(govern_result, "request_id", None)
        app_id = application_id or self._application_id

        if self._dry_run:
            outcome = WriteOutcome(
                status=NOT_WRITTEN_DRY_RUN,
                span_id=resolved_span,
                request_id=request_id,
                planned=planned,
                signals_written=written,
                signals_withheld=withheld,
                reason="dry_run=True: the rows were built and none was sent",
            )
            self._outcomes.append(outcome)
            return outcome

        if self._client is None or not app_id:
            outcome = WriteOutcome(
                status=NOT_WRITTEN_NOT_CONFIGURED,
                span_id=resolved_span,
                request_id=request_id,
                planned=planned,
                signals_written=written,
                signals_withheld=withheld,
                reason="no Fiddler address, key or application_id was given",
            )
            self._outcomes.append(outcome)
            return outcome

        if not planned:
            outcome = WriteOutcome(
                status=NOT_WRITTEN_NOTHING_TO_WRITE,
                span_id=resolved_span,
                request_id=request_id,
                signals_withheld=withheld,
                reason="no row survived the withholding rule",
            )
            self._outcomes.append(outcome)
            return outcome

        created = 0
        errors: list[str] = []
        for batch in _batched(planned, MAX_SCORES_PER_BULK):
            payload = {
                "application_id": app_id,
                "scores": [score.as_payload() for score in batch],
            }
            try:
                response = self._client.post(SCORES_BULK_PATH, json=payload)
            except Exception as exc:  # noqa: BLE001
                outcome = WriteOutcome(
                    status=NOT_WRITTEN_TRANSPORT_ERROR,
                    span_id=resolved_span,
                    request_id=request_id,
                    planned=planned,
                    signals_written=written,
                    signals_withheld=withheld,
                    created=created,
                    reason="Fiddler could not be reached; the caller was not affected",
                    error_type=type(exc).__name__,
                )
                self._outcomes.append(outcome)
                return outcome
            if response.status_code >= 400:
                outcome = WriteOutcome(
                    status=NOT_WRITTEN_HTTP_ERROR,
                    span_id=resolved_span,
                    request_id=request_id,
                    planned=planned,
                    signals_written=written,
                    signals_withheld=withheld,
                    created=created,
                    reason=f"{response.status_code}: Fiddler refused the scores",
                    http_status=response.status_code,
                )
                self._outcomes.append(outcome)
                return outcome
            body: Any
            try:
                body = response.json()
            except Exception:  # noqa: BLE001
                body = {}
            data = body.get("data") if isinstance(body, Mapping) else None
            if isinstance(data, Mapping):
                count = data.get("created")
                if isinstance(count, int) and not isinstance(count, bool):
                    created += count
                raw_errors = data.get("errors")
                if isinstance(raw_errors, Sequence) and not isinstance(raw_errors, (str, bytes)):
                    for entry in raw_errors:
                        if isinstance(entry, Mapping):
                            errors.append(str(entry.get("message") or entry))

        # 🔴 The bulk endpoint always answers 200, even when every item failed.
        # `created` and `errors` are the only truth about what landed.
        outcome = WriteOutcome(
            status=WRITTEN if created > 0 else NOT_WRITTEN_NOTHING_TO_WRITE,
            span_id=resolved_span,
            request_id=request_id,
            planned=planned,
            signals_written=written,
            signals_withheld=withheld,
            created=created,
            item_errors=tuple(errors),
            reason=(
                None if created > 0 else "Fiddler answered 200 and created nothing; see item_errors"
            ),
        )
        self._outcomes.append(outcome)
        return outcome


def _resolve(result: Any, span_id: str | None) -> tuple[GovernResult | None, str | None]:
    """Read a GovernResult and a span id out of whatever the caller passed."""
    inner = getattr(result, "result", None)
    if inner is not None and hasattr(inner, "measurement_state"):
        return inner, span_id or getattr(result, "span_id", None)
    if hasattr(result, "measurement_state"):
        return result, span_id
    return None, span_id or getattr(result, "span_id", None)


def _batched(items: Sequence[PlannedScore], size: int) -> list[Sequence[PlannedScore]]:
    return [items[i : i + size] for i in range(0, len(items), size)]

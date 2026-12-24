"""Submission side: a thin, configurable client of the NeoMundi SDK.

This module implements no measurement contract of its own -- it is a
client of `neomundi.NeoMundiClient`, exactly as every other connector in
`neomundi-integrations` is a client of the NeoMundi SDK rather than a
reimplementation of it. `base_url` is the one knob that lets this connector
point at NeoMundi's hosted API today and, later, at a local
`neomundi-autonomous-engine` endpoint once that project's layer 7 exposes
one speaking the same contract -- see docs/ARCHITECTURE_DECISION.md §5.
No mode flag is needed: NeoMundiClient already takes base_url + api_key
with no default, by design, so retargeting is a configuration change.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Protocol

from opengatellm_neomundi.models import UsageRow


class _GovernResult(Protocol):
    request_id: str


class _NeoMundiClientLike(Protocol):
    def govern(self, **kwargs) -> _GovernResult: ...


@dataclass(frozen=True, slots=True)
class SubmissionResult:
    """Outcome of attempting to submit one UsageRow."""

    row_id: int
    submitted: bool
    request_id: str | None
    reason: str | None  # set when submitted is False


class MeasurementSink:
    """Translates an OpenGateLLM `usage` row into one NeoMundi observation.

    Never estimates a missing value: a row with no token count is refused
    (see `refusals` in INTEGRATION.yaml), never submitted with an invented
    zero.
    """

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        timeout_s: float = 30.0,
        client_factory: Callable[[], AbstractContextManager[_NeoMundiClientLike]] | None = None,
    ) -> None:
        self._base_url = base_url
        self._api_key = api_key
        self._timeout_s = timeout_s
        if client_factory is None:

            def client_factory() -> AbstractContextManager[_NeoMundiClientLike]:
                from neomundi import (
                    NeoMundiClient,  # imported lazily: tests inject a fake factory instead
                )

                return NeoMundiClient(
                    api_key=self._api_key, base_url=self._base_url, timeout=self._timeout_s
                )

        self._client_factory = client_factory

    def submit(self, row: UsageRow) -> SubmissionResult:
        if not row.has_token_usage:
            return SubmissionResult(
                row_id=row.id,
                submitted=False,
                request_id=None,
                reason="no_token_usage_reported_by_provider",
            )

        # latency unit: CONFIRMED milliseconds, 2026-12-24, against a real
        # self-hosted instance -- 5 real requests measured client-side at
        # 2.23s/2.86s/6.62s/8.83s/9.06s read back from `usage.latency` as
        # 2234/2857/6623/8825/9063. No conversion needed; a previous
        # revision of this file wrongly multiplied by 1000 on the
        # unverified assumption of seconds -- see
        # docs/ARCHITECTURE_DECISION.md §2 and QUALIFICATION_PLAN.md for
        # the correction record.
        latency_ms = row.latency

        with self._client_factory() as client:
            # Deliberately no llm_prompt / llm_response: OpenGateLLM never
            # makes content available to this connector (LIMITATIONS.md §1).
            # Every call here is therefore structurally measurement_incomplete
            # on the semantic signals -- by design, not a per-call defect.
            result = client.govern(
                token_count=row.total_tokens,
                latency_ms=latency_ms,
                cost=row.cost,
                model_name=row.provider_model_name,
            )

        return SubmissionResult(
            row_id=row.id,
            submitted=True,
            request_id=result.request_id,
            reason=None,
        )

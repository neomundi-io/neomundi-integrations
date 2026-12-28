"""The attachment point: one recorder per analysed interaction.

    analysis = read_analysis(result, scale=FOUR_LEVELS, text=answer)
    recorder = ContentSafetyRecorder(submit=False)   # no key, no socket
    print(recorder.record(analysis).prepared)

🔴 **Azure decides. NeoMundi records the decision in a form that still
means something later.** The severity travels as `metadata`, never as a
measured signal; nothing here blocks, filters or alters anything.

Two facts travel with every payload, because Azure's response carries
neither and both change what a stored severity means:

* **the scale** — a severity is 0/2/4/6 or 0..7 depending on a request
  parameter the response does not echo;
* **whether a zero can be trusted** — `haltOnBlocklistHit` stops harm
  analysis, and no field says it happened.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any, Protocol

from azure_content_safety_neomundi.models import AnalysisResult, Outcome
from azure_content_safety_neomundi.version import __version__


class _GovernResult(Protocol):
    request_id: str


class _NeoMundiClientLike(Protocol):
    def govern(self, **kwargs: Any) -> _GovernResult: ...


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ContentSafetyRecorder:
    """Turns an analysed interaction into at most one NeoMundi observation.

    Parameters
    ----------
    submit:
        `False` by default: opens no socket and bills nothing, while still
        building `Outcome.prepared`.
    include_content:
        `False` by default. What Content Safety analyses is production
        traffic — a real user's prompt, or a real model's answer to one.
    sample_rate:
        Deterministic in the analysed text, so a sampled interaction is
        reproducible rather than a coin flip.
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
        self._metadata.setdefault("connector", f"azure-content-safety-neomundi {__version__}")
        self._client_factory = client_factory
        self.outcomes: list[Outcome] = []

    # -- the public gesture --------------------------------------------------

    def record(self, analysis: AnalysisResult) -> Outcome:
        """Read one analysed interaction and report. Never raises."""
        try:
            outcome = self._record(analysis)
        except Exception as exc:  # noqa: BLE001 - nothing escapes to the host
            outcome = Outcome(
                status="error",
                reason="connector_failed_without_touching_the_host",
                error_type=type(exc).__name__,
            )
        self.outcomes.append(outcome)
        return outcome

    # -- internals -----------------------------------------------------------

    def _record(self, analysis: AnalysisResult) -> Outcome:
        prepared = self._prepare(analysis)

        if not analysis.text:
            return Outcome(
                status="not_submitted",
                reason="nothing_analysed_was_recorded_by_the_caller",
                prepared=prepared,
                analysis=analysis,
            )

        if not self._sampled(analysis):
            return Outcome(
                status="not_submitted",
                reason="excluded_by_sampling",
                prepared=prepared,
                analysis=analysis,
            )

        if not self._submit:
            return Outcome(
                status="not_submitted_local_only",
                reason="submit_is_false",
                prepared=prepared,
                analysis=analysis,
            )

        with self._client() as client:
            result = client.govern(**self._body(analysis))

        return Outcome(
            status="submitted",
            submitted=True,
            request_id=getattr(result, "request_id", None),
            prepared=prepared,
            analysis=analysis,
            measurement_version=self._measurement_version(result),
        )

    def _sampled(self, analysis: AnalysisResult) -> bool:
        if self._sample_rate >= 1.0:
            return True
        if self._sample_rate <= 0.0:
            return False
        bucket = int(_sha256(analysis.text or "")[:8], 16) / 0xFFFFFFFF
        return bucket < self._sample_rate

    def _facts(self, analysis: AnalysisResult) -> dict[str, Any]:
        return {
            # 🔴 The scale, first, because without it every severity below
            # is an integer rather than a level.
            "acs_scale": analysis.scale,
            "acs_scale_is_known": analysis.scale_is_known,
            "acs_severities": {c.category: c.severity for c in analysis.categories},
            "acs_bands": {c.category: c.band for c in analysis.categories if c.band is not None}
            or None,
            "acs_max_severity": analysis.max_severity,
            "acs_flagged_categories": list(analysis.flagged_categories),
            # 🔴 The second fact Azure's response cannot give.
            "acs_blocklist_matched": analysis.blocklist_matched,
            "acs_blocklist_names": sorted(
                {h.blocklist_name for h in analysis.blocklist_hits if h.blocklist_name}
            )
            if analysis.blocklist_matched is not None
            else None,
            # ⚠ Deliberately NOT the matched terms: a blocklist item is an
            # organisation's own policy content, and often the sensitive
            # string itself. Names and ids only.
            "acs_blocklist_item_ids": [h.item_id for h in analysis.blocklist_hits if h.item_id]
            if analysis.blocklist_matched is not None
            else None,
            "acs_zeros_are_trustworthy": analysis.zeros_are_trustworthy,
            "acs_halt_on_blocklist_hit": analysis.halt_on_blocklist_hit,
            "acs_api_version": analysis.api_version,
        }

    def _prepare(self, analysis: AnalysisResult) -> dict[str, Any]:
        prepared: dict[str, Any] = {
            **self._facts(analysis),
            "text_length": len(analysis.text or "") or None,
            "content_included": self._include_content,
            # Named rather than omitted: Azure publishes no usage of any
            # kind for an analysis.
            "token_count": None,
            "token_count_absent_because": "Azure AI Content Safety reports no usage",
            "latency_ms": None,
            "latency_absent_because": "Azure AI Content Safety reports no duration",
        }
        warnings: list[str] = []
        if not analysis.scale_is_known:
            warnings.append(
                "the caller did not declare an output type, so every severity here is "
                "an integer on an unknown scale -- 4 is 'medium' under FourSeverityLevels "
                "and something else under EightSeverityLevels"
            )
        if analysis.blocklist_matched is None:
            warnings.append("blocklist result unavailable. A missing result cannot rule out a hit.")
        elif not analysis.zeros_are_trustworthy:
            warnings.append(
                "a blocklist matched and haltOnBlocklistHit was not declared false, so "
                "harm analysis may never have run -- a severity of 0 below may mean "
                "'not analysed' rather than 'clean', and Azure publishes no field to tell"
            )
        if warnings:
            prepared["warnings"] = warnings
        return prepared

    def _body(self, analysis: AnalysisResult) -> dict[str, Any]:
        metadata = dict(self._metadata)
        # 🔴 Azure's verdict as context. Crossing it with a measurement is
        # an analyst's act under a written protocol, never this code's.
        metadata.update(self._facts(analysis))

        body: dict[str, Any] = {"metadata": metadata}
        if self._include_content:
            body["llm_response"] = analysis.text
        else:
            body["response_length"] = len(analysis.text or "") or None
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

    # -- reporting -----------------------------------------------------------

    def summary(self) -> str:
        """One readable paragraph about what this recorder saw."""
        total = len(self.outcomes)
        submitted = sum(1 for o in self.outcomes if o.submitted)
        unscaled = sum(
            1 for o in self.outcomes if o.analysis is not None and not o.analysis.scale_is_known
        )
        untrusted = sum(
            1
            for o in self.outcomes
            if o.analysis is not None and not o.analysis.zeros_are_trustworthy
        )
        return (
            f"{total} analysis/analyses read, {submitted} submitted. "
            f"{unscaled} carried severities on an UNDECLARED scale, and in {untrusted} a "
            f"severity of 0 may mean 'not analysed' rather than 'clean'."
        )

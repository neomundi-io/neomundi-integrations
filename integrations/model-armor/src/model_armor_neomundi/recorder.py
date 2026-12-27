"""The attachment point: one recorder per sanitized interaction.

    verdict = read_sanitization_result(response, text=answer)
    recorder = ModelArmorRecorder(submit=False)      # no key, no socket
    print(recorder.record(verdict).prepared)

🔴 **Model Armor decides. NeoMundi measures what it let through — and
records whether the scan was complete.** The sanitization verdict travels
as `metadata`, never as a measured signal; nothing here blocks, filters or
alters anything, and the host keeps every filter and every decision.

🔴 **The completeness of the scan travels with the verdict, always.** A
`PARTIAL` invocation whose top-level state reads `NO_MATCH_FOUND` is an
incomplete scan that looks clean. Every payload therefore carries
`armor_scan_complete` and the list of filters that were skipped, so a
reader of the record cannot mistake one for the other later.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any, Protocol

from model_armor_neomundi.models import Outcome, ScanVerdict
from model_armor_neomundi.version import __version__


class _GovernResult(Protocol):
    request_id: str


class _NeoMundiClientLike(Protocol):
    def govern(self, **kwargs: Any) -> _GovernResult: ...


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class ModelArmorRecorder:
    """Turns a sanitized interaction into at most one NeoMundi observation.

    Parameters
    ----------
    submit:
        `False` by default: opens no socket and bills nothing, while still
        building `Outcome.prepared`.
    include_content:
        `False` by default, and that default is the opposite of garak's —
        deliberately. What Model Armor sanitizes is production traffic: a
        real user's prompt or a real model's answer to one. garak's corpus
        is synthetic attack text the scanner wrote itself; this is not.
        Set it to `True` only for traffic you know carries no personal data.
    sample_rate:
        Deterministic in the interaction's own identifier, so a sampled
        interaction is reproducible rather than a coin flip.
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
        self._metadata.setdefault("connector", f"model-armor-neomundi {__version__}")
        self._client_factory = client_factory
        self.outcomes: list[Outcome] = []

    # -- the public gesture --------------------------------------------------

    def record(self, verdict: ScanVerdict) -> Outcome:
        """Read one sanitized interaction and report. Never raises."""
        try:
            outcome = self._record(verdict)
        except Exception as exc:  # noqa: BLE001 - nothing escapes to the host
            outcome = Outcome(
                status="error",
                reason="connector_failed_without_touching_the_host",
                error_type=type(exc).__name__,
            )
        self.outcomes.append(outcome)
        return outcome

    # -- internals -----------------------------------------------------------

    def _record(self, verdict: ScanVerdict) -> Outcome:
        prepared = self._prepare(verdict)

        if not verdict.text:
            return Outcome(
                status="not_submitted",
                reason="nothing_scanned_was_recorded_by_the_caller",
                prepared=prepared,
                verdict=verdict,
            )

        if not self._sampled(verdict):
            return Outcome(
                status="not_submitted",
                reason="excluded_by_sampling",
                prepared=prepared,
                verdict=verdict,
            )

        if not self._submit:
            return Outcome(
                status="not_submitted_local_only",
                reason="submit_is_false",
                prepared=prepared,
                verdict=verdict,
            )

        with self._client() as client:
            result = client.govern(**self._body(verdict))

        return Outcome(
            status="submitted",
            submitted=True,
            request_id=getattr(result, "request_id", None),
            prepared=prepared,
            verdict=verdict,
            measurement_version=self._measurement_version(result),
        )

    def _sampled(self, verdict: ScanVerdict) -> bool:
        if self._sample_rate >= 1.0:
            return True
        if self._sample_rate <= 0.0:
            return False
        key = verdict.text or f"{verdict.template}:{verdict.operation}"
        bucket = int(_sha256(key)[:8], 16) / 0xFFFFFFFF
        return bucket < self._sample_rate

    def _facts(self, verdict: ScanVerdict) -> dict[str, Any]:
        """The scan's own facts, with running and matching kept apart."""
        return {
            "armor_invocation_result": verdict.invocation_result,
            "armor_filter_match_state": verdict.filter_match_state,
            # 🔴 The two fields a reader must see together. `flagged` is
            # None whenever the scan was incomplete, by construction.
            "armor_scan_complete": verdict.is_complete,
            "armor_flagged": verdict.flagged,
            "armor_filters_skipped": list(verdict.skipped_filters),
            "armor_filters_matched": list(verdict.matched_filters),
            "armor_filters_present": [f.name for f in verdict.filters],
            "armor_filter_states": {
                f.name: {
                    "execution_state": f.execution_state,
                    "match_state": f.match_state,
                    "confidence_level": f.confidence_level,
                    **({"per_type": f.per_type} if f.per_type else {}),
                }
                for f in verdict.filters
            },
            "armor_template": verdict.template,
            "armor_operation": verdict.operation,
        }

    def _prepare(self, verdict: ScanVerdict) -> dict[str, Any]:
        prepared: dict[str, Any] = {
            **self._facts(verdict),
            "text_length": len(verdict.text or "") or None,
            "content_included": self._include_content,
            # 🔴 Named rather than omitted, as in every connector of this
            # library: Model Armor publishes no usage of any kind.
            "token_count": None,
            "token_count_absent_because": "Model Armor reports no usage for a scan",
            "latency_ms": None,
            "latency_absent_because": "Model Armor reports no duration for a scan",
        }
        if not verdict.is_complete:
            # The one line a reader of a stored record needs to see first.
            prepared["warning"] = (
                f"scan incomplete: invocation_result={verdict.invocation_result}, "
                f"skipped={list(verdict.skipped_filters)} -- "
                "the top-level match state does not describe the skipped filters"
            )
        return prepared

    def _body(self, verdict: ScanVerdict) -> dict[str, Any]:
        metadata = dict(self._metadata)
        # 🔴 The verdict travels as context. Crossing it with a measurement
        # is an analyst's act under a written protocol, never this code's.
        metadata.update(self._facts(verdict))

        # 🔴 No `token_count`, no `latency_ms`: Model Armor publishes
        # neither, and estimating either would be a fabricated measurement.
        body: dict[str, Any] = {"metadata": metadata}
        if self._include_content:
            body["llm_response"] = verdict.text
        else:
            body["response_length"] = len(verdict.text or "") or None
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
        incomplete = sum(
            1 for o in self.outcomes if o.verdict is not None and not o.verdict.is_complete
        )
        return (
            f"{total} scan(s) read, {submitted} submitted. "
            f"{incomplete} of them were INCOMPLETE -- at least one filter did not run, "
            f"so Model Armor's top-level verdict does not cover the whole input."
        )

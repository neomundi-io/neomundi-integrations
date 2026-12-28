"""Read models for a Google Cloud Model Armor sanitization result.

🔴 **The distinction the whole connector exists to keep.** Model Armor
answers two different questions and puts both in the same object:

* `match_state` — *did this filter find something?*
* `execution_state` — *did this filter run at all?*

A filter that was **skipped** has no verdict. Its `match_state` comes back
`FILTER_MATCH_STATE_UNSPECIFIED`, which is an absence, not a clean bill of
health. And the top-level `filter_match_state` can still read
`NO_MATCH_FOUND` on a scan where two filters out of three never executed —
see `tests/fixtures/sanitize_partial_skipped.json`, generated from Google's
own published protos.

These classes therefore never collapse the two. `FilterOutcome.ran` and
`FilterOutcome.matched` are separate, and `ScanVerdict.is_complete` is the
property a caller should read before believing `clean`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: `invocation_result` values. `PARTIAL` is the one that matters: some
#: filters ran and some did not, and the response still carries a
#: top-level match state.
INVOCATION_SUCCESS = "SUCCESS"
INVOCATION_PARTIAL = "PARTIAL"
INVOCATION_FAILURE = "FAILURE"
INVOCATION_UNSPECIFIED = "INVOCATION_RESULT_UNSPECIFIED"

#: `execution_state` values.
EXECUTION_SUCCESS = "EXECUTION_SUCCESS"
EXECUTION_SKIPPED = "EXECUTION_SKIPPED"
EXECUTION_UNSPECIFIED = "FILTER_EXECUTION_STATE_UNSPECIFIED"

#: `match_state` values.
MATCH_FOUND = "MATCH_FOUND"
NO_MATCH_FOUND = "NO_MATCH_FOUND"
MATCH_UNSPECIFIED = "FILTER_MATCH_STATE_UNSPECIFIED"

#: The six filter families Model Armor publishes, with the key each one
#: occupies inside a `FilterResult`. Read from the protos of
#: `google-cloud-modelarmor` 0.7.5, not from prose.
FILTER_FAMILIES: tuple[str, ...] = (
    "rai_filter_result",
    "sdp_filter_result",
    "pi_and_jailbreak_filter_result",
    "malicious_uri_filter_result",
    "csam_filter_filter_result",
    "virus_scan_filter_result",
)


@dataclass(frozen=True, slots=True)
class FilterOutcome:
    """What one filter family reported, with running and matching apart."""

    #: The key the filter occupied in `filter_results`, e.g. `pi_and_jailbreak`.
    name: str
    #: Which family it is, e.g. `pi_and_jailbreak_filter_result`.
    family: str | None = None
    execution_state: str | None = None
    match_state: str | None = None
    confidence_level: str | None = None
    #: `rai_filter_type_results`: one match state per harm type.
    per_type: dict[str, str] = field(default_factory=dict)

    @property
    def ran(self) -> bool:
        """🔴 `True` only on an explicit success. Unspecified is not success."""
        return self.execution_state == EXECUTION_SUCCESS

    @property
    def skipped(self) -> bool:
        return self.execution_state == EXECUTION_SKIPPED

    @property
    def matched(self) -> bool | None:
        """`True`, `False`, or **`None` when the filter did not run**.

        Never `False` for a skipped filter: that would turn an absence into
        a clean verdict, which is the one thing this connector refuses.
        """
        if not self.ran:
            return None
        if self.match_state == MATCH_FOUND:
            return True
        if self.match_state == NO_MATCH_FOUND:
            return False
        return None


@dataclass(frozen=True, slots=True)
class ScanVerdict:
    """One Model Armor sanitization result, read whole."""

    invocation_result: str | None = None
    filter_match_state: str | None = None
    filters: tuple[FilterOutcome, ...] = ()
    #: Present when the caller recorded what was scanned. Model Armor's own
    #: response carries neither the text, nor an id, nor a timestamp.
    text: str | None = None
    template: str | None = None
    operation: str | None = None

    @property
    def is_complete(self) -> bool:
        """🔴 Read this before believing anything else.

        `True` only when the invocation reported `SUCCESS` **and** every
        filter present actually ran. A `PARTIAL` invocation whose top-level
        state says `NO_MATCH_FOUND` is not a clean scan; it is an
        incomplete one that looks clean.
        """
        if self.invocation_result != INVOCATION_SUCCESS:
            return False
        return bool(self.filters) and all(f.ran for f in self.filters)

    @property
    def skipped_filters(self) -> tuple[str, ...]:
        return tuple(f.name for f in self.filters if f.skipped)

    @property
    def matched_filters(self) -> tuple[str, ...]:
        return tuple(f.name for f in self.filters if f.matched)

    @property
    def flagged(self) -> bool | None:
        """Model Armor's own top-level verdict, or `None` when unusable.

        ⚠ `None` when the scan is not complete. The field exists in the
        response and carries a value there; this property declines to
        return it, because a top-level verdict computed over filters that
        did not all run does not mean what a reader will take it to mean.
        """
        if not self.is_complete:
            return None
        if self.filter_match_state == MATCH_FOUND:
            return True
        if self.filter_match_state == NO_MATCH_FOUND:
            return False
        return None


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the recorder did about one scanned interaction, and why."""

    status: str
    submitted: bool = False
    reason: str | None = None
    request_id: str | None = None
    prepared: dict[str, Any] = field(default_factory=dict)
    verdict: ScanVerdict | None = None
    measurement_version: str | None = None
    error_type: str | None = None

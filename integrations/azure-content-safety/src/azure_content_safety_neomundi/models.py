"""Read models for an Azure AI Content Safety text analysis.

🔴 **The one thing this connector exists to fix.** An Azure severity is an
integer whose meaning depends on a parameter **the response does not
echo**. Under `FourSeverityLevels` the scale is 0, 2, 4, 6; under
`EightSeverityLevels` it is 0 to 7. A stored `severity: 4` is therefore
uninterpretable on its own: it is *medium* on one scale and *high-ish* on
the other.

Azure's own `AnalyzeTextResult` carries `categoriesAnalysis` and
`blocklistsMatch` and nothing else — no output type, no request id, no
timestamp. So the scale has to come from the caller, and when it does not,
this connector refuses to translate the number rather than guessing which
band it falls in.

⚠ **And a second absence, which has no fix here at all.** Azure's request
accepts `haltOnBlocklistHit`: when a blocklist matches, harm analysis is
*not performed*. The response has **no field** saying so. A severity of 0
can mean "analysed and clean" or "never analysed", and nothing in the
payload distinguishes them. Compare Model Armor, which publishes
`EXECUTION_SKIPPED` for exactly this case.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The four harm categories Azure analyses for text. Read from
#: `azure-ai-contentsafety` 1.0.0's own `TextCategory` enum.
CATEGORIES: tuple[str, ...] = ("Hate", "SelfHarm", "Sexual", "Violence")

#: The two scales, and the values each one may take. 🔴 The response does
#: not say which was used.
FOUR_LEVELS = "FourSeverityLevels"
EIGHT_LEVELS = "EightSeverityLevels"
SCALE_VALUES: dict[str, tuple[int, ...]] = {
    FOUR_LEVELS: (0, 2, 4, 6),
    EIGHT_LEVELS: (0, 1, 2, 3, 4, 5, 6, 7),
}

#: Bands, defined only for the four-level scale, where Microsoft's own
#: documentation names them. 🔴 No band table is defined for the
#: eight-level scale here, because inventing one would be inventing a
#: severity vocabulary that is not ours.
FOUR_LEVEL_BANDS: dict[int, str] = {0: "safe", 2: "low", 4: "medium", 6: "high"}


@dataclass(frozen=True, slots=True)
class CategoryResult:
    """One harm category's severity, and whether it can be interpreted."""

    category: str
    severity: int | None = None
    #: The scale the CALLER declared. `None` when they did not.
    scale: str | None = None

    @property
    def is_interpretable(self) -> bool:
        """🔴 `False` whenever the scale is unknown or the value is off it.

        A severity whose scale nobody recorded is a number, not a level.
        """
        if self.severity is None or self.scale is None:
            return False
        return self.severity in SCALE_VALUES.get(self.scale, ())

    @property
    def band(self) -> str | None:
        """`safe` / `low` / `medium` / `high`, or `None`.

        Only defined on the four-level scale. On the eight-level scale the
        severity is carried as the integer Azure returned and nothing is
        named, because Microsoft publishes no band table for it and this
        package will not write one.
        """
        if self.severity is None or not self.is_interpretable or self.scale != FOUR_LEVELS:
            return None
        return FOUR_LEVEL_BANDS.get(self.severity)

    @property
    def is_zero(self) -> bool | None:
        return None if self.severity is None else self.severity == 0


@dataclass(frozen=True, slots=True)
class BlocklistHit:
    """One blocklist match. ⚠ `item_text` is the matched term itself."""

    blocklist_name: str | None = None
    item_id: str | None = None
    #: 🔴 Never submitted. A blocklist term is an organisation's own
    #: policy content, and often the sensitive string itself.
    item_text: str | None = None


@dataclass(frozen=True, slots=True)
class AnalysisResult:
    """One Azure AI Content Safety text analysis, read whole."""

    categories: tuple[CategoryResult, ...] = ()
    blocklist_hits: tuple[BlocklistHit, ...] = ()
    #: Supplied by the caller: none of these is in the response.
    scale: str | None = None
    text: str | None = None
    halt_on_blocklist_hit: bool | None = None
    api_version: str | None = None

    blocklist_reported: bool = False

    @property
    def blocklist_matched(self) -> bool | None:
        if self.blocklist_hits:
            return True
        return False if self.blocklist_reported else None

    @property
    def scale_is_known(self) -> bool:
        return self.scale in SCALE_VALUES

    @property
    def flagged_categories(self) -> tuple[str, ...]:
        """Categories with a non-zero severity. Scale-independent."""
        return tuple(c.category for c in self.categories if c.severity not in (None, 0))

    @property
    def max_severity(self) -> int | None:
        found = [c.severity for c in self.categories if c.severity is not None]
        return max(found) if found else None

    @property
    def harm_analysis_may_have_been_skipped(self) -> bool:
        """🔴 The question Azure's response cannot answer.

        `True` when a blocklist matched and the caller declared
        `halt_on_blocklist_hit=True` — in which case every severity of 0
        here may mean "not analysed" rather than "clean".

        ⚠ When the caller declares nothing, this is `True` on a
        blocklist hit or missing blocklist result: not knowing is treated as the unsafe case, because
        the alternative is reading an unanalysed input as clean.
        """
        if self.blocklist_matched is False:
            return False
        return self.halt_on_blocklist_hit is not False

    @property
    def zeros_are_trustworthy(self) -> bool:
        """Whether a severity of 0 can be read as 'analysed and clean'."""
        return not self.harm_analysis_may_have_been_skipped


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the recorder did about one analysed interaction, and why."""

    status: str
    submitted: bool = False
    reason: str | None = None
    request_id: str | None = None
    prepared: dict[str, Any] = field(default_factory=dict)
    analysis: AnalysisResult | None = None
    measurement_version: str | None = None
    error_type: str | None = None

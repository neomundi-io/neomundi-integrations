"""NeoMundi measurement connector for Google Cloud Model Armor.

Read-only, after the fact: it reads the `SanitizationResult` a Model Armor
call already produced and turns the interaction that was scanned into at
most one NeoMundi observation. It never calls Model Armor and never
imports its SDK.

    from model_armor_neomundi import ModelArmorRecorder, read_sanitization_result

    verdict = read_sanitization_result(response, text=answer)
    recorder = ModelArmorRecorder(submit=False)     # no key, no socket
    print(recorder.record(verdict).prepared)

🔴 Model Armor answers *did a filter find something?* and *did a filter
run at all?* -- and a `PARTIAL` invocation can report `NO_MATCH_FOUND` at
the top while two filters never executed. This connector keeps the two
apart everywhere, and `ScanVerdict.flagged` returns `None` rather than
`False` whenever the scan was incomplete.
"""

from model_armor_neomundi.models import (
    EXECUTION_SKIPPED,
    EXECUTION_SUCCESS,
    FILTER_FAMILIES,
    INVOCATION_FAILURE,
    INVOCATION_PARTIAL,
    INVOCATION_SUCCESS,
    MATCH_FOUND,
    NO_MATCH_FOUND,
    FilterOutcome,
    Outcome,
    ScanVerdict,
)
from model_armor_neomundi.read import read_sanitization_result
from model_armor_neomundi.recorder import ModelArmorRecorder
from model_armor_neomundi.version import __version__

__all__ = [
    "EXECUTION_SKIPPED",
    "EXECUTION_SUCCESS",
    "FILTER_FAMILIES",
    "INVOCATION_FAILURE",
    "INVOCATION_PARTIAL",
    "INVOCATION_SUCCESS",
    "MATCH_FOUND",
    "NO_MATCH_FOUND",
    "FilterOutcome",
    "ModelArmorRecorder",
    "Outcome",
    "ScanVerdict",
    "__version__",
    "read_sanitization_result",
]

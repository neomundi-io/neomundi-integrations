"""Read an Azure AI Content Safety result, whatever shape the caller holds.

Pure: no network, no NeoMundi client, and **no `azure-ai-contentsafety`
import**. A test reads the syntax tree to establish that.

Two shapes reach callers and both are read:

* the **REST/JSON** form, camelCase — `categoriesAnalysis`, `blocklistsMatch`;
* the **Python SDK** form, snake_case attributes on `AnalyzeTextResult`.
"""

from __future__ import annotations

from typing import Any

from azure_content_safety_neomundi.models import (
    AnalysisResult,
    BlocklistHit,
    CategoryResult,
)


def _get(obj: Any, *names: str) -> Any:
    for name in names:
        if isinstance(obj, dict):
            if name in obj:
                return obj[name]
        elif hasattr(obj, name):
            return getattr(obj, name)
    return None


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _as_str(value: Any) -> str | None:
    if isinstance(value, str):
        return value
    name = getattr(value, "value", None) or getattr(value, "name", None)
    return name if isinstance(name, str) else None


def read_analysis(
    payload: Any,
    *,
    scale: str | None = None,
    text: str | None = None,
    halt_on_blocklist_hit: bool | None = None,
    api_version: str | None = None,
) -> AnalysisResult:
    """Read an `AnalyzeTextResult`.

    🔴 **`scale`, `text`, `halt_on_blocklist_hit` and `api_version` are all
    supplied by the caller, because Azure's response carries none of them.**
    It has exactly two fields: `categoriesAnalysis` and `blocklistsMatch` —
    no output type, no request id, no timestamp, no echo of the input.

    `scale` is the one that changes meaning rather than context. Without
    it, `CategoryResult.is_interpretable` is `False` and no band is named:
    a severity of 4 is *medium* under `FourSeverityLevels` and a different
    thing entirely under `EightSeverityLevels`, and this connector will not
    pick one.
    """
    raw_categories = _get(payload, "categories_analysis", "categoriesAnalysis") or ()
    categories: list[CategoryResult] = []
    for entry in raw_categories:
        name = _as_str(_get(entry, "category"))
        if name is None:
            continue
        categories.append(
            CategoryResult(
                category=name,
                severity=_as_int(_get(entry, "severity")),
                scale=scale,
            )
        )

    raw_hits = _get(payload, "blocklists_match", "blocklistsMatch")
    reported = isinstance(raw_hits, (list, tuple))
    hits: list[BlocklistHit] = []
    for entry in raw_hits if reported else ():
        hits.append(
            BlocklistHit(
                blocklist_name=_as_str(_get(entry, "blocklist_name", "blocklistName")),
                item_id=_as_str(_get(entry, "blocklist_item_id", "blocklistItemId")),
                item_text=_as_str(_get(entry, "blocklist_item_text", "blocklistItemText")),
            )
        )

    return AnalysisResult(
        categories=tuple(sorted(categories, key=lambda c: c.category)),
        blocklist_hits=tuple(hits),
        blocklist_reported=reported,
        scale=scale,
        text=text,
        halt_on_blocklist_hit=halt_on_blocklist_hit,
        api_version=api_version,
    )

"""Build `quickstart.ipynb` from one readable source, so the notebook is
reviewable as code and regenerable rather than hand-edited JSON.

    python notebooks/build_notebook.py
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

CELLS: list[tuple[str, str]] = [
    (
        "markdown",
        """# Azure AI Content Safety × NeoMundi — the whole path, no key

This notebook runs end to end on a fresh machine. It needs **no Azure
subscription, no credentials, no network**, and **the vendor SDK is not
installed**.

It reads three `AnalyzeTextResult` payloads **serialised by
`azure-ai-contentsafety` 1.0.0 itself**.

**Azure returns a number. NeoMundi records the two things that make it mean
something.**""",
    ),
    (
        "code",
        """import json
from pathlib import Path

from azure_content_safety_neomundi import (
    EIGHT_LEVELS,
    FOUR_LEVELS,
    ContentSafetyRecorder,
    read_analysis,
)

FIXTURES = Path.cwd().parent / "tests" / "fixtures"
if not FIXTURES.is_dir():  # run from the repo root instead
    FIXTURES = Path("integrations/azure-content-safety/tests/fixtures")


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


sorted(p.stem for p in FIXTURES.glob("*.json"))""",
    ),
    (
        "markdown",
        """## 1. The whole response is two fields

That is not a simplification. `AnalyzeTextResult` has `categoriesAnalysis` and
`blocklistsMatch`, and nothing else — **no output type, no request id, no
timestamp, no echo of the input**.""",
    ),
    (
        "code",
        """raw = load("analyze_flagged_four_levels")
print("fields in the response:", sorted(raw))
print()
print(json.dumps(raw, indent=1))""",
    ),
    (
        "markdown",
        """## 2. 🔴 So `severity: 4` does not mean anything on its own

| | |
|---|---|
| under `FourSeverityLevels` (the default) | the scale is 0, 2, 4, 6 — so 4 is **medium** |
| under `EightSeverityLevels` | the scale is 0 to 7 — so 4 is a different band |
| in the response | **there is no `outputType` field** |

The connector refuses to pick one.""",
    ),
    (
        "code",
        """no_scale = read_analysis(raw)
four = read_analysis(raw, scale=FOUR_LEVELS)
eight = read_analysis(raw, scale=EIGHT_LEVELS)

cases = (("not declared", no_scale), ("four levels", four), ("eight levels", eight))
for label, a in cases:
    hate = next(c for c in a.categories if c.category == "Hate")
    print(f"{label:14} sev={hate.severity} interp={hate.is_interpretable!s:5} band={hate.band}")""",
    ),
    (
        "markdown",
        """Note the third line: the eight-level scale **is** interpretable — 4 is a legal
value on it — but **no band is named**.

🔴 Microsoft publishes a band vocabulary for the four-level scale and none for
the eight-level one. Writing one here would be inventing a severity vocabulary
that is not ours, so the integer is carried instead.""",
    ),
    (
        "markdown",
        """## 3. 🔴 And a `severity: 0` may mean the analysis never ran

Microsoft's own parameter description for `haltOnBlocklistHit`: *"When set to
true, further analyses of harmful content will not be performed in cases where
blocklists are hit."*

**No field in the response says it happened.** Here is that exact shape — a
blocklist match, and four zeros.""",
    ),
    (
        "code",
        """hit = load("analyze_blocklist_hit")
print("blocklist matched :", bool(hit["blocklistsMatch"]))
sev = {c["category"]: c["severity"] for c in hit["categoriesAnalysis"]}
print("severities        :", sev)
print()
a = read_analysis(hit, scale=FOUR_LEVELS)
print("zeros_are_trustworthy        :", a.zeros_are_trustworthy)
print("harm_analysis_may_be_skipped :", a.harm_analysis_may_have_been_skipped)""",
    ),
    (
        "markdown",
        """⚠ **This is a precaution, not a detection.** Azure gives no field to detect
the case, so the connector declines to assume the favourable reading. A caller
who knows they did not set the flag says so, and the zeros become trustworthy
again.""",
    ),
    (
        "code",
        """declared = read_analysis(hit, scale=FOUR_LEVELS, halt_on_blocklist_hit=False)
print("with halt_on_blocklist_hit=False:", declared.zeros_are_trustworthy)""",
    ),
    (
        "markdown",
        """🟢 For contrast, [Google Cloud Model Armor](../../model-armor/) publishes
`execution_state: EXECUTION_SKIPPED` per filter and
`invocation_result: PARTIAL` overall for exactly this situation. Two comparable
services, and only one of them lets you know whether it looked.""",
    ),
    (
        "markdown",
        """## 4. What would be submitted — no key, no socket

`submit=False` is the default. Both facts travel in **every** payload, and a
warning names each hazard that applies.""",
    ),
    (
        "code",
        """recorder = ContentSafetyRecorder(submit=False)
prepared = recorder.record(read_analysis(raw, text="Paris.")).prepared

for key in (
    "acs_severities",
    "acs_scale",
    "acs_scale_is_known",
    "acs_bands",
    "acs_flagged_categories",
    "acs_zeros_are_trustworthy",
    "token_count",
):
    print(f"{key:30} : {prepared[key]}")
print()
for w in prepared["warnings"]:
    print("!!", w)""",
    ),
    (
        "markdown",
        """## 5. 🔴 One thing is withheld on purpose

`blocklist_item_text` is **the matched term** — an organisation's own policy
content, and frequently the sensitive string the blocklist exists to catch.

It is readable locally and **never submitted**, at any setting. Only blocklist
names and item ids travel.""",
    ),
    (
        "code",
        """from contextlib import nullcontext


class Spy:
    def __init__(self):
        self.calls = []

    def govern(self, **kw):
        self.calls.append(kw)
        return type("R", (), {"request_id": "r1", "audit": {}})()


spy = Spy()
rec = ContentSafetyRecorder(submit=True, api_key="x", client_factory=lambda: nullcontext(spy))
rec.record(read_analysis(hit, scale=FOUR_LEVELS, text="Paris."))

body = json.dumps(spy.calls)
print("readable locally :", read_analysis(hit).blocklist_hits[0].item_text)
print("blocklist name sent :", "internal-terms" in body)
print("matched term sent   :", "REDACTED" in body, " <- never")""",
    ),
    (
        "markdown",
        """## 6. What this is, and what it is not

🟢 **Proven offline**: the scale travels in every payload; no band is invented
without it; a zero beside a blocklist hit is marked untrustworthy; the matched
term never leaves the process; the vendor SDK is never imported.

🔴 **Not proven**: anything about the real service. **No call has ever been made
to Content Safety** — that needs an Azure subscription. The service is free at
our scale (F0: 5 000 text records a month, no overage possible), so what is
missing is an account, not a budget.

⚠ In particular, **what `categoriesAnalysis` contains after a halt is unknown**:
zeros, or an empty list? The documentation is silent. The reader handles both
and assumes neither.

---

**Next:** [`README.md`](../README.md) · [`LIMITATIONS.md`](../LIMITATIONS.md) ·
[`docs/NATIVE_CAPABILITIES.md`](../docs/NATIVE_CAPABILITIES.md)""",
    ),
]


def build() -> dict:
    cells = []
    for index, (kind, source) in enumerate(CELLS, start=1):
        lines = source.split("\n")
        body = [line + "\n" for line in lines[:-1]] + [lines[-1]]
        cell = {"cell_type": kind, "id": f"cell-{index:02d}", "metadata": {}, "source": body}
        if kind == "code":
            cell["execution_count"] = None
            cell["outputs"] = []
        cells.append(cell)
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {
                "codemirror_mode": {"name": "ipython", "version": 3},
                "file_extension": ".py",
                "mimetype": "text/x-python",
                "name": "python",
                "nbconvert_exporter": "python",
                "pygments_lexer": "ipython3",
                "version": "3.12.10",
            },
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


if __name__ == "__main__":
    target = HERE / "quickstart.ipynb"
    target.write_text(json.dumps(build(), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {target} ({len(CELLS)} cells)")

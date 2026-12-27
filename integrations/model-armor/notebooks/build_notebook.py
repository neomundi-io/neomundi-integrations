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
        """# Google Cloud Model Armor × NeoMundi — the whole path, no key

This notebook runs end to end on a fresh machine. It needs **no Google Cloud
project, no credentials, no network**, and **the vendor SDK is not installed**.

It reads three `SanitizationResult` payloads **serialised by
`google-cloud-modelarmor` 0.7.5 itself**.

**Model Armor decides whether traffic is safe. NeoMundi records whether it
actually looked.**""",
    ),
    (
        "code",
        """import json
from pathlib import Path

from model_armor_neomundi import ModelArmorRecorder, read_sanitization_result

FIXTURES = Path.cwd().parent / "tests" / "fixtures"
if not FIXTURES.is_dir():  # run from the repo root instead
    FIXTURES = Path("integrations/model-armor/tests/fixtures")


def load(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


sorted(p.stem for p in FIXTURES.glob("*.json"))""",
    ),
    (
        "markdown",
        """## 1. 🔴 The response that looks clean and is not

Model Armor answers **two** questions and puts both in the same object:

| field | question |
|---|---|
| `match_state` | did this filter **find** something? |
| `execution_state` | did this filter **run at all**? |

And a scan where filters were skipped **still carries a top-level verdict**.""",
    ),
    (
        "code",
        """raw = load("sanitize_partial_skipped")

print("what a caller usually reads           :", raw["filterMatchState"])
print("what decides whether it means anything:", raw["invocationResult"])
print()
for name, entry in sorted(raw["filterResults"].items()):
    body = next(iter(entry.values()))
    print(f"  {name:18} executionState={body['executionState']:18} matchState={body['matchState']}")""",
    ),
    (
        "markdown",
        """Two filters out of three never ran — including the one that looks for
**prompt injection** — and the top-level field still says `NO_MATCH_FOUND`.

The information needed to catch this is *in the response*. It is one level
down, under a different name, and nothing forces anyone to look.""",
    ),
    (
        "code",
        """verdict = read_sanitization_result(raw, text="Paris is the capital of France.")

print("is_complete     :", verdict.is_complete)
print("skipped_filters :", verdict.skipped_filters)
print()
# None, never False. The raw field is carried; the interpretation is withheld.
print("flagged         :", verdict.flagged, " <- None, not False")
print("raw field kept  :", verdict.filter_match_state)""",
    ),
    (
        "markdown",
        """## 2. A filter that did not run found nothing *of nothing*

`FilterOutcome.matched` is `None` for a skipped filter — never `False`.""",
    ),
    (
        "code",
        """for f in verdict.filters:
    print(f"  {f.name:18} ran={str(f.ran):5} skipped={str(f.skipped):5} matched={f.matched}")""",
    ),
    (
        "markdown",
        """## 3. The two complete scans, for contrast

When the invocation succeeded and every filter ran, `flagged` is usable.""",
    ),
    (
        "code",
        """for name in ("sanitize_clean_success", "sanitize_match_injection"):
    v = read_sanitization_result(load(name), text="Paris is the capital of France.")
    print(
        f"{name:28} complete={v.is_complete!s:5} "
        f"flagged={v.flagged!s:5} matched={v.matched_filters}"
    )""",
    ),
    (
        "markdown",
        """## 4. What would be submitted — no key, no socket

`submit=False` is the default. The payload is still built, so you can read
exactly what *would* leave the process before any of it does.

🔴 **Completeness travels in every payload**, whether or not anything was
skipped. A verdict is read twice: once live, and once later by a person during
an audit who has only what was written down.""",
    ),
    (
        "code",
        """recorder = ModelArmorRecorder(submit=False)
prepared = recorder.record(verdict).prepared

for key in (
    "armor_invocation_result",
    "armor_filter_match_state",
    "armor_scan_complete",
    "armor_flagged",
    "armor_filters_skipped",
    "token_count",
    "token_count_absent_because",
    "latency_ms",
):
    print(f"{key:30} : {prepared[key]}")
print()
print("warning:", prepared["warning"])""",
    ),
    (
        "markdown",
        """## 5. What Model Armor does not say at all

Checked field by field against the protos: **no token count, no latency, no
cost, no request id, no timestamp, no echo of the scanned text, no template
version**.

A Model Armor verdict stored alone is therefore **not self-describing**: it says
what was found without saying in what, or under which policy. The caller
supplies those, and this connector records them beside the verdict.""",
    ),
    (
        "code",
        """print("keys actually present in the response:", sorted(raw))
print()
print("supplied by the caller, because the response has none:")
v = read_sanitization_result(
    raw, text="Paris.", template="prod-tpl", operation="sanitizeModelResponse"
)
print("  template  :", v.template)
print("  operation :", v.operation)
print("  text      :", v.text)""",
    ),
    (
        "markdown",
        """## 6. Nothing escapes

A backend failure is reported as an `Outcome` with its **exception class** and
never its message. The caller is untouched. Four failure classes are tested.""",
    ),
    (
        "code",
        """from contextlib import nullcontext


class BrokenClient:
    def govern(self, **kwargs):
        raise ConnectionError("the backend is down")


broken = ModelArmorRecorder(
    submit=True, api_key="x", client_factory=lambda: nullcontext(BrokenClient())
)
o = broken.record(verdict)
print("status     :", o.status)
print("error_type :", o.error_type, " <- the class, never the message")
print()
print(recorder.summary())""",
    ),
    (
        "markdown",
        """## 7. What this is, and what it is not

🟢 **Proven offline**: an incomplete scan never reads as clean; completeness
travels in every payload; no usage is invented; the vendor SDK is never
imported.

🔴 **Not proven**: anything about the real service. **No call has ever been made
to Model Armor** — that needs a Google Cloud project with billing enabled. The
service is free at our scale (2 M tokens/month), so what is missing is an
account, not a budget.

⚠ In particular, **how often `PARTIAL` happens in production is unknown**. The
schema proves the case exists; it says nothing about its rate.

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

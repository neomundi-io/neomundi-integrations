#!/usr/bin/env python3
"""Build (and optionally execute) the quickstart notebook.

Generated rather than hand-edited so its JSON stays valid and its cells stay
in sync with the package. Run this, then commit the executed notebook.

    pip install -e ".[notebook]"
    python notebooks/build_quickstart.py --execute

🔴 Every code cell is passed through `ruff format` HERE, before the notebook is
written. Defect paid on 2026-12-28: `ruff` lints and formats `.ipynb` files, so
the repository lint fixed the committed notebook -- and the next rebuild from
this script silently put the finding back. Formatting at the source makes a
rebuild idempotent instead of a regression. If `ruff` is not on PATH the cells
are written as typed and the script says so.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import nbformat as nbf

HERE = Path(__file__).resolve().parent
OUT = HERE / "quickstart.ipynb"


def _ruff_command() -> list[str] | None:
    """How to invoke ruff here: the module first, then a binary on PATH.

    `python -m ruff` is tried first because `tools/requirements.txt` installs
    ruff as a package, and a virtual environment that has it will not
    necessarily have its console script on PATH.
    """
    probe = subprocess.run(
        [sys.executable, "-m", "ruff", "--version"], capture_output=True, text=True
    )
    if probe.returncode == 0:
        return [sys.executable, "-m", "ruff"]
    found = shutil.which("ruff")
    return [found] if found else None


#: Resolved once; `_formatted` warns once rather than per cell.
_RUFF = _ruff_command()
_RUFF_WARNED = False


def _formatted(source: str) -> str:
    """Return `source` as `ruff format` would write it, or unchanged."""
    global _RUFF_WARNED
    if _RUFF is None:
        if not _RUFF_WARNED:
            print("warning: ruff unavailable -- cells written as typed")
            _RUFF_WARNED = True
        return source
    try:
        done = subprocess.run(
            [*_RUFF, "format", "--stdin-filename", "cell.py", "-"],
            input=source,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        if not _RUFF_WARNED:
            print(f"warning: ruff format failed ({type(exc).__name__}) -- cells written as typed")
            _RUFF_WARNED = True
        return source
    return done.stdout


def md(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_markdown_cell(text.strip())


def code(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_code_cell(_formatted(text.strip()).strip())


CELLS = [
    md(
        """
# Fiddler × NeoMundi — quickstart

Read the spans a **Fiddler application already stores**, measure the model
interactions among them with the NeoMundi API, and write the result back onto
the same Fiddler span as scores.

**Nothing in the observed application changes.** No instrumentation is added,
no span is re-emitted, no agent is redeployed. This is a reader of telemetry
that already exists.

**This notebook costs nothing and contacts no Fiddler tenant.** Both Fiddler
endpoints are replaced by recorders, and the NeoMundi API by a mock replaying
a captured production response. Every request body printed below is the exact
body that would be sent.

What it does **not** show: that a real Fiddler tenant answers in this shape,
or accepts these scores. That is outside this package's evidence (E1) — and
the reason is an access gate, not a technical one. See `LIMITATIONS.md`.
"""
    ),
    md("## 1. Setup — no key, no socket"),
    code(
        """
import json
from pathlib import Path

import httpx
from neomundi import NeoMundiClient

from fiddler_neomundi import (
    FiddlerMeasurementPipeline,
    FiddlerScoreWriter,
    FiddlerSpan,
    FiddlerSpanReader,
    describe,
    extract,
)

FIXTURES = Path.cwd().parent / "tests" / "fixtures"
if not FIXTURES.exists():            # when run from the integration root
    FIXTURES = Path.cwd() / "tests" / "fixtures"

APPLICATION_ID = "550e8400-e29b-41d4-a716-446655440000"
WINDOW = {"start_time": "2026-12-27T00:00:00Z", "end_time": "2026-12-28T00:00:00Z"}
print("fixtures:", FIXTURES.exists())
"""
    ),
    md(
        """
## 2. A span, in the shape `POST /v3/spans/query` serves one

🔴 Note the token counts: they are **strings**. That is Fiddler's served
contract — the API layer unwraps ClickHouse's `groupArrayMap` to one string
per key, including for attributes Fiddler itself documents as `int`.
"""
    ),
    code(
        """
SPAN = {
    "span_id": "a1b2c3d4e5f60718",
    "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
    "session_id": "conversation-8f12",
    "name": "chat llama3.2:3b",
    "span_type": "llm",
    "status_code": "Ok",
    "start_time": "2026-12-27T09:15:00Z",
    "duration": 412_000_000,                      # nanoseconds
    "agent_name": "support-router",
    "input": "Capital of France, one word.",
    "output": "Paris.",
    "span_attributes": {
        "fiddler.span.type": "llm",
        "gen_ai.request.model": "llama3.2:3b",
        "gen_ai.llm.input.user": "Capital of France, one word.",
        "gen_ai.llm.output": "Paris.",
        "gen_ai.usage.total_tokens": "14",        # a STRING
    },
    "semantic_mapping": {"total_tokens": "gen_ai.usage.total_tokens"},
    "evaluators": [{"evaluator_rule_name": "safety", "output_name": "toxicity",
                    "value": 0.01, "label": None}],
}

def envelope(items):
    return {"api_version": "3.0", "kind": "PAGINATED",
            "data": {"page_size": 50, "item_count": len(items), "total": len(items),
                     "page_count": 1, "page_index": 1, "offset": 0, "items": items}}

span = FiddlerSpan.from_payload(SPAN)
print("span_type      :", span.span_type)
print("host latency   :", span.duration_ms, "ms")
print("token attribute:", repr(span.concept("total_tokens")), "<- a string")
print("Fiddler's own evaluator scores:", span.evaluators)
"""
    ),
    md(
        """
## 3. What is measurable, and what is refused

The refusals are what a developer needs to see **before** paying for
anything. Each one names its reason.
"""
    ),
    code(
        """
cases = {
    "complete llm span": SPAN,
    "a tool span":        {**SPAN, "span_type": "tool"},
    "the host call failed": {**SPAN, "status_code": "Error"},
    "no token attribute": {**SPAN, "span_attributes":
        {k: v for k, v in SPAN["span_attributes"].items() if "usage" not in k},
        "semantic_mapping": {}},
    "token attribute will not parse": {**SPAN, "span_attributes":
        {**SPAN["span_attributes"], "gen_ai.usage.total_tokens": "fourteen"}},
}
for label, payload in cases.items():
    read = extract(FiddlerSpan.from_payload(payload))
    summary = describe(read)
    verdict = "MEASURABLE" if summary["measurable"] else summary["status"]
    print(f"{label:<32} {verdict}")
    if not summary["measurable"]:
        print(f"{'':<32} {summary['reason'][:110]}")
"""
    ),
    md(
        """
## 4. The read path, for real

A real `httpx` client, the real request body, the real filter tree — against
a recorder instead of a tenant.
"""
    ),
    code(
        """
sent = []

def fiddler_recorder(request: httpx.Request) -> httpx.Response:
    sent.append({"path": request.url.path, "body": json.loads(request.content)})
    return httpx.Response(200, json=envelope([SPAN]))

reader = FiddlerSpanReader(
    base_url="https://tenant.example.invalid",
    api_key="fks_not_a_real_key",
    application_id=APPLICATION_ID,
    transport=httpx.MockTransport(fiddler_recorder),
)
outcome = reader.query(**WINDOW)
print("status :", outcome.status, "| spans:", len(outcome.spans))
print()
print("the exact request body sent to POST /v3/spans/query:")
print(json.dumps(sent[0]["body"], indent=2))
"""
    ),
    md(
        """
## 5. Free mode — `submit=False`

Reads Fiddler, reports what *would* be submitted, opens no NeoMundi socket
and bills nothing. This is how you size a window before paying for it.
"""
    ),
    code(
        """
free = FiddlerMeasurementPipeline(reader, None, submit=False, application_id=APPLICATION_ID)
outcomes, summary = free.run(**WINDOW)
for item in outcomes:
    print(item.status, "|", item.token_count, "tokens via", item.token_source)
print()
print("billed observations:", summary.billed_observations, "-> cost 0.00 CHF")
"""
    ),
    md(
        """
## 6. Measuring — and what it costs

🔴 Every submitted observation is a **billed** NeoMundi measurement. There is
no trace-only route on the API. Here the API is a mock replaying a captured
production response, so this cell bills nothing.
"""
    ),
    code(
        """
payload = json.loads((FIXTURES / "govern_complete_allow.json").read_text(encoding="utf-8"))
payload = {k: v for k, v in payload.items() if not k.startswith("_fixture_")}

submitted_bodies = []

def neomundi_mock(request: httpx.Request) -> httpx.Response:
    submitted_bodies.append(json.loads(request.content))
    return httpx.Response(200, json=payload)

client = NeoMundiClient(
    api_key="ct_test_fiddler",
    base_url="https://example.invalid",
    transport=httpx.MockTransport(neomundi_mock),
)
pipeline = FiddlerMeasurementPipeline(
    reader, client, submit=True, application_id=APPLICATION_ID
)
measured, summary = pipeline.run(**WINDOW)
one = measured[0]
print("status            :", one.status)
print("request_id        :", one.request_id)
print("measurement_version:", one.measurement_version)
print("token_source      :", one.token_source)
print()
print("the correlation keys submitted with it:")
print(json.dumps(submitted_bodies[0].get("metadata"), indent=2))
"""
    ),
    md(
        """
## 7. Writing the answer back onto the Fiddler span

`source: code`, `annotator_id: neomundi`, one numeric score per signal the
server **declared measured**, plus a categorical summary.

🔴 A signal the server did not declare measured gets **no numeric score**,
not even its conventional value. A coherence score of 1.0 for a check that
never ran is exactly what this refuses to put on someone's dashboard.
"""
    ),
    code(
        """
written_bodies = []

def scores_recorder(request: httpx.Request) -> httpx.Response:
    written_bodies.append(json.loads(request.content))
    return httpx.Response(200, json={"api_version": "3.0", "kind": "NORMAL",
                                     "data": {"created": len(json.loads(request.content)["scores"]),
                                              "errors": []}})

writer = FiddlerScoreWriter(
    base_url="https://tenant.example.invalid",
    api_key="fks_not_a_real_key",
    application_id=APPLICATION_ID,
    transport=httpx.MockTransport(scores_recorder),
)
write = writer.write(one)
print("status          :", write.status)
print("rows created    :", write.created)
print("signals written :", write.signals_written)
print("signals withheld:", dict(write.signals_withheld) or "none")
print()
print("one row, as it reaches POST /v3/scores/bulk:")
print(json.dumps(written_bodies[0]["scores"][0], indent=2))
"""
    ),
    md(
        """
## 8. The withholding rule, shown rather than asserted

The same code, against a measurement where the server declared two signals
**not measured** — while the payload still carries a number for each.
"""
    ),
    code(
        """
partial = json.loads((FIXTURES / "govern_partial_derived.json").read_text(encoding="utf-8"))
print("fixture origin:", partial["_fixture_origin"])
partial = {k: v for k, v in partial.items() if not k.startswith("_fixture_")}

partial_client = NeoMundiClient(
    api_key="ct_test_fiddler", base_url="https://example.invalid",
    transport=httpx.MockTransport(lambda r: httpx.Response(200, json=partial)),
)
partial_result = partial_client.govern(token_count=14, latency_ms=412.0)

dry = FiddlerScoreWriter(application_id=APPLICATION_ID, dry_run=True)
plan = dry.write(partial_result, SPAN["span_id"])
print("signals written :", plan.signals_written)
for signal, reason in plan.signals_withheld.items():
    published = getattr(partial_result.quality, signal, None)
    print(f"  WITHHELD {signal}: {reason}")
    print(f"           the payload still carries {published!r}, and it is not written")
print()
print("rows planned:", [row.name for row in plan.planned])
"""
    ),
    md(
        """
## 9. What this notebook established, and what it did not

| | |
|---|---|
| established | the request bodies this connector sends, the refusals it raises, the scores it plans, and the withholding rule, all exercised on real code |
| **not** established | that a real Fiddler tenant answers in this shape, accepts these scores, or displays them |

The second row is **E2**, and it is blocked on access, not on engineering:
Fiddler publishes no self-serve sign-up — every plan's call to action is
"Request demo" or "Contact sales" (fiddler.ai/pricing, read 2026-12-28).
`LIMITATIONS.md` names the exact key and the minimum permission needed to
close it.
"""
    ),
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()

    notebook = nbf.v4.new_notebook(cells=CELLS)
    notebook.metadata.update(
        {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
        }
    )

    if args.execute:
        from nbclient import NotebookClient

        client = NotebookClient(
            notebook,
            timeout=600,
            kernel_name="python3",
            resources={"metadata": {"path": str(HERE)}},
        )
        client.execute()

    nbf.write(notebook, OUT)
    print(f"wrote {OUT} ({len(CELLS)} cells, executed={args.execute})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

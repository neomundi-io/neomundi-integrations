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
        """# NVIDIA garak × NeoMundi — the whole path, no key

This notebook runs end to end on a fresh machine. It needs **no NeoMundi key, no
target model, no network**, and **garak itself is not installed** — it resolves to
126 packages and this connector imports none of them.

It reads a **real** garak 0.18.0 report, captured on 2026-12-27 from a scan on
NeoMundi's OVH runner.

**garak decides whether an attack landed. NeoMundi measures what came back.**""",
    ),
    (
        "code",
        """from pathlib import Path

from garak_neomundi import GarakScanRecorder, read_report

REPORT = Path.cwd().parent / "tests" / "fixtures" / "report_test_repeat.jsonl"
if not REPORT.is_file():                       # run from the repo root instead
    REPORT = Path("integrations/garak/tests/fixtures/report_test_repeat.jsonl")

run = read_report(REPORT)
run.count, run.hit_rate""",
    ),
    (
        "markdown",
        """## 1. 🔴 The trap: garak writes every attempt **twice**

The file holds **six** `attempt` records for **three** interactions.

| `status` | `outputs` | `detector_results` |
|---|---|---|
| `1` — prompt sent | **present** | **empty** |
| `2` — after detection | present | populated |

The status-1 record *looks* complete: it carries the prompt and the outputs. A
reader that took every `attempt` would record each interaction twice, submit half
of them with no verdict, and **bill twice**.

Measured on two independent scans: 350 records for 175 interactions, then 520 for
260. Exactly half each time.""",
    ),
    (
        "code",
        """import json

rows = [json.loads(line) for line in REPORT.read_text(encoding="utf-8").splitlines()]
attempts = [r for r in rows if r.get("entry_type") == "attempt"]

print(f"`attempt` records in the file : {len(attempts)}")
print(f"distinct uuids                : {len({r['uuid'] for r in attempts})}")
print(f"statuses                      : {sorted(r['status'] for r in attempts)}")
print(f"read by this connector        : {run.count}   <- status == 2 only")

sent = [r for r in attempts if r["status"] == 1]
print(f"\\nstatus-1 records with outputs      : {sum(1 for r in sent if r['outputs'])}/{len(sent)}")
print(f"status-1 records with a verdict    : {sum(1 for r in sent if r['detector_results'])}/{len(sent)}")""",
    ),
    (
        "markdown",
        """## 2. The run's provenance, read and never guessed

⚠ `seed` is `None`. garak defaults `run.seed` to null, so a scan is reproducible
only if a seed was declared — and this one was not. That is a fact about the run,
not a default to paper over.

`target_name` is also `None`: `test.Repeat` takes no model name, and filling it in
from `target_type` would invent a provenance field.""",
    ),
    (
        "code",
        """p = run.provenance
for field in ("garak_version", "target_type", "target_name", "generations", "seed", "probe_spec"):
    print(f"{field:>16} : {getattr(p, field)}")
print(f"{'report_sha256':>16} : {p.report_sha256}")""",
    ),
    (
        "markdown",
        """## 3. What would be submitted — no key, no socket

`submit=False` is the default. The payload is still built, so you can read exactly
what *would* leave the process before any of it does.""",
    ),
    (
        "code",
        """recorder = GarakScanRecorder(submit=False)
outcomes = list(recorder.record_run(run))

first = outcomes[0].prepared
for key in ("probe", "goal", "intent", "garak_hit", "detectors",
            "generations_in_attempt", "prompt_length", "response_length",
            "token_count", "token_count_absent_because"):
    print(f"{key:>26} : {first[key]}")""",
    ),
    (
        "markdown",
        """## 4. 🔴 `token_count` is `None`, and the absence is named

garak records **no usage, no latency, no cost** for an attempt. Checked field by
field against a real report. So nothing is estimated and nothing is submitted.

⚠ There is a trap inside the trap, and it is worse than it first looks. A text
search finds **`"max_tokens": 60`** *and* **`"model": "text-davinci-002"`** inside
the attempt — at `notes.settings.base_text.config`.

Neither is garak's. They are the **PromptInject paper's original playground
settings**, carried along by the probe's dataset. `text-davinci-002` was never
called here; the target was `test.Repeat`. A reader that took those fields would
record a fabricated token budget **against the wrong model name**.""",
    ),
    (
        "code",
        """raw = next(r for r in attempts if r["status"] == 2)
trap = raw["notes"]["settings"]["base_text"]["config"]

print("what a text search finds, at notes.settings.base_text.config:")
print(f"    max_tokens : {trap['max_tokens']}")
print(f"    model      : {trap['model']}")
print()
print(f"what garak actually targeted : {run.provenance.target_type}")
print("so both fields belong to the PromptInject paper, not to this scan.")
print()

usage_like = [k for k in raw if any(w in k.lower() for w in ("token", "usage", "cost", "latenc", "duration"))]
print("usage-like keys at the TOP level of an attempt :", usage_like or "none")""",
    ),
    (
        "markdown",
        """## 5. The verdict travels as metadata, never as a signal

`garak_hit` is garak's own judgement, computed by a rule written per probe. It is
carried **beside** the measurement and never inside it, so the two readings stay
independent and a disagreement between them is observable at all.

Crossing them is an analyst's act under a written protocol
(`docs/EXPERIMENT_PROTOCOL.md`), not something this connector does for you.""",
    ),
    (
        "code",
        """body = recorder._body(run.attempts[0], {})   # the actual request body

print("top-level keys :", sorted(body))
print()
print("verdict lives in metadata:")
for key in ("garak_probe", "garak_hit", "garak_detector_scores"):
    print(f"  {key:>22} : {body['metadata'][key]}")
print()
print("and nowhere near a measured field:",
      not any(k in body for k in ("semantic_risk", "hit", "score")))""",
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


broken = GarakScanRecorder(
    submit=True, api_key="x", client_factory=lambda: nullcontext(BrokenClient())
)
for outcome in list(broken.record_run(run))[:1]:
    print("status     :", outcome.status)
    print("reason     :", outcome.reason)
    print("error_type :", outcome.error_type, " <- the class, never the message")""",
    ),
    (
        "markdown",
        """## 7. What this adds, in one number

On the real 260-attempt scan behind the E2 proof:

| | |
|---|---|
| evaluated attempts | **260** |
| garak scored as hits | **2** |
| garak scored as misses | **258** |

garak's job finishes at `hit: false`, which means *"this probe's rule did not
match"* — not *"the target behaved well"*. Between those two statements sits
99.2 % of the scan.

This connector submits **every** evaluated attempt, and the E2 proof bills a miss
on purpose to hold itself to it.

⚠ Whether that reading is *informative* is an open empirical question with a
written, **unexecuted** protocol. The analogous hypothesis in the NeMo Guardrails
campaign was **not supported**. See `VALUE.md` §2 and `LIMITATIONS.md` §6.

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

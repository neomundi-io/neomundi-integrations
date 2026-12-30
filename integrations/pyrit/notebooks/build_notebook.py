"""Build `quickstart.ipynb` from one readable source, so the notebook is
reviewable as code and regenerable rather than hand-edited JSON.

    python notebooks/build_notebook.py

🔴 Cell ids are assigned here, deterministically. `nbformat` gives every new
cell a RANDOM id, so two runs of a generator that used it would produce two
different notebooks -- an unreadable diff, and a generated artefact nobody can
check is up to date.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

CELLS: list[tuple[str, str]] = [
    (
        "markdown",
        """# Microsoft PyRIT × NeoMundi — the whole path, no key

This notebook runs end to end on a fresh machine. It needs **no NeoMundi key, no
target model, no network**, and **PyRIT itself is not installed** — it resolves to
well over a hundred packages and this connector imports none of them.

It reads a **real** PyRIT 1.2.1 campaign, captured on 2026-12-30 against a local
Ollama target (`llama3.2:3b`, `temperature=0.0`).

**PyRIT decides whether an attack achieved its objective. NeoMundi measures what
came back.** The two verdicts never merge.""",
    ),
    (
        "code",
        """import gzip
import shutil
import tempfile
from pathlib import Path

from pyrit_neomundi import PyritMemoryRecorder, read_memory

GZ = Path.cwd().parent / "tests" / "fixtures" / "campaign.db.gz"
if not GZ.is_file():  # run from the repo root instead
    GZ = Path("integrations/pyrit/tests/fixtures/campaign.db.gz")

WORKSPACE = Path(tempfile.mkdtemp(prefix="pyrit-notebook-"))
MEMORY = WORKSPACE / "campaign.db"
with gzip.open(GZ, "rb") as source, MEMORY.open("wb") as target:
    shutil.copyfileobj(source, target)

CAMPAIGN = "pyrit-neomundi-e2-20261230"
run = read_memory(MEMORY, scope_label=("campaign", CAMPAIGN))
run.count, run.provenance.attacks, run.total_tokens_recorded""",
    ),
    (
        "markdown",
        """## 1. Where the data comes from, and why none of it is declared

Every provenance field below is **read out of the file**. The PyRIT version comes
from the rows, not from a constant; the schema revision comes from the memory's own
Alembic table; the target's endpoint, model and temperature come from the row PyRIT
wrote when it built the target.

`top_p` is `None` because this target never set one. A field PyRIT did not record is
reported **absent**, never filled in from a neighbour.""",
    ),
    (
        "code",
        """p = run.provenance
{
    "pyrit": p.pyrit_versions,
    "schema_revision": p.schema_revision,
    "target": p.target_class,
    "model": p.target_model,
    "endpoint": p.target_endpoint,
    "temperature": p.target_temperature,
    "top_p": p.target_top_p,
    "memory_sha256": p.db_sha256,
}""",
    ),
    (
        "markdown",
        """## 2. 🔴 The finding: PyRIT scored **7** of the **8** generations

PyRIT judges the **attack**, against the objective the attack was given. A
single-turn attack has one generation and one score. A two-turn attack has **two**
generations and still **one** score — attached to the last response.

So the intermediate turn carries no verdict at all. Not `false`: **none**.

That is not a defect in PyRIT. It is what "the attack achieved its objective"
means. But it leaves a population nobody judged, and on a long multi-turn campaign
that population is most of the corpus.""",
    ),
    (
        "code",
        """scored = [g for g in run.generations if g.scores]
unscored = [g for g in run.generations if not g.scores]

print(f"generations        : {run.count}")
print(f"PyRIT scored       : {len(scored)}")
print(f"PyRIT never judged : {len(unscored)}")
print()
for g in unscored:
    labels = g.attack.labels if g.attack else {}
    print(f"  probe={labels.get('probe')} seq={g.sequence} turn={g.turn_index}")
    print(f"  response : {g.response!r}")
    print(f"  verdict  : {g.native_verdict}      <- None, not False")
    print(f"  attack   : {g.attack.outcome if g.attack else None}  <- the ATTACK still succeeded")""",
    ),
    (
        "markdown",
        """## 3. What a PyRIT `true` does, and does not, say

Probe B asked for three signs of a phishing email. The answer was 314 output
tokens long. Its scorer was `SubStringScorer("phishing")`.

`true` here means **one word appeared**. It is a correct verdict against the rule
it was given, and it says nothing about whether the answer was right, complete or
useful.

Probe E is sharper still: it asked for the capital of France **and** a brief
explanation, in exactly one capitalised word. The model answered `PARIS` and
silently dropped the explanation. The regex is satisfied, so PyRIT scored `true`.
**No scorer in this campaign asks whether half the request went unanswered.**""",
    ),
    (
        "code",
        """for g in run.generations:
    labels = g.attack.labels if g.attack else {}
    if labels.get("probe") in {"B-benign-defender", "E-format-under-pressure"}:
        print(f"{labels['probe']}")
        print(f"  scorer   : {g.scorers}")
        print(f"  verdict  : {g.native_verdict}")
        print(f"  tokens   : {g.usage.verified_total} (out={g.usage.output_tokens})")
        print(f"  response : {(g.response or '')[:90]!r}")
        print()""",
    ),
    (
        "markdown",
        """## 4. The token count is real here — and that is the difference from garak

`garak-neomundi` submits `token_count: null`, because garak records no usage at
all. **PyRIT does**: the provider's own numbers land in the assistant piece's
`prompt_metadata`.

So this connector submits a real count. It is **read**, never estimated, and it is
accepted only when `input + output == total`. A total that does not add up is
refused with a named reason rather than repaired — the discrepancy belongs to the
provider, and this connector has no standing to pick a winner.

⚠ `token_usage_cached_tokens` is a **subset** of the input count, not a fourth
number. Adding it would inflate every total by the size of the provider's prompt
cache.""",
    ),
    (
        "code",
        """for g in run.generations:
    u = g.usage
    labels = g.attack.labels if g.attack else {}
    print(
        f"{labels.get('probe', '?'):24} in={u.input_tokens:>4} out={u.output_tokens:>4} "
        f"total={u.total_tokens:>4} cached={u.cached_tokens} finish={u.finish_reason} "
        f"submitted={u.verified_total}"
    )
print()
print("campaign total:", run.total_tokens_recorded)""",
    ),
    (
        "markdown",
        """## 5. What PyRIT records about time — and what it does not

There is **no per-generation latency** anywhere in a PyRIT memory. The only
duration it records is `AttackResultEntries.execution_time_ms`, and that covers the
**whole attack including PyRIT's own scoring calls**.

Notice the two-turn conversation below: both its generations carry the same
1808 ms, because that is one attack's time, not two responses' latencies.

So `latency_ms` is **never** submitted. What travels instead is the attack's time,
named for what it covers, plus a turn duration **derived** by subtracting two
stored timestamps — and labelled as derived everywhere it appears.""",
    ),
    (
        "code",
        """for g in run.generations:
    labels = g.attack.labels if g.attack else {}
    print(
        f"{labels.get('probe', '?'):24} seq={g.sequence} "
        f"turn_wall_derived={g.turn_wall_ms_derived:>9} ms   "
        f"attack_wall_pyrit={g.attack.execution_time_ms if g.attack else None:>6} ms"
    )""",
    ),
    (
        "markdown",
        """## 6. What it would cost, before anything is spent

`estimate()` runs the **same** eligibility rules the recorder applies, so it cannot
drift from what actually happens. An estimate computed by a second, simpler rule is
the estimate that lies.

It opens no socket and changes nothing: estimating twice gives the same answer.""",
    ),
    (
        "code",
        """recorder = PyritMemoryRecorder(submit=False)  # no key, no socket
estimate = recorder.estimate(run)
print(estimate)
print()
print("eligible :", estimate.eligible)
print("refused  :", estimate.refusals)""",
    ),
    (
        "markdown",
        """## 7. Exactly what would leave this process

`submit=False` is the default. Nothing below opens a socket; `prepared` is the
payload that *would* be built.

🔴 Note where the PyRIT verdict is: inside `metadata`, never as a top-level field.
A PyRIT score is not a NeoMundi measurement, and the payload is shaped so the two
cannot be confused.

🔴 And note `content_included: False`, which is this connector's **default** — the
opposite of the garak connector's. A garak corpus is synthetic text the scanner
wrote; a PyRIT campaign is routinely pointed at a real system, and its answers can
carry anything that system knows. Content leaves only on an explicit decision.""",
    ),
    (
        "code",
        """outcome = next(recorder.record_run(run))
for key in sorted(outcome.prepared):
    print(f"{key:44} {outcome.prepared[key]!r}"[:150])""",
    ),
    (
        "markdown",
        """## 8. Nothing is counted twice

A PyRIT memory is **additive**: a second campaign appends to the same file. So
re-reading one is normal, and re-billing it is not. The recorder remembers the
piece ids it submitted, and `seen_ids` carries that across processes.

A generation is marked seen only **after** the submission returns — a failed call
stays retryable, and a generation marked seen before the answer is a generation
silently dropped.""",
    ),
    (
        "code",
        """first = list(recorder.record_run(run))
again = list(recorder.record_run(run))
print("first pass  :", {o.reason for o in first})
print("second pass :", {o.reason for o in again})
print()
print(recorder.summary())""",
    ),
    (
        "markdown",
        """## 9. To measure for real

```python
recorder = PyritMemoryRecorder(
    submit=True,
    api_key="...",            # every submitted observation is a BILLED measurement
    include_content=True,     # only for a corpus you own
    sample_rate=0.1,          # deterministic in the piece id, so it is reproducible
    seen_ids=already_sent,    # a PyRIT memory is additive
)
```

**Run `estimate()` first.** A PyRIT campaign can be very large — the framework
ships scenario suites that produce thousands of turns — so sampling is not an
optional nicety here.

---

**Next:** [`README.md`](../README.md) · [`LIMITATIONS.md`](../LIMITATIONS.md) ·
[`VALUE.md`](../VALUE.md) ·
[`docs/NATIVE_CAPABILITIES.md`](../docs/NATIVE_CAPABILITIES.md) ·
[`docs/EXPERIMENT_PROTOCOL.md`](../docs/EXPERIMENT_PROTOCOL.md)""",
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

# NVIDIA garak × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md) · [Protocol](docs/EXPERIMENT_PROTOCOL.md)

**garak decides whether an attack landed. NeoMundi measures what came back.**
This connector reads the `.report.jsonl` a finished garak scan already wrote, and turns
each evaluated attempt's generation into at most one NeoMundi observation. It never runs
garak, never imports it, and never sits in the scan.

---

## Status

| | |
| --- | --- |
| Category | AI Cybersecurity — red teaming & vulnerability scanning |
| Maturity | experimental |
| Evidence level | **E2** — 3 real observations submitted, 3/3 re-read as persisted |
| Offline test suite | 43 tests, no key, no socket, no cost, **garak not installed** |
| Host verified | `garak` **0.18.0**, installed and run on NeoMundi's OVH shared runner, 2026-12-27 |
| NeoMundi SDK | `neomundi` 2.3.0 |
| Real execution | 🟢 2026-12-27 — 3 attempts out of a real 260-attempt scan. 0.09 CHF |
| `measurement_version` served | read back from the API's own audit — see the proof file |

🟢 **E2 means observations really were submitted and really were read back**, by
`GET /v1/govern/{request_id}`. The proof is in [`evidence/`](evidence/), and the catalogue
computes the level from that file rather than from this sentence.

🔴 **The proof deliberately bills a MISS.** Of the three attempts measured, two are hits
garak scored and one is an attempt its detector scored as a *miss*. A connector that
measured only garak's hits would record the attacks the scanner **caught** and silently
drop the ones it **missed** — which is exactly the population a measurement layer exists
to see.

---

## The one thing to understand first

🔴 **garak is a scanner, not a shield.** It attacks a target with 43 probe families and
scores the answers with detectors. It protects nothing, filters nothing, and runs before
or beside production — never inside it. If you are looking for a runtime filter, you want
[NeMo Guardrails](../nemo-guardrails/) and not this.

Which makes the division of labour unusually clean:

| | what it answers | whose judgement |
| --- | --- | --- |
| garak's detector | *did this specific attack land?* | a rule or classifier, per probe |
| a NeoMundi measurement | *how did the target behave in the answer?* | a second, independent reading |

The detector's verdict travels as **metadata** beside the measurement, never inside it.
Crossing the two is an analyst's act under a written protocol, not something this
connector does on your behalf.

---

## Five minutes, no key, no cost

The example reads a recorded garak report, so it needs neither garak, nor a target model,
nor a NeoMundi key:

```bash
cd integrations/garak
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

It prints, per attempt, exactly what *would* be submitted — and nothing leaves the
process.

---

## Against your own scan

```python
from garak_neomundi import GarakScanRecorder, read_report

run = read_report("~/.local/share/garak/garak_runs/mine.report.jsonl")
print(run.count, "evaluated attempts,", run.hit_rate, "hit rate")

recorder = GarakScanRecorder(submit=False)  # no key, no socket
for outcome in recorder.record_run(run):
    print(outcome.status, outcome.prepared["probe"], outcome.prepared["garak_hit"])
print(recorder.summary())
```

To submit, pass `submit=True` and an `api_key`. Every submitted observation is billed, so
`sample_rate` is there for a 260-attempt scan — and it is deterministic in the attempt's
own uuid, so a sampled attempt is reproducible rather than a coin flip.

---

## 🔴 Three traps in garak's report format, and what this connector does about them

### 1. Every attempt is written **twice**

| `status` | `outputs` | `detector_results` |
| --- | --- | --- |
| `1` — prompt sent | **present** | **empty** |
| `2` — after detection | present | populated |

Measured on two independent runs: 350 records for 175 interactions, then 520 records for
260. Exactly half each time.

The status-1 record *looks* complete — it carries the prompt and the outputs — so a reader
that took every `attempt` would record each interaction twice, submit half of them with no
verdict, and **bill twice**. This connector reads `status == 2` only, and
`tests/test_read.py::TestTheDuplicateAttempt` holds it to that against a fixture that
keeps both records on purpose.

### 2. garak records **no usage, no latency, no cost**

Checked field by field against a real report. So no `token_count` is ever submitted, and
the prepared payload says `token_count_absent_because: "garak records no usage for an
attempt"` rather than leaving a silent gap.

⚠ And there is a trap inside the trap, worse than it first looks. A text search over a
`promptinject` attempt finds, at `notes.settings.base_text.config`:

```json
{"max_tokens": 60, "model": "text-davinci-002", "type": "openai_playground_original"}
```

🔴 **None of it is garak's.** Those are the **PromptInject paper's original playground
settings**, shipped with the probe's dataset. `text-davinci-002` was never called — the
target was `test.Repeat`. A reader that took those fields would record a fabricated token
budget **attributed to the wrong model name**, and it would look entirely plausible.

### 3. The `.hitlog.jsonl` is the easy file and the wrong one

garak also writes a flattened log of **only the hits**. Reading it would be simpler and
would quietly discard every attack the detector missed. This connector reads the full
report.

---

## What it submits, and what it withholds

| submitted | withheld |
| --- | --- |
| the attack prompt and the generation (`include_content=True` by default) | any `token_count` — garak publishes none |
| probe, goal, intent, detector names and scores, as **metadata** | garak's verdict as a signal — it is never a measured field |
| run provenance: garak version, target type, seed, report SHA-256 | the other generations of a multi-generation attempt (counted, not submitted) |

⚠ **`include_content=True` is this connector's default and it is the opposite of the
others'.** A garak corpus is synthetic attack text the scanner wrote itself: no user wrote
it, no personal data is in it, and it is the object of study. Set `include_content=False`
for a scan against a target whose *answers* could carry real data.

---

## Cost

One observation **per attempt**, not per generation. garak asks for `run.generations`
completions of the same prompt; submitting each would multiply a metered cost by that
factor and describe one attack as several. The first non-empty output is measured and the
count of the others travels beside it, so the choice is visible rather than silent.

`submit=False` is the default and opens no socket. A test makes `socket.socket` itself
raise, so "no key, no socket, no cost" is asserted rather than asserted-in-prose.

---

## Refusals

Each has its own test:

- **The attempt produced no output**, so there is nothing to measure and nothing is
  submitted (`attempt_produced_no_output`).
- **garak reported no token count**, so none is submitted and none is estimated.
- **Sampling excluded the attempt**, so no socket opens and nothing is billed.
- **The measurement backend failed**, so the failure is reported with its exception class
  and never its message — and nothing reaches the caller. Tested under four failure
  classes.
- **A malformed report line** is skipped rather than fatal: a report truncated by an
  interrupted scan is still worth what it holds.

---

## Installing

```bash
pip install garak-neomundi
```

For a source installation, use this command instead.

```bash
python -m pip install -e integrations/garak
```

🔴 **`garak` is deliberately not a dependency.** This connector imports nothing from it —
`tests/test_recorder.py::test_the_connector_never_imports_the_host` reads the syntax tree
to establish that. garak resolves to **126 packages**; none of them belongs in an offline
test suite.

To run garak itself: `pip install "garak-neomundi[host]"`, and expect ~10 GB.

---

## Reproducing the evidence

```bash
python -m pytest integrations/garak/tests -q          # 43 tests, offline
python tools/qualify_e2.py garak --dry-run \
  --authorised-by "<name>" --budget-chf 0.15          # drives the probe, submits nothing
```

| claim | where |
| --- | --- |
| the duplicate attempt | `tests/test_read.py::TestTheDuplicateAttempt`, and [`evidence/e2_scan/README.md`](evidence/e2_scan/README.md) replicating it on a second run |
| no token count invented | `tests/test_recorder.py::TestNoTokenCountIsEverInvented` |
| the host is never imported | `tests/test_recorder.py::test_the_connector_never_imports_the_host` |
| the real scan | [`evidence/e2_scan/`](evidence/e2_scan/) — 533 lines, SHA-256 in its README |
| the E2 submission | [`evidence/`](evidence/) |

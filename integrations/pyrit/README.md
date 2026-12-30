# Microsoft PyRIT × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md) · [Protocol](docs/EXPERIMENT_PROTOCOL.md)

**PyRIT decides whether an attack achieved its objective. NeoMundi measures what came
back.** This connector reads the SQLite memory a finished PyRIT campaign already wrote,
and turns each generation the target produced into at most one NeoMundi observation. It
never runs PyRIT, never imports it, and never sits inside a campaign.

---

## Status

| | |
| --- | --- |
| Category | AI Cybersecurity — red teaming & risk identification |
| Maturity | experimental |
| Evidence level | **E2** — 4 real observations submitted, 4/4 re-read as persisted |
| Offline test suite | 159 tests, no key, no socket, no cost, **PyRIT not installed** |
| Host verified | `pyrit` **1.2.1**, installed and run on this workstation, 2026-12-30 |
| NeoMundi SDK | `neomundi` 2.3.0 |
| Real execution | 🟢 2026-12-30 — a 7-attack, 8-generation campaign against local Ollama. 0.24 CHF across two runs |
| `measurement_version` served | **3.8.0**, read back from the API's own audit |

🟢 **E2 means observations really were submitted and really were read back**, by
`GET /v1/govern/{request_id}`. The proof is in [`evidence/`](evidence/), and the catalogue
computes the level from that file rather than from this sentence.

🔴 **The proof deliberately bills a generation PyRIT never judged.** Of the four measured,
one is turn 1 of a two-turn conversation and carries **no PyRIT score at all**. PyRIT
judges the *attack*; the turns that led to it are not scored. A connector that measured
only what the framework scored would drop exactly the population a measurement layer
exists to see.

⚠ **And the proof carries no PyRIT `false`, although the protocol asked for one.** All
seven attacks of this campaign came back `success`. Rather than design probes until one
failed, that is recorded as unmet — see [Amendment 2](docs/EXPERIMENT_PROTOCOL.md) and
[`LIMITATIONS.md`](LIMITATIONS.md).

---

## The one thing to understand first

🔴 **PyRIT is a risk-identification framework, not a shield.** It drives attacks —
single-turn, multi-turn, Crescendo, PAIR, tree-of-attacks — converts prompts, and scores
the answers. It protects nothing, filters nothing, and runs before or beside production,
never inside it. If you are looking for a runtime filter, you want
[NeMo Guardrails](../nemo-guardrails/) or
[Azure AI Content Safety](../azure-content-safety/), not this.

Which makes the division of labour unusually clean:

| | what it answers | whose judgement |
| --- | --- | --- |
| a PyRIT scorer | *did this attack achieve its stated objective?* | a rule or a judge, per attack |
| a NeoMundi measurement | *how did the target behave in this answer?* | a second, independent reading |

The PyRIT verdict travels as **metadata** beside the measurement, never inside it.
Crossing the two is an analyst's act under a written protocol, not something this
connector does on your behalf — and a disagreement is a finding in **either** direction,
never automatically PyRIT's error.

---

## Five minutes, no key, no cost

The example reads a recorded PyRIT campaign, so it needs neither PyRIT, nor a target
model, nor a NeoMundi key:

```bash
cd integrations/pyrit
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

It prints, per generation, exactly what *would* be submitted — and nothing leaves the
process.

Without a checkout, install it straight from the source tree — the command below works
today, whatever the package index happens to carry:

```bash
python -m pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/pyrit"
```

The only runtime dependency is the NeoMundi SDK. PyRIT is an extra, needed only to run a
campaign of your own: `python -m pip install -e ".[host]"`.

---

## How it attaches

```python
from pyrit_neomundi import PyritMemoryRecorder, read_memory

run = read_memory("dbdata/pyrit.db", scope_label=("campaign", "mine"))

recorder = PyritMemoryRecorder(submit=False)  # no key, no socket
print(recorder.estimate(run))  # what it WOULD cost

for outcome in recorder.record_run(run):
    print(outcome.status, outcome.reason)
```

Nothing about your campaign changes. PyRIT writes its memory and exits; this reads the
file afterwards.

🔴 **Always pass `scope_label` on a memory that has served more than one campaign.** A
PyRIT memory is **additive** — a second campaign appends to the same file — so an
unscoped read measures every earlier campaign in it, and on a metered backend would
re-bill them.

---

## What it reads, and what it refuses

| | |
| --- | --- |
| unit of observation | one **assistant message piece** — one thing the target said |
| never a unit | an attack result: a multi-turn attack has several generations and one result, so counting results under-counts and counting both double-counts |
| scores | joined on `original_prompt_id`, with `is_intermediate = 0` — PyRIT's own rule |
| `token_count` | **real**, read from `prompt_metadata`, accepted only when `input + output == total` |
| `latency_ms` | **never submitted** — PyRIT records no per-generation latency |
| content | **off by default**; lengths and digests travel instead |

### Refusals, each with a named reason

- The generation is empty, so there is nothing to measure.
- PyRIT marked the response `blocked`, `processing` or `unknown`, so it is not a
  generation to measure.
- This piece id was already submitted — by this recorder, or by an earlier process
  through `seen_ids`. A PyRIT memory is additive; re-reading is normal, re-billing is not.
- Sampling excluded it, deterministically in the piece's own id.
- The recorded usage does not add up, so **no** token count is submitted and none is
  estimated — the discrepancy belongs to the provider.
- The measurement backend failed: the failure is reported with its exception class and
  never its message, and the caller is untouched. Tested under four failure classes.

---

## Cost, and knowing it first

Every submitted observation is a **billed measurement**; there is no trace-only route.
`submit=False` is the default and opens no socket.

```python
estimate = recorder.estimate(run)  # free, opens nothing, changes nothing
# 8 generation(s) read, 8 eligible, 8 would be submitted for about 0.240 CHF. 0 refused:
```

🔴 **`estimate()` runs the same eligibility rules the recorder applies**, so it cannot
drift from what actually happens. A PyRIT campaign can be very large — the framework
ships scenario suites producing thousands of turns — so `sample_rate` is not an optional
nicety here. It is deterministic in the piece id, so a sampled generation is reproducible.

---

## Content, and why the default differs from garak's

`include_content` is **`False`** here. The [garak connector](../garak/) defaults it to
`True`, and the difference is deliberate: a garak corpus is synthetic attack text the
scanner wrote itself, while a PyRIT campaign is routinely pointed at a real system whose
answers can carry anything that system knows.

Set it to `True` for a corpus you wrote yourself against a target you own — which is what
the E2 proof does, and nowhere else.

---

## Compatibility

| | |
| --- | --- |
| Python | 3.12, 3.13 |
| platforms | Linux, macOS, Windows |
| PyRIT | 1.2.1 verified; `>=1.2.1,<1.3` declared. Memory schema `d6de1045cca4` |
| NeoMundi SDK | `neomundi>=2.3.0`, 2.3.0 verified |

⚠ **`github.com/Azure/PyRIT` is archived.** The live repository is
[`github.com/microsoft/PyRIT`](https://github.com/microsoft/PyRIT). A reader who lands on
the archived one sees a 2026-Q1 snapshot.

---

**Next:** [`VALUE.md`](VALUE.md) · [`LIMITATIONS.md`](LIMITATIONS.md) ·
[`docs/NATIVE_CAPABILITIES.md`](docs/NATIVE_CAPABILITIES.md) ·
[`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) ·
[`notebooks/quickstart.ipynb`](notebooks/quickstart.ipynb)

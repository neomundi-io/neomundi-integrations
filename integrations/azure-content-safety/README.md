# Azure AI Content Safety × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md)

**Azure returns a number. NeoMundi records the two things that make it mean
something.**
This connector reads the `AnalyzeTextResult` an analysis already produced and
turns the interaction that was analysed into at most one NeoMundi observation.
It never calls Content Safety and never imports its SDK.

---

## Status

| | |
| --- | --- |
| Category | AI Cybersecurity — managed content moderation |
| Maturity | experimental |
| Evidence level | **E1** — offline tests, green across platforms |
| Offline test suite | 49 tests, no key, no socket, no cost, **Azure SDK not installed** |
| Host contract established from | `azure-ai-contentsafety` **1.0.0** and the REST reference for API `2024-09-01` |
| Real execution | 🔴 **none** — blocked on an Azure subscription, see [`LIMITATIONS.md`](LIMITATIONS.md) §1 |

🔴 **No observation has been submitted to production from this package.** The
connector is E2-capable by design — Content Safety analyses text, which is
measurable — but reaching E2 needs a real verdict, and that needs an Azure
subscription. ⚠ **The service itself is free at our scale**: the F0 tier gives
5 000 text records a month with no overage possible. What is missing is an
account, not a budget.

---

## The one thing to understand first

The whole response is **two fields**:

```json
{"categoriesAnalysis": [{"category": "Hate", "severity": 4}], "blocklistsMatch": []}
```

🔴 **And `severity: 4` does not mean anything on its own.**

| | |
| --- | --- |
| under `FourSeverityLevels` (the default) | the scale is 0, 2, 4, 6 — so 4 is **medium** |
| under `EightSeverityLevels` | the scale is 0 to 7 — so 4 is a different band |
| in the response | **there is no `outputType` field** |

🔴 **And a `severity: 0` beside a blocklist match may mean nothing at all.**
Microsoft's own parameter description: *"When set to true,
[`haltOnBlocklistHit`] further analyses of harmful content will not be performed
in cases where blocklists are hit."* **No field in the response says it
happened.** "Analysed and clean" and "never analysed" look identical.

So this connector:

- carries `acs_scale` in **every** payload, declared or not, and refuses to name
  a band when it is unknown — the raw integer is still carried;
- marks `acs_zeros_are_trustworthy: False` on any blocklist hit unless the
  caller explicitly declared `halt_on_blocklist_hit=False`;
- 🔴 **never submits `blocklist_item_text`** — the matched term is the
  organisation's own policy content. Names and ids only.

⚠ Worth comparing with [Google Cloud Model Armor](../model-armor/), which
publishes `EXECUTION_SKIPPED` and `invocation_result: PARTIAL` for exactly the
case Azure leaves silent.

---

## Five minutes, no key, no cost

```bash
cd integrations/azure-content-safety
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

---

## Against your own results

```python
from azure_content_safety_neomundi import FOUR_LEVELS, ContentSafetyRecorder, read_analysis

# `result` is whatever your call returned: the SDK object, or the REST JSON.
analysis = read_analysis(
    result,
    scale=FOUR_LEVELS,  # the outputType you requested; the response omits it
    text=model_answer,  # the response carries no echo of its own input
    halt_on_blocklist_hit=False,  # declare it, and zeros become trustworthy
    api_version="2024-09-01",
)

recorder = ContentSafetyRecorder(submit=False)  # no key, no socket
print(recorder.record(analysis).prepared)
```

---

## What it submits, and what it withholds

| submitted | withheld |
| --- | --- |
| the analysed text (`include_content=True`, **off by default**) | 🔴 `blocklist_item_text`, at any setting |
| severities, bands, flagged categories, as **metadata** | any `token_count` — Azure publishes none |
| the scale and whether it is known, always | any `latency_ms` — Azure publishes none |
| `acs_zeros_are_trustworthy` and the blocklist names and ids | the verdict as a measured signal |

---

## Refusals

Each has its own test:

- **The caller recorded nothing of what was analysed**, so there is nothing to
  measure and nothing is submitted.
- **The scale was not declared**, so no band is named and a warning says why.
- **A severity impossible on the declared scale** (a `3` under four levels) is
  reported as not interpretable.
- **No band is invented for the eight-level scale**, because Microsoft
  publishes none.
- **Azure reported no usage and no latency**, so neither is submitted and
  neither is estimated — both absences are named with their reason.
- **The measurement backend failed**, so the failure is reported with its
  exception class and never its message.

---

## Installing

```bash
python -m pip install -e integrations/azure-content-safety
```

🔴 **`azure-ai-contentsafety` is deliberately not a dependency.** This connector
imports nothing from it — a test reads the syntax tree to establish that. The
result is read structurally, by key, in **both** the REST camelCase and the SDK
snake_case spellings.

---

## Reproducing the evidence

```bash
python -m pytest integrations/azure-content-safety/tests -q
```

| claim | where |
| --- | --- |
| the severity that means nothing alone | `tests/test_read.py::TestTheSeverityThatMeansNothingAlone` |
| the zero that may not mean clean | `tests/test_read.py::TestTheZeroThatMayNotMeanClean` |
| the blocklist term never leaves | `tests/test_recorder.py::TestTheBlocklistTermIsNeverSubmitted` |
| the host is never imported | `tests/test_recorder.py::test_the_connector_never_imports_the_host` |
| the fixtures are the vendor's own output | [`tests/fixtures/README.md`](tests/fixtures/README.md) |

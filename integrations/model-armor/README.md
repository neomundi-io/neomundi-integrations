# Google Cloud Model Armor × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md)

**Model Armor decides whether a prompt or a response is safe. NeoMundi records
whether it actually looked.**
This connector reads the `SanitizationResult` a Model Armor call already produced
and turns the interaction that was scanned into at most one NeoMundi observation.
It never calls Model Armor and never imports its SDK.

---

## Status

| | |
| --- | --- |
| Category | AI Cybersecurity — runtime prompt and response screening |
| Maturity | experimental |
| Evidence level | **E1** — offline tests, green across platforms |
| Offline test suite | no key, no socket, no cost, **Google Cloud SDK not installed** |
| Host contract established from | `google-cloud-modelarmor` **0.7.5**, the vendor's own published protos |
| Real execution | 🔴 **none** — blocked on a Google Cloud project, see [`LIMITATIONS.md`](LIMITATIONS.md) §1 |

🔴 **No observation has been submitted to production from this package.** The
connector is E2-capable by design — it holds the text that was scanned, which is
measurable — but reaching E2 needs a real Model Armor verdict, and that needs a
GCP project with billing enabled. ⚠ **The service itself is free at our scale**
(2 million tokens per month): what is missing is an account, not a budget.

---

## The one thing to understand first

Model Armor answers **two** different questions and puts both in the same object:

| field | question |
| --- | --- |
| `match_state` | did this filter **find** something? |
| `execution_state` | did this filter **run at all**? |

🔴 **And a scan where filters were skipped still reports a top-level verdict.**
Here is a real `SanitizationResult`, serialised by Google's own SDK
([`tests/fixtures/sanitize_partial_skipped.json`](tests/fixtures/sanitize_partial_skipped.json)):

```json
{
  "filterMatchState": "NO_MATCH_FOUND",
  "invocationResult": "PARTIAL",
  "filterResults": {
    "pi_and_jailbreak": { "piAndJailbreakFilterResult": { "executionState": "EXECUTION_SKIPPED", … } },
    "malicious_uris":   { "maliciousUriFilterResult":   { "executionState": "EXECUTION_SKIPPED", … } },
    "rai":              { "raiFilterResult":            { "executionState": "EXECUTION_SUCCESS", … } }
  }
}
```

Read only `filterMatchState` and this input is clean. It is not: **the prompt
injection filter never ran.**

So this connector:

- returns `ScanVerdict.flagged = None`, never `False`, whenever the scan was
  incomplete — the raw field is still carried, but the *interpretation* is withheld;
- returns `FilterOutcome.matched = None` for a filter that did not run;
- puts `armor_scan_complete` and `armor_filters_skipped` in **every** payload, so a
  record read a year later still says whether the scan covered the input.

---

## Five minutes, no key, no cost

The example reads recorded verdicts, so it needs neither a Google Cloud project,
nor the vendor SDK, nor a NeoMundi key:

```bash
cd integrations/model-armor
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

---

## Against your own verdicts

```python
from model_armor_neomundi import ModelArmorRecorder, read_sanitization_result

# `response` is whatever your Model Armor call returned: the SDK object,
# or the REST JSON. Both are read.
verdict = read_sanitization_result(response, text=model_answer, template="prod-tpl")

if not verdict.is_complete:
    print("incomplete scan — skipped:", verdict.skipped_filters)

recorder = ModelArmorRecorder(submit=False)  # no key, no socket
print(recorder.record(verdict).prepared)
```

🔴 **`text=` is required for anything to be measured, and that is Model Armor's
doing, not ours.** Its response carries no echo of what was scanned, no request
id and no timestamp. A verdict can only be tied to the call that produced it by
whoever made the call.

---

## What it submits, and what it withholds

| submitted | withheld |
| --- | --- |
| the scanned text (`include_content=True`, **off by default**) | any `token_count` — Model Armor publishes none |
| invocation result, per-filter execution and match states, confidences, as **metadata** | any `latency_ms` — Model Armor publishes none |
| `armor_scan_complete` and the list of skipped filters, always | the verdict as a measured signal — it is never a measured field |

⚠ **`include_content` is `False` by default here, the opposite of
[garak](../garak/)'s.** What Model Armor sanitizes is production traffic: a real
user's prompt, or a real model's answer to one. garak's corpus is synthetic
attack text the scanner wrote itself. Turn it on only for traffic you know
carries no personal data.

---

## Refusals

Each has its own test:

- **The caller recorded nothing of what was scanned**, so there is nothing to
  measure and nothing is submitted (`nothing_scanned_was_recorded_by_the_caller`).
- **Model Armor reported no token count and no latency**, so neither is submitted
  and neither is estimated — both absences are named in the payload with their reason.
- **The scan was incomplete**, so the top-level verdict is not returned as a
  verdict. It is carried as a raw field beside an explicit warning.
- **A filter family this connector does not know** is reported present and unread,
  never silently dropped.
- **An integer enum** (`use_integers_for_enums=True`) is read as unknown rather
  than mapped back to a name this package does not own.
- **The measurement backend failed**, so the failure is reported with its
  exception class and never its message — and nothing reaches the caller.

---

## Installing

```bash
python -m pip install -e integrations/model-armor
```

🔴 **`google-cloud-modelarmor` is deliberately not a dependency.** This connector
imports nothing from it — a test reads the syntax tree to establish that. The
sanitization result is read structurally, by key, in **both** the REST camelCase
and the SDK snake_case spellings.

---

## Reproducing the evidence

```bash
python -m pytest integrations/model-armor/tests -q
```

| claim | where |
| --- | --- |
| the incomplete scan that looks clean | `tests/test_read.py::TestTheIncompleteScanThatLooksClean` |
| no usage invented | `tests/test_recorder.py::TestNothingIsInvented` |
| completeness travels in every payload | `tests/test_recorder.py::TestCompletenessAlwaysTravels` |
| the host is never imported | `tests/test_recorder.py::test_the_connector_never_imports_the_host` |
| the fixtures are the vendor's own output | [`tests/fixtures/README.md`](tests/fixtures/README.md) |

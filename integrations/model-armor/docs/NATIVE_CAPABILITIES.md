# What Google Cloud Model Armor already does — established from its own protos

**Step 1 of the DevRel method.** Every claim below was established on
**2026-12-27** by installing `google-cloud-modelarmor` **0.7.5** and reading the
message types Google publishes, field by field. Nothing here comes from prose.

⚠ **And the method matters, because the documentation is not enough.** The REST
reference page for `sanitizeUserPrompt` describes the response as:

```json
{ "sanitizationResult": { object } }
```

and **does not enumerate** what is inside that object. Reading the page would
have produced an incomplete description presented as a complete one. The protos
give it field by field.

🔴 **No call was made to the service.** That needs a Google Cloud project with
billing enabled, which does not exist here — see [`LIMITATIONS.md`](../LIMITATIONS.md) §1.
Everything below is the **contract**; nothing below is production behaviour.

---

## 1. What it is

Model Armor is Google Cloud's **runtime screening service for LLM traffic**: it
inspects a user prompt or a model response against a configured template and
reports what its filters found. Delivered under Security Command Center.

Two operations:

| operation | what it screens |
| --- | --- |
| `sanitizeUserPrompt` | the prompt on its way in |
| `sanitizeModelResponse` | the generation on its way out |

🟢 **The second one is why this connector exists.** A sanitized model response
*is* an LLM generation, and it is measurable. That is what separates Model Armor
from the five Shadow AI log readers in this library, which never see text at all.

## 2. The response, field by field

```
SanitizationResult
  ├─ filter_match_state  ∈ {MATCH_FOUND, NO_MATCH_FOUND, FILTER_MATCH_STATE_UNSPECIFIED}
  ├─ invocation_result   ∈ {SUCCESS, PARTIAL, FAILURE, INVOCATION_RESULT_UNSPECIFIED}
  ├─ sanitization_metadata
  └─ filter_results[name] → FilterResult, carrying exactly one of six families
```

### The six filter families

| family | what it carries beyond `execution_state` and `match_state` |
| --- | --- |
| `rai_filter_result` | `rai_filter_type_results` — one match state per harm type |
| `sdp_filter_result` | `inspect_result`, `deidentify_result`, `redact_result` |
| `pi_and_jailbreak_filter_result` | `confidence_level` |
| `malicious_uri_filter_result` | `malicious_uri_matched_items` |
| `csam_filter_filter_result` | — |
| `virus_scan_filter_result` | `scanned_content_type`, `scanned_size`, `virus_details` |

### The enumerations that matter

```
FilterExecutionState      EXECUTION_SUCCESS · EXECUTION_SKIPPED · …UNSPECIFIED
FilterMatchState          MATCH_FOUND · NO_MATCH_FOUND · …UNSPECIFIED
InvocationResult          SUCCESS · PARTIAL · FAILURE · …UNSPECIFIED
DetectionConfidenceLevel  LOW_AND_ABOVE · MEDIUM_AND_ABOVE · HIGH · …UNSPECIFIED
RaiFilterType             SEXUALLY_EXPLICIT · HATE_SPEECH · HARASSMENT · DANGEROUS
SdpFindingLikelihood      VERY_UNLIKELY · UNLIKELY · POSSIBLE · LIKELY · VERY_LIKELY
```

## 3. 🟢 What Model Armor does unusually well

**It distinguishes "found nothing" from "did not look", in its own schema.**
`invocation_result: PARTIAL` and `execution_state: EXECUTION_SKIPPED` exist
because the service knows a scan can be incomplete and says so.

That is better than most of this field. Azure AI Content Safety, the closest
comparable service, has **no equivalent field at all**: its `AnalyzeTextResult`
carries `categories_analysis` and `blocklists_match` and nothing about whether
the analysis ran in full.

## 4. 🔴 And the trap that comes with it

**A `PARTIAL` invocation still carries a top-level `filter_match_state`.** So a
response can read:

```json
{"filterMatchState": "NO_MATCH_FOUND", "invocationResult": "PARTIAL", …}
```

while the prompt-injection filter never executed. A caller who reads only the
top-level field — the obvious thing to read, and the thing most quickstarts show
— will record "clean" for an input that was never fully examined.

The information needed to catch it is **in the response**. It is simply one
level down, in a field with a different name, and nothing forces anyone to look.

## 5. 🔴 What the response does NOT contain

Checked field by field against the protos:

- **no token count, no latency, no cost** — nothing about what the scan consumed;
- **no request id, no timestamp, no trace id** — a verdict cannot be tied to the
  call that produced it except by the caller;
- **no echo of the scanned text** — the input is not returned;
- **no template version.** The template is named in the *request*; a stored
  verdict does not say which template, or which version of it, produced it.

⚠ The last two together mean a Model Armor verdict, stored alone, is **not
self-describing**: it says what was found without saying in what, or under which
policy.

## 6. Reproducing

```bash
pip install "google-cloud-modelarmor==0.7.5"
python - <<'PY'
from google.cloud import modelarmor_v1 as ma
for n in ("SanitizationResult", "FilterResult", "PiAndJailbreakFilterResult"):
    cls = getattr(ma, n)
    print(n, [f for f in cls.meta.fields])
print([m.name for m in ma.InvocationResult])
print([m.name for m in ma.FilterExecutionState])
PY
```

| claim | how |
| --- | --- |
| §2 the response shape | `tests/fixtures/`, generated by the vendor SDK |
| §4 the incomplete scan | `tests/test_read.py::TestTheIncompleteScanThatLooksClean` |
| §5 no usage, no identifiers | `tests/test_recorder.py::TestNothingIsInvented` and `TestWhatModelArmorDoesNotSay` |

# Limitations — `model-armor-neomundi`

Written before anyone asks. If a sentence here contradicts a claim elsewhere in
this directory, this file is right and the other is a defect.

---

## 1. One live check, one NeoMundi production submission

The [Paris runner record](evidence/2026-12-27/) supplements the three SDK fixtures.
On 27 December 2026 the service processed one fixed control sentence. Its
metadata reported v3 and a change to LEGACY on or before 15 January 2027.
This single result cannot establish how often scans are partial, why filters
are skipped, operational latency, error rates or the reliability of detection.
The [E2 record](evidence/2026-12-27/e2.json) covers storage and retrieval
of a fixed control. No model generated the sentence. No campaign was run.

## 2. 🟢 This connector is E2-capable, and that is worth stating plainly

Unlike the five Shadow AI log readers in this library, Model Armor's
`sanitizeModelResponse` screens **an actual model generation**. The text exists
and is measurable. A controlled sentence alone is insufficient to demonstrate this use case.

## 3. ⚠ The connector never validates Model Armor's verdict

`armor_flagged`, the per-filter match states and the confidence levels are
Google's own judgements, transported. This connector **never re-derives,
validates or contradicts them**. If a filter is wrong, the metadata is wrong,
and nothing here will notice.

The one thing it does refuse is to *interpret* a verdict over an incomplete
scan — and that is a refusal about completeness, not about correctness.

## 4. ⚠ Completeness is read from what the response declares

`is_complete` is `True` only when `invocation_result == SUCCESS` **and** every
filter present in `filter_results` reports `EXECUTION_SUCCESS`.

That is a reading of the response, not an audit of the service. A filter that
ran badly, or a template that configured fewer filters than the operator
believed, both look complete here. 🔴 **A scan this connector calls complete is
a scan Model Armor said was complete.**

## 5. ⚠ The reader is structural, so a schema change degrades silently

Fields are read by key in both camelCase and snake_case, with absence meaning
absence. That is what lets the offline suite run without the vendor package.

It also means a renamed field comes back as `None` rather than as an error. The
version pin (`>=0.7.5,<0.8`) is the only guard, and a pin is not a test. 🟢 One
mitigation is in place: an **unknown filter family** is reported present and
unread rather than dropped, and it makes `is_complete` false.

## 6. 🔴 Integer enums are not decoded

A caller who serialises with `use_integers_for_enums=True` gets
`"invocationResult": 1`. This connector reads that as **unknown**, not as
`SUCCESS`.

The mapping lives in the vendor's protos; this package does not import them, and
hard-coding the integers here would be a guess that silently breaks when Google
adds a value. Pass the string form, which is `to_json`'s default and what the
REST API returns.

## 7. Out of scope at this version

- **SDP detail.** `sdp_filter_result` carries `inspect_result`,
  `deidentify_result` and `redact_result`; only its execution and match states
  are read. Findings describing *where* sensitive data was found are
  deliberately not transported — they are a map to the sensitive data itself.
- **Multimodal.** `Modality` includes `MODALITY_IMAGE`; only text is handled.
- **Streaming.** `StreamingMode` exists (`BUFFERED`, `REALTIME`); not handled.
- **Template management.** The connector reads results, never configures
  Model Armor. There is no write path, by design.
- **Live calls.** This connector never calls Model Armor. There is no flag for
  it, and adding one would put it in the request path it exists to stay out of.

## 8. Privacy

🔴 **`include_content` is `False` by default**, the opposite of
[garak](../garak/)'s, and the reason is the difference in what is being read: a
garak corpus is synthetic attack text the scanner wrote, while Model Armor
screens **production traffic** — a real user's prompt, or a real model's answer
to one.

Turning it on sends that text to the NeoMundi API. Do it only for traffic you
know carries no personal data. ⚠ And note that `sdp_filter_result` exists
precisely because this traffic often *does*.

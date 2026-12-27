# Limitations — `model-armor-neomundi`

Written before anyone asks. If a sentence here contradicts a claim elsewhere in
this directory, this file is right and the other is a defect.

---

## 1. 🔴 No call has ever been made to Model Armor

The evidence level is **E1**: offline tests only. The contract was established
from `google-cloud-modelarmor` 0.7.5's own published message types, which is the
best available substitute for a real call — and it is not a real call.

What that leaves unknown, and nobody should pretend otherwise:

- **how often `PARTIAL` actually happens in production**, and on which filters.
  The schema proves the case exists. It says nothing about its frequency, and
  the whole value argument of this connector would be stronger or weaker
  depending on that number;
- why a filter gets skipped — quota, template configuration, size limit,
  service degradation. The response says `EXECUTION_SKIPPED` and not why;
- real latencies, real error codes, real quota behaviour;
- whether `sanitization_metadata` carries anything useful. It is in the schema;
  it is not populated in any fixture here because no real response exists.

**Why not fixed:** reaching E2 needs a Google Cloud project with billing
enabled. ⚠ The service itself is **free at our scale** — 2 million tokens per
month — so what is missing is an account, not a budget. It is a decision for the
owner, recorded in
`neomundi-technical-architecture/architecture/VERTICALES_CYBER_MOLECULAIRE_AUDIT_2026-12-27.md`.

## 2. 🟢 This connector is E2-capable, and that is worth stating plainly

Unlike the five Shadow AI log readers in this library, Model Armor's
`sanitizeModelResponse` screens **an actual model generation**. The text exists
and is measurable. The blocker is access, not design — which is why
`LIMITATIONS.md` §1 names a decision rather than an architecture.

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

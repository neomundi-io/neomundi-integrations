# Limitations — `azure-content-safety-neomundi`

Written before anyone asks. If a sentence here contradicts a claim elsewhere in
this directory, this file is right and the other is a defect.

---

## 1. 🔴 No call has ever been made to Azure AI Content Safety

The evidence level is **E1**: offline tests only. The contract was established
from `azure-ai-contentsafety` 1.0.0's own model classes and Microsoft's REST
reference for API version `2024-09-01` — the best available substitute for a
real call, and not a real call.

What that leaves unknown:

- 🔴 **what `categoriesAnalysis` actually contains after a blocklist halt.**
  Zeros, or an empty list? The documentation does not say. §3 below is built to
  handle both and to assume neither, but the question is open;
- how often `haltOnBlocklistHit` is set in real deployments, and therefore how
  often §3's hazard bites;
- real latencies, real error codes, real throttling behaviour on the F0 tier.

**Why not fixed:** reaching E2 needs an Azure subscription and a Cognitive
Services resource. ⚠ The service itself is **free at our scale** — the F0 tier
gives 5 000 text records a month with no overage possible — so what is missing
is an account, not a budget. It is a decision for the owner, recorded in
`neomundi-technical-architecture/architecture/VERTICALES_CYBER_MOLECULAIRE_AUDIT_2026-12-27.md`.

## 2. 🟢 This connector is E2-capable, and that is worth stating plainly

Content Safety analyses **text** — a real prompt or a real generation. The text
exists and is measurable. The blocker is access, not design, which is why §1
names a decision rather than an architecture.

## 3. ⚠ `zeros_are_trustworthy` is a precaution, not a detection

`harm_analysis_may_have_been_skipped` is `True` whenever a blocklist matched
**and** the caller did not explicitly declare `halt_on_blocklist_hit=False`.

🔴 That is deliberately pessimistic. Azure publishes **no field** saying whether
the analysis ran, so the connector cannot detect the case — it can only decline
to assume the favourable reading. A caller who passes
`halt_on_blocklist_hit=False` clears it, and is then responsible for that being
true of their request.

⚠ Consequence: a deployment that never sets `haltOnBlocklistHit` will see this
warning on every blocklist hit, and the warning will be unnecessary. That is the
intended direction of the error.

## 4. ⚠ The severity scale is taken from the caller, unverified

`scale` is whatever the caller passes. The connector checks that each severity
is a value the declared scale permits — a `3` under `FourSeverityLevels` is
reported as not interpretable — but it **cannot verify** that the declared scale
is the one the request actually used.

🔴 A caller who declares `FourSeverityLevels` while having requested
`EightSeverityLevels` will get bands that look right and are wrong. The check
catches only values that are impossible on the declared scale, which is a weaker
guarantee than it may appear: 0, 2, 4 and 6 are legal on both.

## 5. 🔴 No band is named on the eight-level scale

`FOUR_LEVEL_BANDS` maps 0/2/4/6 to safe/low/medium/high, because Microsoft names
those. For `EightSeverityLevels`, **no table is defined here**, and `band`
returns `None` even though `is_interpretable` is `True`.

Writing one would be inventing a severity vocabulary that is not ours. The
integer Azure returned is carried instead.

## 6. ⚠ The connector never validates Azure's verdict

Severities and blocklist matches are Microsoft's judgements, transported. This
connector **never re-derives, validates or contradicts them**. If a category is
scored wrongly, the metadata is wrong, and nothing here will notice.

## 7. ⚠ The reader is structural, so a schema change degrades silently

Fields are read by key in both camelCase and snake_case, with absence meaning
absence. A renamed field comes back as `None` rather than as an error. The
version pin (`>=1.0.0,<2`) is the only guard, and a pin is not a test.

🟢 One mitigation: a **category Azure adds later** is read and carried under its
own name rather than dropped, and a test asserts it.

## 8. Out of scope at this version

- **Images.** `AnalyzeImageResult` and `ImageCategory` exist; only text is read.
- **Prompt Shields, protected material, groundedness.** Separate endpoints with
  separate response shapes, none of them handled.
- **Blocklist management.** The connector reads results and never configures
  anything. There is no write path, by design.
- **Live calls.** This connector never calls Content Safety. There is no flag
  for it, and adding one would put it in the request path it exists to stay out
  of.

## 9. Privacy

🔴 **`include_content` is `False` by default.** Content Safety analyses
production traffic: a real user's prompt, or a real model's answer to one.
Turning it on sends that text to the NeoMundi API.

🔴 **And `blocklist_item_text` is never submitted, at any setting.** The matched
term is an organisation's own policy content and frequently the sensitive string
itself. Only blocklist names and item ids travel.

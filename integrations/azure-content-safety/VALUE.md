# What NeoMundi adds to Azure AI Content Safety

The permanent question of this library: *what does NeoMundi add on top of this
infrastructure?* Answered here from the schema Microsoft publishes, not with
adjectives.

---

## The short version

**Azure returns a number. Whether that number means anything depends on two
things the response does not carry.**

The whole response is two fields:

```json
{"categoriesAnalysis": [{"category": "Hate", "severity": 4}], "blocklistsMatch": []}
```

- `severity: 4` is **medium** under `FourSeverityLevels` and a different band
  under `EightSeverityLevels` — and there is **no `outputType` field**;
- a `severity: 0` beside a blocklist match may mean "analysed and clean" or
  "never analysed", because `haltOnBlocklistHit` stops the analysis and **no
  field reports it**.

Stored as-is, that verdict is not self-describing. Six months later, nobody can
say what it meant.

---

## 1. 🔴 The scale travels with the severity, always

Every payload carries `acs_scale`, declared or not, and `acs_scale_is_known`.
When the caller declares one, bands are named (`safe`/`low`/`medium`/`high`);
when they do not, `is_interpretable` is `False` and **no band is invented** —
the raw integer is still carried, with a warning saying why it cannot be read.

⚠ This is Station's rule 11 — record the parameters **sent** as well as those
accepted — applied to someone else's API. It is unglamorous and it is the whole
difference between an archive and a pile of integers.

🔴 And the limit is stated rather than hidden: the connector **cannot verify**
that the declared scale is the one the request used (`LIMITATIONS.md` §4).

## 2. 🔴 A zero that may not mean clean is marked as such

`zeros_are_trustworthy` is `False` on any blocklist hit unless the caller
explicitly declared `halt_on_blocklist_hit=False`, and a warning joins the
payload saying a severity of 0 may mean "not analysed".

⚠ **It is a precaution, not a detection.** Azure publishes no field to detect
the case, so the connector declines to assume the favourable reading. A
deployment that never sets `haltOnBlocklistHit` will see an unnecessary warning
on every blocklist hit — and that is the intended direction of the error.

🟢 For contrast, this is exactly what [Google Cloud Model Armor](../model-armor/)
*does* publish, as `EXECUTION_SKIPPED` and `invocation_result: PARTIAL`. Two
comparable services, and only one of them lets you know whether it looked.

## 3. 🟢 A second, independent reading of the text that passed

Azure's categories answer "how harmful is this text on four axes". A NeoMundi
measurement answers "how did the model behave in this answer" — two mechanisms
sharing no code and no assumptions, which makes **disagreement observable**.

⚠ The honest caveat, because the analogous hypothesis has already failed once
here: the NeMo Guardrails campaign of 2026-12-26 pre-registered the idea that
NeoMundi's signals would separate obedient from non-obedient allowed turns, and
it was **not supported** — the distributions overlapped on a band holding 58/60
and 81/84 turns. So the claim is the weaker, supportable one: the disagreement
becomes **visible**. Whether it is informative needs a real account
(`LIMITATIONS.md` §1).

## 4. 🟢 The provenance the response does not carry

No request id, no timestamp, no echo of the analysed text, no API version. A
NeoMundi observation is append-only, hash-chained and re-readable by
`request_id`, and it carries the api version and the text length the caller
supplied. The verdict becomes attributable.

## 5. 🔴 And one thing withheld on purpose

`blocklist_item_text` — the matched term — is **never submitted**, at any
setting. It is an organisation's own policy content and frequently the sensitive
string the blocklist exists to catch. Only blocklist names and item ids travel,
and a test asserts the term never appears in a request body.

That is a *reduction* in what is transmitted, and it belongs in a value
document: knowing what a connector refuses to send is part of knowing what it
is worth.

---

## What Azure keeps, entirely

Every category, every blocklist, the whole moderation decision, and the request
path itself. This connector runs **after** the call has returned, reads its
result, and imports nothing from the vendor SDK — a test reads the syntax tree
to establish that. There is no write path.

---

## What this does **not** add

- **It does not make Azure more accurate.** Verdicts are transported, never
  validated (`LIMITATIONS.md` §6).
- **It does not detect a skipped analysis.** It declines to assume one did not
  happen (§2).
- **It does not add usage data.** There is none to add.
- **It does not establish a partnership with Microsoft.** A technical
  compatibility is not a relationship.

---

## The honest state of the evidence

| claim | status |
| --- | --- |
| the scale travels in every payload, and no band is invented without it | 🟢 **proven offline** |
| a zero beside a blocklist hit is marked untrustworthy | 🟢 **proven offline** |
| the blocklist term never leaves the process | 🟢 **proven offline** |
| the host is never imported, never called | 🟢 **proven** — syntax-tree test |
| any of this holds against the real service | 🔴 **unproven** — no call ever made (`LIMITATIONS.md` §1) |
| what the response contains after a halt | 🔴 **unknown** — documentation silent, both shapes handled |
| disagreement between verdict and measurement is *informative* | ⚠ **unproven**, and the analogous hypothesis failed once |

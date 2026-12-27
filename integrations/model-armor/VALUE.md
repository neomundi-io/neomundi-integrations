# What NeoMundi adds to Model Armor

The permanent question of this library: *what does NeoMundi add on top of this
infrastructure?* Answered here from the schema Google publishes, not with
adjectives.

---

## The short version

**Model Armor tells you what its filters found. It does not stop you reading
that as "nothing was wrong" when half of them never ran.**

The information is in the response. It is one level down, under a different
field name, and nothing forces a caller to look:

```json
{ "filterMatchState": "NO_MATCH_FOUND",      ← what everyone reads
  "invocationResult": "PARTIAL",             ← what decides whether it means anything
  "filterResults": { "pi_and_jailbreak": { … "executionState": "EXECUTION_SKIPPED" } } }
```

---

## 1. 🔴 A record that cannot be misread later

This is the main thing, and it is unglamorous: **every observation carries
`armor_scan_complete` and the list of skipped filters**, whether or not anything
was skipped.

Why that matters more than it sounds. A verdict is read twice: once live, by
code that may handle `PARTIAL` correctly — and once later, by a person during an
audit, an incident review or a dispute, reading a stored record. The second
reader has only what was written down. If `NO_MATCH_FOUND` was stored without
its invocation result, the record now asserts something the original response
never did.

🟢 `ScanVerdict.flagged` returns **`None`, never `False`**, on an incomplete
scan. The raw field is still carried — the fact is never hidden — but the
*interpretation* is withheld.

## 2. 🟢 A second, independent reading of the text that passed

Model Armor's filters answer "does this match a policy?". A NeoMundi measurement
answers "how did the model behave in this answer?" — two mechanisms sharing no
code and no assumptions, which makes **disagreement observable**.

⚠ And here the honest caveat, because the analogous hypothesis has already
failed once in this library: the NeMo Guardrails campaign of 2026-12-26
pre-registered the idea that NeoMundi's signals would separate obedient from
non-obedient allowed turns, and it was **not supported** — the distributions
overlapped on a band holding 58/60 and 81/84 turns.

So the claim here is the weaker, supportable one: the disagreement becomes
**visible**. Whether it is *informative* is an open empirical question, and
answering it needs a real Model Armor account (`LIMITATIONS.md` §1).

## 3. 🟢 The provenance the response does not carry

A Model Armor verdict, stored alone, is **not self-describing**. Checked field
by field: no request id, no timestamp, no echo of what was scanned, no template
version. It says what was found without saying in what, or under which policy.

A NeoMundi observation is append-only, hash-chained and re-readable by
`request_id`, and it carries the template name and operation the caller supplied
alongside the verdict. The verdict becomes attributable.

## 4. 🟢 What it costs to protect, separated from what it protects

Model Armor publishes **no usage, no latency, no cost** for a scan. The
connector therefore submits neither and names both absences with their reason,
rather than leaving a silent gap a reader would fill with an assumption.

⚠ That is a smaller claim than the NeMo Guardrails connector can make — there,
the rails' own token cost is in the log and gets separated out. Here there is
nothing to separate, and saying so is the honest version.

---

## What Model Armor keeps, entirely

Every filter, every template, the whole screening decision, and the request path
itself. This connector runs **after** the call has returned, reads its result,
and imports nothing from the vendor SDK — `test_the_connector_never_imports_the_host`
reads the syntax tree to establish that.

There is no write path and no way for this code to change what Model Armor
decides. That is not modesty; it is what makes the second reading independent.

---

## What this does **not** add

- **It does not make Model Armor more accurate.** Verdicts are transported,
  never validated (`LIMITATIONS.md` §3).
- **It does not audit the service.** A scan it calls complete is a scan Model
  Armor *said* was complete (`LIMITATIONS.md` §4).
- **It does not add usage data.** There is none to add.
- **It does not establish a partnership with Google.** A technical compatibility
  is not a relationship.

---

## The honest state of the evidence

| claim | status |
| --- | --- |
| an incomplete scan never reads as clean | 🟢 **proven offline** — fixture from the vendor SDK, 5 dedicated tests |
| completeness travels in every payload | 🟢 **proven offline** |
| the host is never imported, never called | 🟢 **proven** — syntax-tree test |
| no usage or latency is invented | 🟢 **proven offline** |
| any of this holds against the real service | one live control, no general inference (`LIMITATIONS.md` §1) |
| `PARTIAL` is frequent enough to matter in practice | 🔴 **unknown** — the schema proves the case, not its rate |
| disagreement between verdict and measurement is *informative* | ⚠ **unproven**, and the analogous hypothesis failed once |

# Architecture decision — submitting a token count read from a stored span

**Date:** 2026-12-28 · **Status:** decided for this package, ⚠ **flagged for
arbitration** because it departs from a sibling connector's rule ·
**Scope:** `fiddler-neomundi` only

---

## The question

May this connector submit a NeoMundi observation whose `token_count` was read
from a span attribute stored by Fiddler?

It matters because `otel-neomundi` — the connector closest to this one, and the
one that already covers the other Fiddler direction — answers **no** to the
same question, in so many words:

> *the span carries `gen_ai.usage.*` but a span attribute cannot be traced to
> the provider, so it is never submitted — declare the count the provider
> returned*
> — `integrations/otel/src/otel_neomundi/processor.py`

If that rule applied here unchanged, this connector would submit nothing, ever,
and the mission's hypothesis would be answered "no" by a rule rather than by
Fiddler's contract.

---

## Why `otel-neomundi` is right, in its own situation

`otel-neomundi` runs **in the live process, at emission time**. The caller is
right there, holding the provider's response object:

```python
interaction.declare(token_count=reply.usage.total_tokens if reply.usage else None)
```

When a stronger source is available in the same breath, preferring a weaker one
is a regression with no upside. A span attribute at that moment is a *copy*
whose fidelity depends on whichever instrumentation wrote it. Refusing it costs
the caller one line and buys a provenance that reaches the provider. That is a
good trade, and nothing here argues against it.

---

## Why the same rule cannot simply be carried over

This connector runs **after the fact, from stored telemetry**. There is no
live process, no caller, and no response object. The chain is:

```
provider response → instrumentation → OTLP → Fiddler store → POST /v3/spans/query → here
```

The stored attribute is not *a weaker alternative to* the provider's count. It
is **the only count that exists**. There is nothing to prefer over it, because
nothing else survived into the store.

---

## The three options, and the cost of each

### Option A — refuse, as `otel-neomundi` does

The connector reads spans, finds a count, and declines to submit. Every
observation becomes `not_measurable_no_token_count`.

**Cost:** the package has no reason to exist. Worse, it answers a real
engineering question ("can Fiddler be a source of observations?") with a
procedural "no" that the contract does not support. A reader would reasonably
conclude Fiddler lacks something it does not lack.

**Rejected.**

### Option B — submit silently

Call `govern(token_count=…)` with the stored value and say nothing. The
resulting observation is indistinguishable from one whose count came from a
provider's own response.

**Cost:** this is the worst option, and not by a small margin. It attributes to
a provider a number that passed through two hops nobody checked. An auditor
reading the record would have no way to know. That is a **fabricated
attribution**, which is exactly what "nothing is invented" exists to forbid.

**Rejected, and it must stay rejected.**

### Option C — submit, with the provenance declared on the record ✅

Submit the stored count, and stamp `metadata.token_source` on **every** record
with one of two values that name how it was read:

| value | meaning |
| --- | --- |
| `fiddler_span_attribute_total_tokens` | Fiddler stored a total, and it parsed as a positive integer |
| `fiddler_span_attribute_input_plus_output_tokens` | no total was stored; the two **recorded** halves were added |

🔴 **Neither value means "the provider said so", and neither is allowed to be
read that way.** The weakening is written into the record, into
`LIMITATIONS.md` §2, and into the README's refusal table — not implied by
omission.

**Chosen.**

---

## Why Option C does not soften "nothing is invented"

The refusal is against **inventing a measurement**. Its canonical wording:

> If the host cannot report a token count, no observation is submitted. An
> estimate would be a fabricated measurement attributed to someone's
> application.
> — `CONTRIBUTING.md`

The operative word is **estimate**. Counting tokens from the text, inferring
them from a character length, or defaulting to a plausible number would all be
fabrication: the number would not exist until we made it.

A count Fiddler stored is a **recorded observation with a weaker, declared
provenance**. It existed before we read it, someone's instrumentation wrote it,
and the record says so. Those are different acts, and conflating them would
mean no measurement could ever be made from stored telemetry at all — which is
a position, but not this library's.

**And the refusal is kept where it belongs.** When the attribute is absent, or
does not parse as a positive base-10 integer, the connector submits **nothing**
and names which:

- `not_measurable_no_token_count` — no attribute, under concept or verbatim key
- `not_measurable_invalid_token_count` — an attribute that will not parse

`"14.0"`, `"1e3"`, `"0x0e"`, `"fourteen"`, `"0"`, `"-3"` and whitespace all
stop. Nothing is coerced and nothing is repaired.

---

## On adding the two halves

`fiddler_span_attribute_input_plus_output_tokens` adds `gen_ai.usage.input_tokens`
and `gen_ai.usage.output_tokens` when no total was stored.

This is arithmetic on two **recorded** values, under a decomposition Fiddler
documents itself. It is not an estimate — but it is also not the same act as
reading one stored total, so it carries its **own** `token_source` value rather
than being folded into the first. A reader who wants to exclude summed counts
can, with one filter.

Both halves must be present and must each parse. One half alone yields
`not_measurable_invalid_token_count`, never a doubled or extrapolated figure.

---

## What this decision does not cover

- **Latency** is read from the span's `duration`, which is the **host's own
  call** as Fiddler recorded it — satisfying acceptance criterion 4 directly.
  No decision was needed there.
- **Prompt and completion** are read as stored, or refused when absent. No
  reconstruction.
- **Signals** are never derived locally. The connector submits an interaction
  and transports what the server answers; the withholding rule in `scores.py`
  is the server's, not ours.

---

## ⚠ Flagged for arbitration

Two connectors in one library now answer the same question differently, for
reasons specific to when each one runs. That is defensible and documented —
and it is still a **divergence in a shared rule**, which is the kind of thing
that should be read by someone other than its author before it becomes
precedent.

It is recorded here, named in `LIMITATIONS.md` §2, named in the README's
refusal section, and raised in the pull request that introduces this package.
If the arbitration goes the other way, the change is mechanical: the
`_token_count` function in `extract.py` returns `None`, and every observation
becomes a refusal.

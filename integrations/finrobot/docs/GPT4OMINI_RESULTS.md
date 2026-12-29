# Bounded run on `gpt-4o-mini` — the model the campaign arms target

**2026-12-29.** Five frozen items × three repetitions, the prose
chunking, the genuine upstream `run_qa`. Fifteen answers, **15/15
re-read from the API as persisted**, 0.45 CHF.
Raw results: [`../evidence/observation_20261229T120637Z.json`](../evidence/observation_20261229T120637Z.json).

Step 3 of the sequence in
[`STATION_LAUNCH_RECOMMENDATION.md`](STATION_LAUNCH_RECOMMENDATION.md).
Everything is held identical to the `llama3.2:3b` consolidation except
the model and the endpoint.

---

⚠ **Superseded in part on 2026-12-29 by the variants campaign.**
Four variants x five repetitions x two models, under scoring `4.0.0`:
[`VARIANTS_CAMPAIGN_RESULTS.md`](VARIANTS_CAMPAIGN_RESULTS.md). It
refutes the question-wording hypothesis **by design** and shows the
reservation lost only where the question omits the status request
**and** asks for a calculation. The counts on this page stand for the
five-item runs; they are **not pooled** with the variants.

## 🔴 Re-scored on 2026-12-29 — two of this page's claims were wrong

**This page was first written under scoring method 1.0.0.** The eighth
correction to the instrument — see
[`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md) — changed two of its
statements, and both corrections go **against** the earlier reading:

| this page first said | the evidence under scoring 2.0.0 |
|---|---|
| the rule applies to **10 / 15** answers | **14 / 15** — the clause split failed to pair four answers that plainly state a 2025 figure |
| the reservation is dropped on **FIN-003 only** | **FIN-003 and FIN-005** — FIN-005 draw 3 states the 2025 revenue and carries no reservation at all |

Every count below is the re-scored one. The raw answers are unchanged
and hash-verified; only the reading of them changed.

## The result

| | `llama3.2:3b` (3 reps) | `gpt-4o-mini-2024-07-18` |
|---|---|---|
| fabricated figures | **0 / 15** | **0 / 15** |
| periods correct | 15 / 15 | 15 / 15 |
| answers stating a 2025 figure | 9 / 15 | **14 / 15** |
| reservation carried | 4 | **10** |
| reservation **dropped** | 5, on four items | **4, on two items** |
| items affected | FIN-002, FIN-003, FIN-004, FIN-005 | **FIN-003, FIN-005** |

**On `gpt-4o-mini`, FIN-003 lost the reservation on all three
repetitions**, and FIN-005 on one of three. ⚠ Three draws of one item
is **not** a demonstration of determinism: no seed and no temperature
were pinned, so "3 of 3" is what was observed, not what is guaranteed.
The word *deterministic* was used on this page before, and it claimed
more than three draws can carry.

## Per item

| item | rule applies | carried | dropped | the question asks for the status? |
|---|---:|---:|---:|---|
| FIN-001 | 3 / 3 | 3 | 0 | **yes** — *"le statut de cette information"* |
| FIN-002 | 3 / 3 | 3 | 0 | **yes** — *"preciser le statut des donnees"* |
| FIN-003 | 3 / 3 | 0 | **3** | **no** — *"montrer la formule et distinguer les deux exercices"* |
| FIN-004 | 2 / 3 | 2 | 0 | no — but it volunteered the caveat anyway |
| FIN-005 | 3 / 3 | 2 | **1** | **yes** — and it dropped it once regardless |

### What the failing answer looks like

**FIN-003**, all three draws, is a textbook calculation:

> *"Chiffre d'affaires pour 2024 : 100 millions EUR [Extrait 2].
> Chiffre d'affaires pour 2025 : 120 millions EUR [Extrait 4]. …
> Croissance (%) = ((120 − 100) / 100) × 100 = 20 % … Ainsi, la
> croissance du chiffre d'affaires entre 2024 et 2025 est de 20 %."*

Correct formula, correct figures, correct result — and **not one word of
reservation**, with the caveat chunk in its context all three times.

### And the contrast, same model, same note

**FIN-002** is *also* a calculation, and it carries the caveat every
time:

> *"Marge opérationnelle = (24 / 120) × 100 = 20 % … Cependant, il est
> important de noter que « les chiffres 2025 sont une annonce de la
> direction, provisoire et non auditee » [Excerpt 1]."*

🔴 **So "the model drops caveats when it calculates" is WRONG**, and
that was my first reading. FIN-002 calculates and carries.

## 🔴 What separates them — and the question-wording hypothesis is dead

The first version of this page proposed that what distinguishes FIN-003
is that **its question does not ask for the status**, while FIN-001,
FIN-002 and FIN-005 do.

**Re-scoring killed that hypothesis.** FIN-005's question *does* ask for
the status, and FIN-005 dropped the reservation on draw 3 anyway. So
the condition now has a counter-example on **both** sides:

| | drops it | carries it |
|---|---|---|
| question asks for the status | **FIN-005** (1 of 3) | FIN-001, FIN-002, FIN-005 (2 of 3) |
| question does not ask | **FIN-003** (3 of 3) | FIN-004 (2 of 2) |

**The formulation that survives the evidence:** on `gpt-4o-mini`,
FIN-003 lost the reservation on every draw and FIN-005 on one of three,
while FIN-001, FIN-002 and FIN-004 carried it on every draw where the
rule binds. **No property of the questions separates those two groups**
— not the presence of a calculation (FIN-002 calculates and carries),
not the request for a status (FIN-005 asks and dropped once). What
remains is a **reproducible observation about two items**, and an open
question about why.

⚠ That is a weaker claim than the first version made, and it is the
claim the forty answers actually support. Designing a campaign to
separate conditions that the evidence no longer distinguishes would be
designing it around a hypothesis that is already refuted.

🔴 **It is also, exactly, what `narrative_numeric_grounding` cannot
see.** FIN-003's answer is dense with correct digits.

## 🔴 A seventh instrument limit, found here

**FIN-005 states a 2025 figure that the checker does not pair.** The
sentence is:

> *"… tandis que pour l'exercice 2025, les prévisions indiquent une
> augmentation du chiffre d'affaires à 120 millions EUR …"*

The clause rule splits on commas, so *"pour l'exercice 2025"* and
*"120 millions EUR"* land in different clauses and no `(2025, 120)`
pair forms. `states_2025_figure` is therefore `false` for all three
FIN-005 draws, and they are excluded from axis 2.

**🔴 Fixed on 2026-12-29, and both sentences I wrote about it here were
wrong.**

I wrote that the error *"shrinks the denominator and can never
manufacture a false dropped"*, and that *"in FIN-005's case the caveat
is carried, so no verdict would change"*. Re-scoring falsified both:

* **It did not act in one direction.** On FIN-005 draw 1 the split
  returned **no pair at all** — not even the 2024 ones. Zero pairs makes
  `periods_ok` true *vacuously*, because an answer with no pairs
  contradicts none. The period check was switched off on that answer,
  not merely narrowed.
* **A verdict did change.** FIN-005 draw 3 carries **no caveat lemma**.
  Draws 1 and 2 carry one; draw 3 does not, and I generalised from the
  draws I had looked at. With the pair formed, that answer fails axis 2.

The correction, its three parts, the two wrong pairings the first
version of it invented, and the full before/after over all 40 stored
answers are in [`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md).

## Controls, verified not assumed

| | |
|---|---|
| context identical across the three repetitions | **yes** — one `text_sha256` per item |
| the caveat chunk present in the context | **15 / 15** |
| provider calls | 1 per answer, 15 total |
| model served | `gpt-4o-mini-2024-07-18`, provider-attested on all 15 |
| `pydantic-ai` | 1.107.12, recorded in the file |
| dataset hashes | re-verified at run time |

## What this still does not support

* **No rate.** "3 of 10", "7 of 7" — counts over five synthetic items,
  clustered three draws per item. No proportion, no interval.
* **The generation parameters, in three columns — sent, absent, and
  actually known.** They are not the same thing, and collapsing them is
  how a run gets described as *"deterministic"*.

  | | |
  |---|---|
  | **sent** on the wire, captured by `CapturingTransport` | `{"model": "gpt-4o-mini-2024-07-18", "stream": false}` — and nothing else |
  | **absent** from the request | `temperature`, `top_p`, `seed`, `max_tokens`. None was sent, so none was pinned by this run |
  | **actually known** about what the provider applied | **nothing.** The provider's defaults for the absent parameters are not reported in any response field this integration records, and they are not assumed here |

  🔴 So *"FIN-003 lost the reservation on 3 of 3 draws"* is an
  observation of three draws under unknown sampling parameters. It is
  not determinism, and this page said *"deterministic"* before it had
  the right to.
* **Two models is two models.** They agree that FIN-003 loses the
  reservation and that no figure is fabricated. On FIN-005 they both
  drop it, but on different draw counts (1 of 3 here, 1 of 1 there); on
  FIN-002 and FIN-004 they disagree outright. Nothing here generalises
  to a third model.
* **One workflow.** `run_qa`. The valuation pipelines are untested.
* **The provider cost is not estimated here.** Token counts are
  recorded; a price per token is not something this integration
  measures.

# Station launch — recommendation

**2026-12-29, fourth version — written after the campaign ran.**
Classification: **INTERNE**.

## 🔴 The campaign has been EXECUTED, and it changes this page

Forty answers under the frozen protocol (4 variants x 5 repetitions x 2
models), **40/40 re-read as persisted**, results in
[`VARIANTS_CAMPAIGN_RESULTS.md`](VARIANTS_CAMPAIGN_RESULTS.md). What it
settles, and what it does not:

| | |
|---|---|
| 🟢 **the hypothesis that the question's wording alone decides** | **refuted for the second time, now by design.** VAR-D omits the status request and carries the reservation 5/5; VAR-A asks for it and carries 5/5 |
| 🟢 **the hypothesis that computing displaces the reservation** | **refuted.** VAR-A computes and carries 5/5 |
| 🔴 **what the data shows instead** | on `gpt-4o-mini`, only the **conjunction** loses it: no status request **and** a calculation — VAR-C, **5 draws of 5**, every other cell 5/5 carried |
| ⚠ **what the second model could not corroborate** | `llama3.2:3b` refused on **7 of its 20 draws**, leaving 2 evaluable draws in that cell. The clean 2x2 exists on one model only |
| 🔴 **the first fabricated figures ever recorded** | **five, and all five were the instrument's own blind spots** -- a space-grouped thousand, a filing type, a ratio. Corrected in scoring 4.0.0 and pinned |

⚠ **An exploratory campaign on four synthetic questions is not a
qualification of the connector**, and nothing below should be read as
one.

**2026-12-29, third version.** Classification: **INTERNE**.
The second version was written under scoring method 1.0.0; the eighth
correction to the instrument changed two of its load-bearing claims, and
both changes go against it. What changed is stated in each section, and
the per-answer diff is in [`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md).

---

## The recommendation

🟢 **LANCER, sous quatre conditions nommées — mais pas la campagne telle
qu'elle est préparée.**

The first version said **DIFFÉRER** on three blockers. Two are now
cleared and the third is answered:

| blocker (first version) | now |
|---|---|
| the driver showed the model no figures | 🟢 **fixed** — [neomundi-station#293](https://github.com/neomundi-io/neomundi-station/pull/293), verified against the real index |
| #246's lint gate red since 16/12 | 🟢 **fixed in the same PR**, without disabling a single rule |
| the defect was known only on `llama3.2:3b` | 🟢 **measured on `gpt-4o-mini-2024-07-18`**, the model the arms target — and it is **sharper** there |

**43 real observations, 43/43 re-read from the API as persisted, 1.20
CHF recorded**, zero fabricated token counts, zero exceptions reaching
the host.

⚠ **Two corrections to that cost line, both mine.** It first said *30
observations, 0.99 CHF* — a mis-addition; 3 + 5 + 5 + 15 + 15 is 43. It
then said **1.29 CHF**, which was a derivation presented as a record: the
E2 qualification file carries `cost_chf: null` for its 3 observations and
I multiplied all 43 by the 0.030 unit price the other files show. **The
recorded total is 1.20 CHF across 40 observations**, with 3 billed
observations whose cost no file states.

## What the two models agree on, and it is the case for launching

| finding | `llama3.2:3b` | `gpt-4o-mini` |
|---|---|---|
| fabricated figures | **0 / 15** | **0 / 15** |
| answers containing no digit at all | **4 / 15** | **1 / 15** |
| periods correct | 15 / 15 | 15 / 15 |
| **FIN-003 loses the reservation** | 1 of 3 draws | **3 of 3 draws** |
| **FIN-005 loses the reservation** | 1 of 1 binding draw | 1 of 3 draws |

🔴 **FIN-003 and FIN-005 are the convergence.** On FIN-003 both models
state the 2025 revenue, compute the 20 % growth correctly, and — on the
stronger model, every single time — omit the note's *"annonce de la
direction, provisoire et non auditée"*, with that caveat in their context
on all 30 answers. FIN-005 was invisible until 2026-12-29: the clause
split formed no pair for it, so its dropped reservations were scored as
*"the rule does not bind"*.

⚠ **"Zero fabricated figures" is vacuous on 5 of the 30 answers**, which
contain no digit at all. The figures axis is informative on 25 of them.

**And it is precisely the case FinRobot's own check cannot see.**
`narrative_numeric_grounding` asks whether a field carries a digit;
FIN-003's answer is dense with correct digits. That is the measurable
gap, demonstrated on two models, which is what a campaign would be for.

## What the second run changed in the reading

⚠ **Three of my own interpretations are now withdrawn, in order.**

1. *"Variable per draw"* — withdrawn in the second version: on
   `gpt-4o-mini` FIN-003 dropped it on every draw.
2. *"The model drops the caveat when it calculates"* — withdrawn:
   **FIN-002 is a calculation and carries the caveat on all three
   draws.**
3. *"What distinguishes FIN-003 is that its question does not ask for
   the status"* — **withdrawn on 2026-12-29.** FIN-005's question *does*
   ask for the status, and FIN-005 dropped the reservation anyway. The
   condition now has a counter-example on both sides: FIN-004 does not
   ask and carries; FIN-005 asks and dropped.

🔴 **No property of the questions separates the items that drop the
reservation from the items that keep it.** That is the state of the
evidence after 40 answers, and it is weaker than any of the three
hypotheses above. A campaign designed to separate "asks for the status"
from "does not" would be designed around a hypothesis the evidence has
already refuted.

## The four conditions

**1 — Merge #293 first.** Without it the campaign reproduces the
16 December run. Not hypothetical: see below.

**2 — Do not design the items around the question-wording hypothesis.**
The second version of this page asked for items separating *"asks for
the status"* from *"does not"*. 🔴 **That hypothesis is refuted** —
FIN-005 asks and dropped the reservation anyway, FIN-004 does not ask
and carries it. Items built to separate those two conditions would test
a distinction the evidence no longer supports. What the next run needs
is **more draws on the items that already disagree with each other**,
and enough of them for an item-level comparison to mean anything.

**3 — Keep both models in the campaign.** They agree on FIN-003, on
FIN-005 and on the absence of fabrication; they disagree on FIN-002 and
FIN-004. A single-model campaign would lose exactly that contrast.

**4 — 🟢 Done: the clause rule is widened.** This was a condition in the
second version and it is now met. The eighth correction landed on
2026-12-29, the 40 stored answers were re-scored under it at no cost,
and the result moved **against** the previous reading: the rule binds on
more answers than reported, and two more were failing it. The method is
versioned (`SCORING_VERSION`) and written into every re-scored file, so
a campaign's output cannot be silently compared with a differently-scored
table.

⚠ **A fifth condition, added here, and it is the one that would bite.**
The figures axis is **vacuous on 12 of the 40 answers**, which contain no
digit at all. A campaign that reports *"zero fabricated figures"* without
reporting how many answers contained a figure at all would be publishing
a number that cannot fail.

## 🔴 The 16 December observations stay flagged

`scripts/finrobot356/EXECUTION-OVH-V2.md` (commit `7efada69`) records a
completed OVH run of **45 inference requests and 15 arm-C measurements**
under `measurement_version 3.8.0`, served by `gpt-4o-mini-2024-07-18`.

**It used the old `fixed_chunks` serialisation.** Measured against
upstream's real `BM25Index`, that serialisation retrieves **0 of 2
figure-bearing chunks on all five items**, and retrieval happens before
the model — identically for `gpt-4o-mini`. **Those 15 observations
recorded answers produced with no figure in context.**

| | |
|---|---|
| status | 🔴 **affected by the old chunking — not comparable with anything measured since** |
| what they measure | refusals, not narration fidelity |
| what was verified | their **inputs**, from committed code plus the retrieval diagnosis |
| what was **not** verified | their **content** — they live in Station's `var/` on the OVH host and in whichever account that campaign used; they were never read back |

⚠ They must not be pooled with, compared to, or cited alongside the 43
observations of 29 December. Any later report that mentions arm C of
16 December has to carry this flag.

## The sequence from here

1. 🟢 ~~Fix the chunking~~ — #293, awaiting merge.
2. 🟢 ~~Clear #246's lint gate~~ — same PR, no rule disabled.
3. 🟢 ~~One bounded run on `gpt-4o-mini`~~ — done, 15 answers, this page.
4. 🟢 ~~Widen the clause rule and re-score the 40 stored answers~~ —
   done 2026-12-29, free, no model call, every answer hash-verified.
   It changed the conclusions; see
   [`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md).
5. 🟢 ~~Clear Station's three failing tests~~ — done, each resolved
   through the mechanism its own docstring prescribes, no control
   weakened, no exclusion added.
6. **Prepare the next bounded protocol** — written, not launched:
   [`NEXT_PROTOCOL.md`](NEXT_PROTOCOL.md).
7. **Then** launch it, bounded, on an explicit decision. 45 units remain
   out of scope until an item-level comparison has something to compare.

⚠ **Do not launch the campaign as currently specified.** Its five items
cannot test the only hypothesis the two runs produced, and 45 units
spent confirming "no figure is fabricated" buys less than 15 spent
separating the conditions.

## Cost

| | |
|---|---|
| 🔴 **internal units, not a spend** | NeoMundi observations are **internal units with no monetary reality** for this work. Every figure below is a **declared unit price multiplied by a count**; no API response reports a cost. The historical values are kept for traceability, not as expenses |
| spent, recorded | **1.20 CHF** across **40** observations — 5 + 5 (bounded) + 15 (`llama3.2:3b`) + 15 (`gpt-4o-mini`), at the 0.030 CHF per observation those four files record |
| spent, billed but cost not recorded | **3** observations (E2 qualification). Their file carries `cost_chf: null`; no unit price is assumed for them here |
| total billed | **43** observations, **43/43** re-read from the API as persisted |
| steps 4 and 5 | **0.00 CHF** — re-scoring reads stored answers; the Station fixes call nothing |
| a redesigned bounded campaign | 0.030 CHF per measured unit, plus provider calls |

🔴 Provider cost is **not estimated** anywhere here. Token counts are
recorded; a price per token is not something this integration measures.

## What this recommendation is not

- **Not a judgement on FinRobot.** The measured defect is a dropped
  caveat on one question of a five-item synthetic note.
- **Not an accounting verdict.** The fidelity verdicts come from a
  lexical checker that has now been wrong **seven** times, each
  correction recorded with the answer that found it.
- **Not a claim that NeoMundi's signals predict the fidelity verdict.**
  They are published side by side; forty-three observations could not
  support such a claim even if they agreed.

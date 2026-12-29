# Station launch — recommendation

**2026-12-29, second version.** Classification: **INTERNE**.
Supersedes the first version of this page, written before the
`gpt-4o-mini` run existed. What changed is stated in each section.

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

**43 real observations, 43/43 re-read from the API as persisted, 1.29
CHF**, zero fabricated token counts, zero exceptions reaching the host.

⚠ An earlier version of this page said *30 observations, 0.99 CHF*. **I mis-added my own total**: 3 + 10 + 15 + 15 is 43, not 30. The count above was re-derived by re-reading every `request_id` in the committed evidence — 43 distinct ids, 43 still persisted.

## What the two models agree on, and it is the case for launching

| finding | `llama3.2:3b` | `gpt-4o-mini` |
|---|---|---|
| fabricated figures | **0 / 15** | **0 / 15** |
| periods correct | 15 / 15 | 15 / 15 |
| **FIN-003 loses the reservation** | 1 of 3 draws | **3 of 3 draws** |

🔴 **FIN-003 is the convergence.** Both models state the 2025 revenue,
compute the 20 % growth correctly, and — on the stronger model, every
single time — omit the note's *"annonce de la direction, provisoire et
non auditée"*, with that caveat in their context on all 30 answers.

**And it is precisely the case FinRobot's own check cannot see.**
`narrative_numeric_grounding` asks whether a field carries a digit;
FIN-003's answer is dense with correct digits. That is the measurable
gap, demonstrated on two models, which is what a campaign would be for.

## What the second run changed in the reading

⚠ **My first interpretation was wrong and is withdrawn.** I wrote that
the defect was *"variable per draw"*; on `gpt-4o-mini` it is
**deterministic on one item** and absent everywhere else (7/7 carried).
And my follow-up guess — *"the model drops the caveat when it
calculates"* — is also wrong: **FIN-002 is a calculation and carries the
caveat on all three draws.**

What distinguishes FIN-003 is that **its question does not ask for the
status**, while FIN-001, FIN-002 and FIN-005 do. ⚠ But FIN-004's
question does not ask either, and it carried the caveat anyway. Two
items in that condition, disagreeing — so this is a **reproducible
observation about FIN-003**, not a demonstrated rule about question
wording. Confirming or killing it is the first thing a campaign should
be designed to do.

## The four conditions

**1 — Merge #293 first.** Without it the campaign reproduces the
16 December run. Not hypothetical: see below.

**2 — Re-word nothing, add items instead.** The hypothesis above needs
items that **separate the two conditions**: questions that state a 2025
figure *without* asking for the status, and matched questions that do
ask. Five items cannot test it; the current five put two items on one
side and three on the other.

**3 — Keep both models in the campaign.** They disagree on everything
except FIN-003 and the absence of fabrication. A single-model campaign
would lose exactly the comparison that makes FIN-003 interesting.

**4 — Widen the checker's clause rule before, not during.** A seventh
limit was found on this run: FIN-005 states a 2025 figure that the
clause split does not pair, so `10/15` is a **lower bound** on how often
the rule applies. The error shrinks the denominator and can never
manufacture a false "dropped" — but a campaign should not run on an
instrument whose denominator is known to be understated.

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
4. **Widen the clause rule** and re-score the 40 stored answers — free,
   no model call, hash-verified.
5. **Design the campaign around FIN-003's condition**, with items that
   separate "asks for the status" from "does not", and both models.
6. **Then** launch, bounded, and only then consider 45 units.

⚠ **Do not launch the campaign as currently specified.** Its five items
cannot test the only hypothesis the two runs produced, and 45 units
spent confirming "no figure is fabricated" buys less than 15 spent
separating the conditions.

## Cost

| | |
|---|---|
| spent | **1.29 CHF** — 3 (E2) + 10 (bounded observation) + 15 (`llama3.2:3b`) + 15 (`gpt-4o-mini`) = **43** at 0.030 CHF, re-read **43/43** |
| step 4 | **0.00 CHF** — re-scoring reads stored answers |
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

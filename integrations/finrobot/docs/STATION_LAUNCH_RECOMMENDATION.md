# Station launch — recommendation

**2026-12-29.** Classification: **INTERNE**. Asked for after the
consolidation run of fifteen answers.

---

## The recommendation

🔴 **DIFFÉRER — do not launch a Station campaign yet. Three blockers,
all of them cheap to clear, none of them about the measurement chain.**

The measurement chain is ready: 28 real observations across E2,
the bounded observation and the consolidation, **28/28 re-read from the
API as persisted**, `measurement_version 3.8.0`, 0.54 CHF, zero
fabricated token counts, zero exceptions reaching the host.

What is not ready is the **campaign** around it.

## Blocker 1 — the campaign driver would have measured the wrong thing, and once already did

🔴 **Not a hypothesis.** A campaign ran on OVH on **2026-12-16**: 45
inference requests, 15 arm-C measurements under `measurement_version
3.8.0`, `gpt-4o-mini-2024-07-18`
(`scripts/finrobot356/EXECUTION-OVH-V2.md`, commit `7efada69`).

It used the `fixed_chunks` JSON serialisation. Measured here against
upstream's real `BM25Index`: that serialisation retrieves **0 of 2
figure-bearing chunks on all five items**, and retrieval happens before
the model, identically for any model. **Those 15 observations therefore
recorded answers produced with no figure in context.**

| | |
|---|---|
| **state** | fixed in [neomundi-station#293](https://github.com/neomundi-io/neomundi-station/pull/293), **not merged** |
| **verification** | the driver's own function, run against the real index: every item now sees at least one figure-bearing chunk |
| **what closes it** | merging #293 into #246 |

⚠ Launching before that merge reproduces the 16 December run.

## Blocker 2 — #246 cannot merge: its own CI gate is red

`lint, types, tests` on [neomundi-station#246](https://github.com/neomundi-io/neomundi-station/pull/246)
has been **failing since 2026-12-16**. `ruff check .` rejects
`scripts/finrobot356/adapter.py`, `run.py` and `test_adapter.py` —
import ordering, missing annotations, imports below top level.

This is **independent of the chunking fix** and was not introduced by it.
Station's own `CLAUDE.md` §10 defines "terminé" as including a green CI,
so the pull request cannot be merged as it stands.

| | |
|---|---|
| **state** | pre-existing, untouched |
| **why not fixed here** | ~170 cosmetic corrections mixed into a substantive fix make the fix unreviewable. The file #293 adds does pass. |
| **what closes it** | a separate lint pass on `scripts/finrobot356/`, by that PR's author |

## Blocker 3 — the observation it would run has one model and no seed

The consolidation establishes the failure mode on `llama3.2:3b`. The
campaign's arms target `gpt-4o-mini-2024-07-18`. **Nothing measured here
transfers**: the 16 December run used that model but under the broken
serialisation, so it says nothing about narration fidelity.

A campaign launched now would be the **first** measurement of the
phenomenon on its own model — which is a reason to run it, but means it
cannot be presented as confirming anything established so far.

| | |
|---|---|
| **what closes it** | one bounded run on `gpt-4o-mini` after #293 — five items, three repetitions, fifteen calls — before any 45-unit campaign |

## What the consolidation did establish, and what it licenses

| finding | strength |
|---|---|
| **No fabricated figure in 15 answers.** Every figure stated was the note's, in the right period. | 🟢 solid for this model and corpus |
| **The reservation is dropped on 3 distinct items** (FIN-002, FIN-003, FIN-004), 4 of the 8 answers where the rule binds. | 🟢 **confirmed as a finding, not run-to-run noise** |
| **Its occurrence is variable per draw** — FIN-002 carried on rep 1, dropped on 2 and 3; FIN-003 dropped only on rep 2. | 🟢 measured, and it is why one run could not have decided |
| **The caveat was in context on 15/15** answers — verified on the messages actually sent, not recomputed. | 🟢 so every drop is a drop, not an absence |
| Any of this on another model, at volume, or on another workflow. | 🔴 **not established** |

🔴 **This is exactly the defect FinRobot's native check cannot see.**
`narrative_numeric_grounding` asks whether a field contains a digit; the
four failing answers are full of digits, all correct. That is the
specific, demonstrated gap a NeoMundi measurement sits in — and it is the
strongest argument for a campaign, once the three blockers are cleared.

## The sequence, in order

1. **Merge [#293](https://github.com/neomundi-io/neomundi-station/pull/293) into #246.** Without it a campaign measures refusals.
2. **Clear #246's lint gate.** Separate pass, its author's call.
3. **One bounded run on `gpt-4o-mini`** — five items × three repetitions, fifteen calls, ~0.45 CHF of measurement. Compare against the fifteen in `CONSOLIDATION_RESULTS.md`.
4. **Then** decide the 45-unit campaign, with its question written from what step 3 shows.

⚠ **Do not compress steps 3 and 4.** Launching 45 units to discover what
15 would have told you is how the 16 December run came to measure
nothing.

## Cost, stated plainly

| | |
|---|---|
| spent so far | **0.54 CHF** — 3 (E2) + 10 (observation) + 15 (consolidation) observations at 0.030 CHF |
| step 3 above | ~0.45 CHF of measurement; the provider cost of 15 `gpt-4o-mini` calls is not estimated here |
| the prepared 45-unit campaign | 15 measured units on arm C = 0.45 CHF, plus 45 provider calls |

🔴 Provider cost is **not estimated** anywhere in this document. The
16 December run reports served tokens per arm; a price per token is not
something this integration measures.

## What this recommendation is not

- It is **not** a judgement on FinRobot. The one measured defect is a
  dropped caveat by a 3-billion-parameter model on a synthetic note.
- It is **not** an accounting verdict. The fidelity verdicts come from a
  deterministic lexical checker that has been wrong six times and carries
  its own limits.
- It does **not** claim the NeoMundi signals predict the fidelity
  verdict. They are published side by side; twenty-eight observations
  could not support such a claim even if they agreed.

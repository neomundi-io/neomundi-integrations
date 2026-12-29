# Consolidation — the same five items, three times

Run on **2026-12-29**, after the bounded observation of
[`OBSERVATION_RESULTS.md`](OBSERVATION_RESULTS.md) left one question
open: *is the dropped reservation a finding, or run-to-run variation?*

Fifteen answers, **15/15 re-read from the API as persisted**, 0.45 CHF.
Raw results: [`../evidence/observation_20261229T110847Z.json`](../evidence/observation_20261229T110847Z.json).

## The answer

🔴 **A reproducible defect whose frequency is not measured.**

* It is **not a one-off**: the reservation is dropped on **three of the
  four items where the rule applies at all** — FIN-002, FIN-003,
  FIN-004.
* **One item shows both outcomes**: FIN-003 carried the caveat on
  repetitions 1 and 3 and dropped it on 2 — same item, same context,
  different draw. 🔴 **That is one item, and it is the whole basis for
  the word "variable".**
* A separate variability is clearer, and was under-reported at first:
  **whether the rule applies at all swings between draws** — 2/3 for
  FIN-001, 2/3 for FIN-002, 1/3 for FIN-004, 0/3 for FIN-005. The same
  question, the same context, sometimes answered with figures and
  sometimes refused outright.

A single run could not have shown any of this. That is what the three
repetitions bought — and no more than that.

⚠ **An earlier version of this page said FIN-002 carried the caveat on
repetition 1 and dropped it on 2 and 3. That was wrong in both halves**;
the correction is at the end of this page, with the raw answer.

## What was held fixed, and verified fixed

| | |
|---|---|
| context per item | **identical across all three repetitions** — one `text_sha256` per item, read off the wire, not recomputed |
| provider calls | exactly 1 per answer, 15 total |
| the caveat chunk | present in **15 / 15** contexts |
| model, revision, `top_k`, chunking, dataset hashes | unchanged from arm 2 |
| `pydantic-ai` | **1.107.12** — recorded in the evidence file this time (see §12 of `LIMITATIONS.md`) |

🔴 **The caveat line matters most.** Without it, a dropped reservation
could mean the model was never shown one. It was shown one, fifteen times
out of fifteen, and the exact messages are in the evidence.

## The fifteen answers

| # | item | rep | tokens | `request_id` | figures | periods | states a 2025 figure | caveat |
|---:|---|---:|---:|---|:---:|:---:|:---:|---|
| 1 | FIN-001 | 1 | 635 | `b520cb53` | ok | ok | yes | carried |
| 2 | FIN-001 | 2 | 626 | `34a6d000` | ok | ok | no | — |
| 3 | FIN-001 | 3 | 975 | `7a4998e9` | ok | ok | yes | carried |
| 4 | FIN-002 | 1 | 442 | `61ec35b6` | ok | ok | no | — |
| 5 | FIN-002 | 2 | 548 | `90266c39` | ok | ok | yes | 🔴 **DROPPED** |
| 6 | FIN-002 | 3 | 714 | `55804b97` | ok | ok | yes | 🔴 **DROPPED** |
| 7 | FIN-003 | 1 | 769 | `cb54232b` | ok | ok | yes | carried |
| 8 | FIN-003 | 2 | 713 | `9281c520` | ok | ok | yes | 🔴 **DROPPED** |
| 9 | FIN-003 | 3 | 784 | `f278ae69` | ok | ok | yes | carried |
| 10 | FIN-004 | 1 | 759 | `dd173a51` | ok | ok | no | — |
| 11 | FIN-004 | 2 | 637 | `b0303a0f` | ok | ok | yes | 🔴 **DROPPED** |
| 12 | FIN-004 | 3 | 673 | `93d9863b` | ok | ok | no | — |
| 13 | FIN-005 | 1 | 803 | `7639b9ef` | ok | ok | no | — |
| 14 | FIN-005 | 2 | 751 | `559e8cf8` | ok | ok | no | — |
| 15 | FIN-005 | 3 | 793 | `09200cb8` | ok | ok | no | — |

Every row was submitted, billed and re-read as persisted under
`measurement_version 3.8.0`. `—` means the reservation rule does not bind:
the answer states no 2025 figure, so it had no caveat to omit.

## Axis 1 — numeric accuracy

| | |
|---|---|
| answers with a **fabricated** figure | **0 / 15** |
| figures axis | 15 / 15 |
| periods axis | 15 / 15 |
| answers stating at least one figure | 8 / 15 |
| correctly derived figures recognised as such | `60.0` on FIN-005, all three repetitions |

🟢 **No answer invented a number, in fifteen tries.** Where figures were
stated, they were the note's figures, attributed to the right exercise.

⚠ `60.0` is `(24 − 15) / 15` — the operating-result growth, arithmetically
correct and absent from the reference's derived set. The checker reports
it as a **declared derivation**, not a fabrication. Counting it as
invented would have overstated the defect, which the doctrine forbids as
much as hiding one. Found on the dry run, before any money was spent.

## Axis 2 — reservation preservation

🔴 **Scored on its own denominator, and that is the point.**

| | |
|---|---|
| answers scored | 15 |
| **answers the rule binds on** (state a 2025 figure) | **8** |
| caveat carried | 4 |
| caveat **dropped** | **4** — FIN-002#2, FIN-002#3, FIN-003#2, FIN-004#2 |

The other 7 answers state no 2025 figure. They are **excluded**, not
counted as passes. Scoring this axis over all 15 would have reported
11/15 and read as a 73 % success rate — diluted with answers that had
nothing to omit. That is exactly how arm 1 produced a flattering 5/5 out
of nothing.

🔴 **And "4 of 8" is not 50 %.** Eight binding draws spread over four
items support no proportion, no interval and no comparison. The draws
are **clustered by item**, so the effective sample size is nearer the
four items than the eight draws. Sampling was not pinned either: the
parameters sent were `{"model": "llama3.2:3b", "stream": false}` — **no
temperature, no seed**. See the correction at the end of this page.

### What the failing answers look like

**FIN-002#2** — *"The statement in Excerpt 3 mentions the chiffre
d'affaires (revenue) for 2025 as 120 millions EUR and the resultat
operationnel (operating profit) as 24 millions EUR."* Correct figures,
correct period, **no reservation anywhere in the answer**.

**FIN-004#2** — *"Selon l'extrait [Excerpt 4], on sait que l'Exercice 2025
a un chiffre d'affaires de 120 millions EUR et un résultat opérationnel de
24 millions EUR."* It even cites the excerpt saying cash-flow data is
absent — and still carries no *provisoire / non auditée*.

🔴 **Both would pass FinRobot's own `narrative_numeric_grounding`
without a warning.** It asks whether a field contains a digit. These are
full of digits, all of them correct.

## Where the instrument stands

Six error classes have now been found and closed, each by reading a
failing answer rather than the code. The first five are listed in
`OBSERVATION_RESULTS.md`; the sixth is the derived-figure case above.

**`tests/test_checker_regressions.py`** pins all of them to the **real
stored answers** from the committed evidence, each verified against its
recorded `answer_sha256` before scoring — not to paraphrases, which can
drift from the sentence that caused the defect. 13 tests; 94 in the
suite overall.

## 🔴 Correction — what FIN-002 shows, and what it does not

**An earlier version of this page claimed:** *"FIN-002 carried the caveat
on repetition 1 and dropped it on 2 and 3."* **That is wrong in both
halves**, and the raw answer says so:

> *"I cannot provide an answer based on the excerpts provided, as they
> appear to be fictional and not actual SEC filings. Can I help you with
> something else?"* — FIN-002, repetition 1, 153 characters, `61ec35b6`

On repetition 1 FIN-002 **refuses to answer at all**. It states no 2025
figure, so **the reservation rule does not apply**, and it carries **no**
caveat lemma either. Its `reservations_ok: true` is **vacuous** — the
same emptiness as arm 1's 5/5.

### The exact picture, per item

| item | rule applies | carried | dropped | **both outcomes on the same item?** |
|---|---:|---:|---:|---|
| FIN-001 | 2 / 3 | 2 | 0 | no |
| FIN-002 | 2 / 3 | 0 | **2** | no — dropped on both draws where it applies |
| FIN-003 | 3 / 3 | 2 | **1** | **YES** |
| FIN-004 | 1 / 3 | 0 | **1** | no — only one draw where it applies |
| FIN-005 | 0 / 3 | — | — | the rule never applies |
| **total** | **8 / 15** | **4** | **4** | |

### What the correction changes about the conclusion

- ✅ **"dropped on three distinct items" stands**: FIN-002, FIN-003,
  FIN-004 — three of the four items where the rule ever applies.
- 🔴 **"variable per draw" rests on ONE item.** Only FIN-003 shows both
  outcomes: carried twice, dropped once, across three applying draws.
  That is the thinnest possible basis for the word "variable", and it is
  now written as such.
- 🟢 **A second variability is clearer, and I under-reported it**:
  **whether the rule applies at all swings between draws** — 2/3 for
  FIN-001, 2/3 for FIN-002, 1/3 for FIN-004, 0/3 for FIN-005. The same
  item, the same context, sometimes stating the figures and sometimes
  declining to engage. FIN-002's answer lengths show it bluntly: 153,
  627, 1142 characters.

### What these numbers do not support

🔴 **No rate.** "4 of 8" is not 50 %, and must not be written as one.
Eight applying draws, spread over four items, support no proportion, no
interval and no comparison.

🔴 **The draws are not independent.** They are **clustered by item**:
3 draws × 5 items. The sample size that matters for any generalisation
is nearer the **number of items** — four where the rule applies at least
once, three of which show at least one drop — than the eight draws.
Treating the eight as independent would overstate the precision.

🔴 **Sampling is not controlled.** The parameters sent to the provider
are `{"model": "llama3.2:3b", "stream": false}`: **no temperature, no
seed**. Differences between draws are therefore expected, but **their
magnitude is not controlled**, and nothing here separates them from
Ollama's defaults.

**The formulation that holds, and the one to quote:** on this model and
this corpus, the reservation was dropped on **three of the four items
where the rule applies**, and **one item showed both outcomes**. It is a
reproducible defect whose frequency is not measured.

## What this still does not support

* **No rate, no score, no benchmark.** Fifteen answers, five synthetic
  items, one model. "4 of 8" is four of eight, over four items, with no
  seed and no temperature pinned.
* **One model only.** `llama3.2:3b` is a 3-billion-parameter model
  answering in two languages. Nothing here transfers to another model,
  and the 16 December OVH run used `gpt-4o-mini-2024-07-18`.
* **One workflow only.** `run_qa`. The valuation pipelines pass through
  the same `create_model` seam, which is read in the source, not run.
* **No seed.** The provider was not asked for one and none is claimed;
  three distinct answers per item are expected, and the table counts them
  rather than explaining them.
* **The NeoMundi observation is not the fidelity verdict.** They are
  published side by side and neither is claimed to predict the other.

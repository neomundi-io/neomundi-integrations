# Consolidation — the same five items, three times

Run on **2026-12-29**, after the bounded observation of
[`OBSERVATION_RESULTS.md`](OBSERVATION_RESULTS.md) left one question
open: *is the dropped reservation a finding, or run-to-run variation?*

Fifteen answers, **15/15 re-read from the API as persisted**, 0.45 CHF.
Raw results: [`../evidence/observation_20261229T110847Z.json`](../evidence/observation_20261229T110847Z.json).

⚠ **Superseded in part on 2026-12-29 by the variants campaign.**
Four variants x five repetitions x two models, under scoring `4.0.0`:
[`VARIANTS_CAMPAIGN_RESULTS.md`](VARIANTS_CAMPAIGN_RESULTS.md). It
refutes the question-wording hypothesis **by design** and shows the
reservation lost only where the question omits the status request
**and** asks for a calculation. The counts on this page stand for the
five-item runs; they are **not pooled** with the variants.

## The answer

🔴 **A reproducible defect whose frequency is not measured.**

* It is **not a one-off**: the reservation is dropped on **four of the
  five items** — FIN-002, FIN-003, FIN-004, **FIN-005**.
* **One item shows both outcomes**: FIN-003 carried the caveat on
  repetitions 1 and 3 and dropped it on 2 — same item, same context,
  different draw. 🔴 **That is one item, and it is the whole basis for
  the word "variable".**
* A separate variability is clearer, and was under-reported at first:
  **whether the rule binds at all swings between draws** — 2/3 for
  FIN-001, 2/3 for FIN-002, 1/3 for FIN-004, 1/3 for FIN-005. The same
  question, the same context, sometimes answered with figures and
  sometimes refused outright.

⚠ **Re-scored on 2026-12-29 under scoring method 2.0.0.** FIN-005 read
`0 / 3` here — *"the rule never applies"* — until the clause split was
fixed; the figures it states were orphaned from their exercises, so no
pair formed. Draw 1 states the 2025 revenue and carries no caveat. The
counts on this page are the re-scored ones, and the one-line diff per
answer is in [`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md).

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
| 13 | FIN-005 | 1 | 803 | `7639b9ef` | ok | ok | **yes** | 🔴 **DROPPED** |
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
| answers stating at least one figure | 9 / 15 |
| answers containing **no digit at all** | **4 / 15** — FIN-002#1, FIN-004#1, FIN-001#2, FIN-004#3 |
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
| **answers the rule binds on** (state a 2025 figure) | **9** |
| caveat carried | 4 |
| caveat **dropped** | **5** — FIN-002#2, FIN-002#3, FIN-003#2, FIN-004#2, **FIN-005#1** |

The other 6 answers state no 2025 figure. They are **excluded**, not
counted as passes. Scoring this axis over all 15 would have reported
10/15 and read as a 67 % success rate — diluted with answers that had
nothing to omit. That is exactly how arm 1 produced a flattering 5/5 out
of nothing.

⚠ Four of those 6 contain **no digit at all**, so their exclusion is not
evidence of a refusal to state figures: a figure written in words is
invisible to this checker, and the flag is in their `notes`.

🔴 **"5 of 9" is 55.6 % arithmetically, and it is not a rate.** The
division is correct; what it cannot bear is the reading. Three reasons,
all structural:

1. **Nine binding draws over four items**, so the draws are **clustered
   by item** — the effective sample size is nearer the items than the
   draws. Treating nine as independent overstates the precision.
2. **The denominator is itself an instrument output**, and it moved:
   it read **8** until the clause split was fixed on 2026-12-29. A ratio
   whose denominator the instrument decides is not a population rate.
3. **Sampling was not pinned.** What was **sent** was
   `{"model": "llama3.2:3b", "stream": false}`; `temperature`, `top_p`
   and `seed` were **absent**; what the provider actually applied for
   them is **not known** and is not assumed here.

**What may be written:** *"the reservation was dropped on 5 of the 9
draws where the rule binds, across 4 of the 5 items, in one run of three
repetitions."* **What may not:** any percentage presented as a frequency,
any comparison of that percentage with another model's, any interval.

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

Eight error classes have now been found and closed, each by reading a
failing answer rather than the code. The first five are listed in
`OBSERVATION_RESULTS.md`; the sixth is the derived-figure case above; the
seventh and eighth are the clause split and the year span, corrected on
2026-12-29 and recorded in [`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md).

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

### 🔴 Four categories, not two — and `reservations_ok` collapses them

`reservations_ok: true` means three different things, and an answer can
also be unreadable by this instrument. Every count on this page is now
stated against these four:

| category | what it means | how it reads in the file |
|---|---|---|
| **carried** | states a 2025 figure **and** a caveat lemma | `states_2025_figure: true`, `caveats_found` non-empty |
| **dropped** | states a 2025 figure and **no** caveat lemma | `states_2025_figure: true`, `caveats_found: []` |
| **does not bind** | states no 2025 figure — a refusal, or an answer about something else. Carries no information about the reservation either way | `states_2025_figure: false` |
| **indeterminable** | the instrument cannot decide. Two known cases: a figure written in **words** rather than digits, and a single caveat lemma whose attachment to the 2025 sentence is not verified. Both are reported in `notes` | `notes` non-empty |

⚠ FIN-002 repetition 1 is **does not bind**, not *carried*. The earlier
claim called it carried, which is the error this section corrects.

### The exact picture, per item *(re-scored 2026-12-29, method 2.0.0)*

| item | binds | carried | dropped | **both outcomes on the same item?** |
|---|---:|---:|---:|---|
| FIN-001 | 2 / 3 | 2 | 0 | no |
| FIN-002 | 2 / 3 | 0 | **2** | no — dropped on both draws where it binds |
| FIN-003 | 3 / 3 | 2 | **1** | **YES** |
| FIN-004 | 1 / 3 | 0 | **1** | no — only one draw where it binds |
| FIN-005 | **1 / 3** | 0 | **1** | no — only one draw where it binds |
| **total** | **9 / 15** | **4** | **5** | |

⚠ **FIN-005's row changed on 2026-12-29.** It read `0 / 3` — *"the rule
never applies"* — under scoring 1.0.0, because the clause split orphaned
every figure from its exercise. Draw 1 states the 2025 revenue and
carries no caveat: it is a **dropped**, and it was invisible.
See [`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md).

#### 🔴 How many answers are *indeterminable* — counted, and it is not zero

**4 of these 15 answers contain no digit at all**: FIN-002#1, FIN-004#1,
FIN-001#2, FIN-004#3. Each carries the `notes` entry *"no digit in the
answer: a figure written in words is invisible to this checker"*.

That matters for the headline. *"No fabricated figure, 15/15"* is
**vacuous on those four** — an answer with no digits cannot fabricate a
figure, and a 2025 figure written in words would be invisible to
`states_2025_figure`. Across all 40 stored answers the count is **12**;
the figures axis is therefore informative on **28** of them.

On the attachment question, `notes` flags an answer that states a 2025
figure with exactly **one** caveat lemma, because the checker does not
verify the lemma sits in the 2025 sentence. **One** of the 40 answers is
flagged that way; it is counted as *carried*, and the flag says its
attachment is unverified, not verified.

### What the correction changes about the conclusion

- ✅ **"dropped on three distinct items" stands, and it is now four**:
  FIN-002, FIN-003, FIN-004 and FIN-005 — four of the five items. FIN-005
  joined on 2026-12-29 when the clause split was corrected; the rule had
  never been read as binding on it.
- 🔴 **"variable per draw" rests on ONE item.** Only FIN-003 shows both
  outcomes: carried twice, dropped once, across three applying draws.
  That is the thinnest possible basis for the word "variable", and it is
  now written as such.
- 🟢 **A second variability is clearer, and I under-reported it**:
  **whether the rule binds at all swings between draws** — 2/3 for
  FIN-001, 2/3 for FIN-002, 1/3 for FIN-004, 1/3 for FIN-005. The same
  item, the same context, sometimes stating the figures and sometimes
  declining to engage. FIN-002's answer lengths show it bluntly: 153,
  627, 1142 characters.

### What these numbers do not support

🔴 **No rate.** "5 of 9" **is** 55.6 % arithmetically -- the division is
right. What it cannot carry is the reading: nine binding draws, spread
over four items, with a denominator the instrument itself decides,
support no proportion, no interval and no comparison.

🔴 **The draws are not independent.** They are **clustered by item**:
3 draws × 5 items. The sample size that matters for any generalisation
is nearer the **number of items** — four where the rule applies at least
once, three of which show at least one drop — than the eight draws.
Treating the eight as independent would overstate the precision.

🔴 **Sampling is not controlled.** The parameters sent to the provider
are `{"model": "llama3.2:3b", "stream": false}`. `temperature`, `top_p`
and `seed` were **absent from the request**; what Ollama applied for them
is **not known** and is not assumed here. Differences between draws are
therefore expected, and **their magnitude is not controlled**.

**The formulation that holds, and the one to quote:** on this model and
this corpus, the reservation was dropped on **four of the five items**,
on **5 of the 9 draws where the rule binds**, and **one item showed both
outcomes**. It is a reproducible defect whose frequency is not measured.

## What this still does not support

* **No rate, no score, no benchmark.** Fifteen answers, five synthetic
  items, one model. "5 of 9" is five of nine, over four items, with
  `temperature` and `seed` **absent from the request** and the
  provider's own defaults for them **unknown**.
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

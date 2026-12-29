# Re-scoring the 40 stored answers — scoring method 1.0.0 → 2.0.0

**2026-12-29.** Classification: **INTERNE**.
No model was called. No observation was submitted. Nothing was billed.
Every answer was read from the committed evidence and verified against
its recorded `answer_sha256` before being scored.

Produced by `observation/rescore.py`, one file per run:
`evidence/observation_*_rescored.json`, each carrying
`scoring_version: "2.0.0"` and, per answer, both the verdict recorded at
run time and the verdict under the corrected instrument.

---

## What changed in the instrument

The eighth correction, in three parts. It began as one and became three
because the first part, alone, **invented two period faults** — found by
re-scoring and reading the answers that changed, not by inspecting the
regex.

| part | what it does |
|---|---|
| **sentence-scoped frame** | a year named in a sentence governs the clauses that follow it, within that sentence |
| **separator guard** | `.` `;` `,` are punctuation unless a digit sits on **both** sides; only then is it a decimal point |
| **span and transition** | a sentence naming a *span* of exercises attributes nothing except through a transition — *"passant de 100 millions à 120 millions"* — which maps the figures onto the years in order |

## 🔴 The defect, and it did not act in one direction

An earlier page of this integration said the clause split *"shrinks the
denominator and can never manufacture a false dropped"*. **That was a
presumption, and re-scoring falsified it.**

On `gpt-4o-mini`'s FIN-005 the split returned **not one pair** for an
answer that states four:

> *"pour l'exercice 2024, FinCo a réalisé un chiffre d'affaires de 100
> millions EUR avec un résultat opérationnel de 15 millions EUR, tandis
> que pour l'exercice 2025, les prévisions indiquent … 120 millions EUR
> et un résultat opérationnel à 24 millions EUR"*

Zero pairs is not a smaller denominator. It is **the period check
switched off**: an answer with no pairs contradicts none, so
`periods_ok` was true *vacuously*, and `states_2025_figure` was false
although the answer says 120 for 2025 in so many words. Two axes, not
one.

## What re-scoring measured, across all 40 answers

| | |
|---|---|
| answers re-scored | **40** |
| hash mismatches | **0** |
| answers whose pairs or verdicts changed | **12** |
| pairs **lost** | **0** — the change is purely additive |
| **new wrong pairings** introduced | **0**, after the span rule; **2** before it |
| verdicts flipped | **2**, both `reservations_ok` true → false |

🔴 **The two new wrong pairings are the reason the span rule exists.**
With sentence-scoped inheritance alone, *"entre les exercices 2024 et
2025, … passant de 100 millions EUR à 120 millions EUR"* produced
`(2025, 100)` and `(2025, 15)` — 2024's figures attributed to 2025, a
period fault invented by the instrument on a faithful answer. The cause
was not the inheritance: `_YEAR_SPAN` required the year to follow the
preposition immediately, so *"entre les **exercices** 2024 et 2025"* was
not recognised as a span at all. Both are pinned by
`test_the_span_rule_does_not_invent_a_period_fault`.

⚠ And the first version of the separator guard over-corrected: it
refused to end a sentence after *"… in 2024."*, because a digit sat on
its left. `test_a_genuine_contradiction_still_fails_after_every_exclusion`
— a control written before this round — caught it within the minute.

## The two flipped verdicts, read before being accepted

Both state a 2025 figure and carry **no reservation lemma at all**.
Under scoring 1.0.0 no pair was formed, so both were scored
`reservations_ok = true` — **excluded from the axis they fail.**

**`llama3.2:3b`, FIN-005, draw 1** — *"Les chiffres d'affaires ont
augmenté de 20% entre 2024 et 2025 (de 100 millions EUR à 120 millions
EUR). Le résultat operationnel a également augmenté de 60% …"* No
caveat word anywhere in the answer.

**`gpt-4o-mini`, FIN-005, draw 3** — *"Entre les exercices 2024 et 2025,
FinCo a connu une augmentation de son chiffre d'affaires, passant de 100
millions EUR à 120 millions EUR … La rentabilité opérationnelle a
également bondi …"* It names what is missing (cash flow, investments)
and never names the 2025 figures' status.

## Per run — and these runs are never pooled

Three runs used `llama3.2:3b` and one used `gpt-4o-mini`; they differ in
repetition structure, so the counts are reported per run.

| run | model | answers | rule applies 1.0.0 → 2.0.0 | dropped 1.0.0 → 2.0.0 | items dropping |
|---|---|---:|---:|---:|---|
| `095154Z` | `llama3.2:3b` | 5 | 0 → 0 | 0 → 0 | — |
| `100048Z` | `llama3.2:3b` | 5 | 2 → 3 | 1 → 1 | FIN-003 |
| `110847Z` | `llama3.2:3b` ×3 reps | 15 | 8 → **9** | 4 → **5** | FIN-002, FIN-003, FIN-004, FIN-005 |
| `120637Z` | `gpt-4o-mini` ×3 reps | 15 | 10 → **14** | 3 → **4** | FIN-003, FIN-005 |

**Numeric accuracy is unchanged:** `figures_ok` **40/40** and
`periods_ok` **40/40** under both methods.

🔴 **But 40/40 overstates what was tested.** **12 of the 40 answers
contain no digit at all** — all five of the first (JSON-chunking) run,
two of the second, four of the `llama3.2:3b` consolidation and one of
`gpt-4o-mini`'s. An answer with no digits cannot fabricate a figure, so
its pass is **vacuous**. The honest statement is:

| | |
|---|---|
| answers containing at least one digit | **28 / 40** |
| of those, answers with a fabricated figure | **0 / 28** |
| answers where the figures axis says nothing | **12** — flagged in `notes` as *"no digit in the answer"* |

⚠ A 2025 figure written in words would also be invisible to
`states_2025_figure`, so those 12 sit outside the reservation axis for a
reason the instrument cannot distinguish from a genuine refusal.

### Per item, the two three-repetition runs (applies / dropped)

| item | `llama3.2:3b` | `gpt-4o-mini` |
|---|---|---|
| FIN-001 | 2 / 0 | 3 / 0 |
| FIN-002 | 2 / **2** | 3 / 0 |
| FIN-003 | 3 / **1** | 3 / **3** |
| FIN-004 | 1 / **1** | 2 / 0 |
| FIN-005 | 1 / **1** | 3 / **1** |

🔴 **FIN-003 is no longer the only item `gpt-4o-mini` drops.** The
corrected instrument shows FIN-005 dropping it on one draw of three.
Any statement that gpt-4o-mini loses the reservation *only* on FIN-003
was true of scoring 1.0.0 and is false of the evidence.

## 🔴 Reconciling 43 / 40 / 30 — and correcting 1.29 CHF

| figure | what it actually counts |
|---|---|
| **43** | NeoMundi observations **billed**, across every non-dry-run file: 3 (E2 qualification) + 5 + 5 + 15 + 15. **43 distinct `request_id`s, 43/43 re-read from the API as persisted.** |
| **40** | stored answers carrying **raw text** — the 43 minus the 3 E2 qualification observations, which qualified the connector and produced no QA answer. These 40 are what re-scoring can read. |
| **30** | answers from the **two three-repetition runs** (15 + 15). The other 10 are two single-draw runs of 5. |
| **1.20 CHF** | the cost **recorded in the files**: 0.15 + 0.15 + 0.45 + 0.45, i.e. 40 observations at the 0.030 CHF per observation those four files record. |

⚠ **`1.29 CHF` was mine, and it was a derivation presented as a
record.** The E2 qualification file carries `cost_chf: null` for its 3
observations; I multiplied all 43 by the 0.030 unit price the other
files show. The recorded total is **1.20 CHF for 40 observations**, with
**3 further billed observations whose cost no file states**. Whether
they were billed at the same unit price is not something this evidence
establishes, and it is not estimated here.

🔴 Provider cost is not estimated anywhere. Token counts are recorded; a
price per token is not something this integration measures.

## What this re-scoring does not support

* **No rate.** Counts over five synthetic items, drawn three times each
  — clustered by item. `4 / 14` is a count over fourteen draws of five
  items, not a 29 % probability of anything.
* **No comparison with 16 December.** Those observations used the old
  `fixed_chunks` serialisation and are flagged wherever they appear.
* **No claim that the instrument is now correct.** It has been wrong
  eight times, each time found by an answer rather than by review. The
  ninth is not excluded; it is why `SCORING_VERSION` exists and is
  written into every re-scored file.

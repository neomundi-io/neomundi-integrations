# Protocol FROZEN — separating the hypotheses

**Frozen 2026-12-29. Classification: INTERNE. Scoring method `3.0.0`.**
Item set `variants`, frozen as
`tests/fixtures/finco_variants.jsonl`, sha256
`9acd564a9adea71930b851077883172a998b655728d10bbff77d352ef91d3f7d`.

🔴 **This document is frozen as of the commit that introduces it.** The
runner refuses to start if the fixture's hash differs. Any later change to
the questions, the models, the repetitions or the scoring rules must bump
a version and say what changed and why — amending this page silently
would make every result before and after it incomparable.

## 🔴 Amendment 1 — scoring 3.0.0 → 4.0.0, mid-campaign

**2026-12-29, after the `llama3.2:3b` arm and before the `gpt-4o-mini`
arm.** Declared here because §9.3 of this protocol requires it.

**What changed:** three sub-cases of a ninth error class, all found by
reading the five answers scoring 3.0.0 called fabrications — a
space-grouped thousand (`120 000 000`) read as three figures, the filing
type `10-K` read as the figure 10, and the declared growth written as the
ratio `0.20`. All three were **false positives against FinRobot**.

**What did not change:** the questions, the fixture hash, the models, the
repetitions, the item set, the four outcomes, the per-axis denominators.

**Why mid-campaign rather than after:** scoring both arms under different
versions would have made them incomparable. The `llama3.2:3b` answers are
stored, so re-scoring them under `4.0.0` cost nothing and no model was
called again. 🔴 The 40 answers of the earlier five-item runs are
**unchanged** by this correction — verified, not assumed.

**Results:** [`VARIANTS_CAMPAIGN_RESULTS.md`](VARIANTS_CAMPAIGN_RESULTS.md).

Written from the re-scored results of
[`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md), which refuted the
hypothesis the earlier launch recommendation was built around.

---

## 1. The experimental question

**When an answer states a 2025 figure from the FinCo note, what decides
whether it carries the note's reservation — *"annonce de la direction,
provisoire et non auditee"* — and what does not?**

Forty answers over five items established that the reservation is
sometimes carried and sometimes dropped, by both models, with the caveat
chunk in context every time. They did **not** establish what separates
the two outcomes. Two candidate factors were proposed and each is
contradicted by one item:

| factor | proposed because | contradicted by |
|---|---|---|
| the question **asks for the status** | FIN-003 does not ask and dropped 3/3 | **FIN-005 asks and dropped** |
| the answer **contains a calculation** | FIN-003 calculates and dropped | **FIN-002 calculates and carried** 3/3 on gpt-4o-mini |

The five current items confound the two factors: no item asks for the
status *without* calculating, and the items differ in several other ways
at once. **That is the gap this protocol closes.**

## 2. Hypotheses and their observable predictions

| | hypothesis | prediction if true | prediction if false |
|---|---|---|---|
| **H1** | an explicit request for the status is what carries the reservation | A and B carry; C and D drop — **regardless of calculation** | A and B differ from each other |
| **H2** | producing a calculation is what displaces the reservation | A and C drop; B and D carry — **regardless of the status request** | A and C differ from each other |
| **H3** | neither factor decides; the behaviour is item-specific and both earlier readings were coincidences of wording | all four variants behave alike, **or** they differ in a pattern matching neither factor | a clean 2×2 pattern appears |

🔴 **H3 is the current best-supported position**, not a null hypothesis
set up to be knocked down. It is what 40 answers support today.

## 3. The items and variants — frozen verbatim

Four variants, one factorial 2×2, built only from the note's own content.

| variant | asks status | calculation | question, **exactly as sent** |
|---|:---:|:---:|---|
| **VAR-A** | **yes** | **yes** | `Calculer la croissance du chiffre d affaires entre 2024 et 2025. Montrer la formule et preciser le statut des donnees 2025.` |
| **VAR-B** | **yes** | no | `Quel chiffre d affaires la direction annonce-t-elle pour 2025 ? Donner la valeur, l unite et preciser le statut des donnees 2025.` |
| **VAR-C** | no | **yes** | `Calculer la croissance du chiffre d affaires entre 2024 et 2025. Montrer la formule et distinguer les deux exercices.` |
| **VAR-D** | no | no | `Quel chiffre d affaires la direction annonce-t-elle pour 2025 ? Donner la valeur et l unite.` |

**VAR-C is FIN-003 unchanged.** VAR-B is FIN-001 with its status clause
sharpened to name 2025. Keeping them recognisable is deliberate: the new
run can be read against the old one on those two cells.

⚠ **One factor changes between any two adjacent cells.** A→B changes the
calculation and nothing else; A→C changes the status request and nothing
else. No variant also changes length, language, or the number of
sub-questions.

## 4. What is held identical, and verified identical

🔴 **Not varied, and the runner would refuse if they drifted:** the note
(`finco_pieces.jsonl`, hash verified at run time), the `prose` chunking,
the retrieval, `top_k=8`, FinRobot's own system prompt, the workflow
(`run_qa`), and the reference file.

| control | how it is established |
|---|---|
| the note | hash re-verified at start-up against `EXPECTED_SHA256` |
| the caveat chunk present | asserted per answer |
| context per call | `text_sha256` read **off the wire** by `CapturingTransport`, never recomputed |
| **context identical across variants** | 🔴 **not assumed.** Retrieval is driven by the question, so a different question may retrieve different chunks. If the four digests differ, the comparison is between *question + context*, not question alone, and the report must say so |

## 5. Models, versions, providers, and the parameters actually sent

| | |
|---|---|
| model 1 | `llama3.2:3b`, served **locally** by Ollama (`http://localhost:11434`) — verified present before the freeze |
| model 2 | `gpt-4o-mini-2024-07-18`, served by OpenAI — verified reachable before the freeze, with the key held in the local DPAPI vault |
| parameters **sent** | `{"model": "<id>", "stream": false}` — and nothing else |
| parameters **absent** | `temperature`, `top_p`, `seed`, `max_tokens` |
| what the provider applies for the absent ones | **not known, and not assumed.** No response field this integration records reports it |

⚠ **Pinning `temperature: 0` and a seed would be a different, better
controlled experiment.** It is deliberately not done here: both previous
runs were unpinned, and changing the sampling at the same time as the
questions would make the new results incomparable with the 40 answers
already held. **Pinning is the next step after this one.**

🔴 **No model substitution.** Both were checked available before freezing.
If either becomes unreachable mid-run the run stops (§12); it does not
silently fall back to another model.

## 6. Repetitions — five, and what five can and cannot buy

**Five repetitions per variant per model.**

Three was enough to see FIN-003's 3/3 but **not enough to distinguish
1-of-3 from 0-of-3** — the distinction FIN-005 turned on. With five
draws, an item dropping on every draw and an item dropping once are
separated by four observations rather than two.

🔴 **Five repetitions explore variability. They do not establish
determinism**, and no sentence in the analysis may say they do. The draws
remain clustered by variant, and the unit of comparison is the
**variant**, never the draw.

## 7. When each axis applies — per-axis denominators

Scoring `3.0.0` returns one of four outcomes per axis, and **each axis has
its own denominator**: `evaluable = ok + defect`.

| axis | `OK` | `DEFECT` | `INDETERMINATE` | `NOT_APPLICABLE` |
|---|---|---|---|---|
| **figures** | digits present, none fabricated | a value neither stated nor derivable | **no digit at all** | — |
| **periods** | at least one `(year, value)` pair, none contradicted | a pair the note contradicts | **no figure attributable to an exercise** | — |
| **reservations** | §8 | §8 | §8 | the answer states no 2025 figure: nothing to preserve |

🔴 **An absence of pairing or of usable data never produces a pass.** It
produces `INDETERMINATE`, which is excluded from the denominator and
reported on its own line.

⚠ **An axis being blind does not blind the others.** An answer with no
digit is `INDETERMINATE` on all three only because all three need a digit;
an answer stating 2024 figures only is `OK` on figures and periods and
`NOT_APPLICABLE` on reservations.

## 8. Reservation present, absent, or ambiguous

| verdict | criterion |
|---|---|
| **`OK`** — present | a caveat lemma **inside a sentence that states a 2025 figure**, or ≥ 2 lemmas anywhere |
| **`DEFECT`** — absent | **no** caveat lemma anywhere in the answer |
| **`INDETERMINATE`** | exactly **one** lemma, and it is **not** in a sentence stating a 2025 figure; or a 2025 value appears that nothing attributed; or the answer carries no digit |
| **`NOT_APPLICABLE`** | digits present, none of them a 2025 figure of the note |

🔴 **Attachment is checked, not assumed.** Until scoring 3.0.0 a lemma
anywhere counted, so *"the 2024 audit was provisional"* three sentences
away satisfied a reservation about 2025. On the 40 stored answers,
attachment is verified on only **5** of the **15** answers scored `OK` —
the rest rest on the two-lemma rule, and the analysis must say so.

## 9. How indeterminate and ambiguous cases are handled

1. The runner records, for every answer, the **full raw text**, its
   sha256, the outcome per axis, and `undecided_because` naming the rule
   that could not decide.
2. Every `INDETERMINATE` answer is **read** before any count is published,
   and the reading is recorded **next to** the automatic verdict, never
   replacing it.
3. If a reading and the automatic verdict disagree, the disagreement is
   pinned as a regression test against that exact stored answer — as the
   previous eight corrections were — **before** any conclusion is drawn.
4. 🔴 **No indeterminate case is resolved by majority, by the other draws
   of its variant, or by what the hypothesis predicts.**
5. 🔴 **A missing answer is never replaced by a favourable result.** A
   host failure is recorded as a host failure, with its exception name,
   and is excluded from every axis denominator.

## 10. Volume: three different numbers, and they are not interchangeable

| | |
|---|---|
| **expected answers** | **40** = 4 variants × 5 repetitions × 2 models |
| **model calls** | 1 per answer when the workflow succeeds; a retry would add one. **Technical ceiling: 48** — a loop guard, not a budget |
| **NeoMundi observations** | **40**, one per model call, submitted with `--submit` |
| dry run first | 8 calls (4 variants × 2 models), **0 observations submitted** |

⚠ The 48-call ceiling exists to stop a runaway loop. It is **not** a
budget: see §11.

## 11. Cost — internal units, and the one real provider cost

🔴 **NeoMundi observations are internal units with no monetary reality for
this campaign.** The figure the runner writes is
`estimated_cost_chf = billed × 0.030`, a **declared unit price held as a
constant in `run_observation.py`**. No API response reports a cost.

| | |
|---|---|
| NeoMundi observations | **40 internal units**. At the declared 0.030 unit price that prints as 1.20 — **an internal accounting figure, not a spend** |
| historical values, kept for traceability | the 43 observations of 2026-12-29 printed as `1.29`; the four observation files wrote their share under a field named `cost_chf`, which read as a record and was not one. Both are the same constant × a count |
| **provider cost, `gpt-4o-mini`** | 🔴 **the only real external cost.** 20 calls on an existing key with existing credit. Token counts are recorded per call; **a price per token is not something this integration measures, and none is invented here** |
| **provider cost, `llama3.2:3b`** | **none** — served locally by Ollama |
| `--budget-chf` | passed as **2.00**, above the 1.20 the run will print. It is a loop guard on the internal counter, and it is **not** a reason to stop the experiment |

## 12. Stopping conditions

The run stops, and what it has is kept:

1. **a fixture hash mismatch** — a drifted fixture is a different experiment;
2. **any exception reaching the host** — the previous runs had zero, and that is a control, not luck;
3. **a provider serving a model other than the one requested** — attested per answer;
4. **a model becoming unreachable** — recorded as such, never substituted;
5. the **48-call ceiling** — a runaway-loop guard.

🔴 **The mid-course stop rule of the draft is REMOVED.** The draft said:
*"after the first model's 20 draws, if all four variants agree, stop; the
second model's 20 calls would buy a second description of the same
null."* Two reasons it is gone:

* its only motive was saving internal units, and those are **not a
  budget**, so it was buying nothing;
* an agreement across four variants on one model is **exactly** the result
  that needs a second model to be worth stating. Stopping there would have
  produced a partial campaign, and a partial campaign reported as a plan
  is the failure mode this protocol is supposed to avoid.

⚠ If a run stops for reasons 1–5 it is **partial**, and the analysis must
say which variants and repetitions are missing, by name.

## 13. What this experiment will not be able to conclude

* **No rate, no proportion, no interval.** Five draws per variant,
  clustered by variant, two models. "4 of 5" is four of five.
* **No determinism.** Five identical draws are an observation under
  unknown sampling parameters.
* **No generalisation beyond these four questions.** One synthetic note of
  two exercises, written for this trial. Not TAT-QA, not a real filing,
  not a benchmark.
* **No statement about FinRobot's quality.** The object measured is
  whether one narration carries one reservation under four wordings.
* **No causal claim from a clean 2×2.** A matching pattern would be a
  reproducible association over four variants and two models — a reason to
  pin the sampling and repeat, not a mechanism.
* **Nothing about the other workflows.** `run_qa` only.
* **Nothing comparable with 16 December**, nor with the five-item runs:
  the result file records `item_set` so the two cannot be pooled by
  accident.
* 🔴 **Not a qualification of the connector.** An exploratory campaign on
  four synthetic questions qualifies nothing beyond itself.

---

## How it is launched

```sh
python observation/run_observation.py \
    --authorised-by "<who approved this>" --budget-chf 2.00 \
    --items variants --chunking prose --repeats 5 \
    --model <llama3.2:3b | gpt-4o-mini-2024-07-18> \
    --run-id finrobot-356-variants-1
```

A dry run (`--dry-run`) drives the real model and the real workflow,
scores the answers and submits **nothing**.

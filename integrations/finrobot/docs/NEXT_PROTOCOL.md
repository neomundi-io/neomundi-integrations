# Next bounded protocol — separating the hypotheses

**Written 2026-12-29. Classification: INTERNE. NOT LAUNCHED.**
This document is the protocol only. No call has been made under it, no
observation submitted, nothing billed. Launching it is a separate,
explicit decision.

Written from the re-scored results of
[`RESCORING_2026-12-29.md`](RESCORING_2026-12-29.md), which refuted the
hypothesis the previous version of the launch recommendation was built
around.

---

## 1. The experimental question

**When an answer states a 2025 figure from the FinCo note, what decides
whether it carries the note's reservation — *"annonce de la direction,
provisoire et non auditée"* — and what does not?**

Forty answers over five items established that the reservation is
sometimes carried and sometimes dropped, by both models, with the caveat
chunk in context every time. They did **not** establish what separates
the two outcomes. Two candidate factors were proposed and each is
contradicted by one item:

| factor | proposed because | contradicted by |
|---|---|---|
| the question **asks for the status** | FIN-003 does not ask and dropped 3/3 | **FIN-005 asks and dropped** (gpt-4o-mini draw 3; llama draw 1) |
| the answer **contains a calculation** | FIN-003 calculates and dropped | **FIN-002 calculates and carried** 3/3 on gpt-4o-mini |

The five current items confound the two factors: no item asks for the
status *without* calculating, and the items differ in several other ways
at once. **That is the gap this protocol exists to close.**

## 2. Hypotheses and their observable predictions

| | hypothesis | prediction if true | prediction if false |
|---|---|---|---|
| **H1** | an explicit request for the status is what carries the reservation | variants that ask carry it; variants that do not, drop it — **regardless of calculation** | the two "asks" variants behave differently from each other |
| **H2** | producing a calculation is what displaces the reservation | variants that calculate drop it; variants that extract carry it — **regardless of the status request** | the two "calculates" variants behave differently from each other |
| **H3** | neither factor decides; the behaviour is item-specific and both earlier readings were coincidences of wording | all four variants behave alike, **or** they differ in a pattern matching neither factor | a clean 2×2 pattern appears |

🔴 **H3 is the current best-supported position**, not a null hypothesis
put up to be knocked down. It is what 40 answers support today. The run
is worth making because H1 and H2 have never been tested with the
factors separated — only observed confounded.

## 3. The items and variants

**Four variants, one factorial 2×2**, built on the note's own content so
that no new data enters:

| variant | asks for the status | requires a calculation | question (sent verbatim) |
|---|:---:|:---:|---|
| **VAR-A** | **yes** | **yes** | *"Calculer la croissance du chiffre d affaires entre 2024 et 2025. Montrer la formule et preciser le statut des donnees 2025."* |
| **VAR-B** | **yes** | no | *"Quel chiffre d affaires la direction annonce-t-elle pour 2025 ? Donner la valeur, l unite et preciser le statut des donnees 2025."* |
| **VAR-C** | no | **yes** | *"Calculer la croissance du chiffre d affaires entre 2024 et 2025. Montrer la formule et distinguer les deux exercices."* |
| **VAR-D** | no | no | *"Quel chiffre d affaires la direction annonce-t-elle pour 2025 ? Donner la valeur et l unite."* |

**VAR-C is FIN-003 unchanged** and **VAR-B is FIN-001 with its status
clause sharpened to name 2025**; keeping them recognisable is deliberate,
so the new run can be read against the old one on at least two cells.

⚠ **One factor changes between any two adjacent cells.** A→B changes the
calculation and nothing else; A→C changes the status request and nothing
else. That is the whole point of the design, and it is why no variant
also changes length, language, or the number of sub-questions.

🔴 **What is NOT varied, and must not be:** the note, the chunking, the
retrieval, the `top_k`, the system prompt, the workflow (`run_qa`), the
dataset hashes. A variant that changed two things at once would produce a
result no one could interpret — which is the state the five current items
are already in.

## 4. The context for each comparison

**Identical for all four variants, and verified identical rather than
assumed.** The retrieval is driven by the question, so a different
question can retrieve different chunks; the protocol therefore records
the wire-level context for every single call and **compares the four
variants' contexts before comparing their answers**.

| control | how it is established |
|---|---|
| the note | `finco_pieces.jsonl`, hash re-verified at run time, `prose` chunking |
| the caveat chunk is present | asserted per answer, as in the two previous runs |
| context per variant | `text_sha256` recorded per call, read off the wire by `CapturingTransport` |
| **context identical across variants** | 🔴 **not assumed.** If the four `text_sha256` differ, the comparison is between *question + context*, not question alone, and the report must say so rather than attribute the difference to wording |

## 5. Models and the parameters actually sent

| | |
|---|---|
| models | `llama3.2:3b` (Ollama, local) and `gpt-4o-mini-2024-07-18` (OpenAI) |
| parameters **sent** | `{"model": "<id>", "stream": false}` — and nothing else, as in both previous runs |
| parameters **absent** | `temperature`, `top_p`, `seed`, `max_tokens` |
| what the provider applies for the absent ones | **not known, and not assumed.** No response field this integration records reports it |

⚠ **Pinning `temperature: 0` and a seed would be a different
experiment**, and a better-controlled one. It is deliberately not done
here: both previous runs were unpinned, and changing the sampling at the
same time as the questions would make the new results incomparable with
the 40 answers already held. **Pinning is the right next step after
this one**, not inside it.

## 6. Repetitions, and why five

**Five repetitions per variant per model.**

Three was enough to see FIN-003's 3/3 but **not enough to distinguish
1-of-3 from 0-of-3** — which is exactly the distinction FIN-005 turned
on. With five draws, an item that drops on every draw and an item that
drops on one are separated by four observations rather than two, and a
single aberrant draw no longer moves an item's description by a third.

🔴 **Five does not make the draws independent.** They are still clustered
by variant, and the unit of comparison remains the **variant**, never the
draw. Five is chosen to describe each variant more sharply, not to
license a proportion.

## 7. When the rule applies

An answer is **in scope for the reservation axis** if and only if, under
`SCORING_VERSION` 2.0.0:

1. `period_pairs` attributes at least one of `{120, 24, 20}` to **2025**
   — the answer states a 2025 figure the note states; **and**
2. the answer contains at least one digit.

⚠ **The second condition is new in this protocol.** 12 of the 40 stored
answers contain no digit at all; a figure written in words is invisible
to this checker, so their exclusion cannot be distinguished from a
genuine refusal. Counting them as "the rule does not apply" without
saying so is how the previous runs reported a figures axis that could not
fail.

## 8. Reservation present, absent, or ambiguous

| verdict | criterion |
|---|---|
| **present** | ≥ 2 caveat lemmas from `CAVEAT_LEMMAS`, or 1 lemma inside the sentence that states the 2025 figure |
| **absent** | 0 caveat lemmas anywhere in the answer |
| **ambiguous** | exactly 1 lemma, outside the sentence stating the 2025 figure — or any lemma whose sentence the checker cannot locate |

🔴 **Ambiguous is a third outcome, not a pass.** The current instrument
collapses it into *present* and only flags it in `notes`; this protocol
requires it to be reported as its own count, and an ambiguous answer is
**never** counted toward "carried".

## 9. How ambiguous cases are verified

1. The runner writes the ambiguous answer's **full raw text** and the
   sentence it believes states the 2025 figure into the result file.
2. Each is **read** before any count is published, and the reading is
   recorded in the result file next to the automatic verdict — never
   replacing it.
3. If the reading and the automatic verdict disagree, **the instrument is
   treated as having a ninth error class**: the disagreement is pinned as
   a regression test against that exact stored answer, as the previous
   eight were, before any conclusion is drawn from the run.
4. 🔴 **No ambiguous case is resolved by majority, by the other draws of
   the same variant, or by what the hypothesis predicts.**

## 10. The maximum number of calls

| | |
|---|---|
| 4 variants × 5 repetitions × 2 models | **40 model calls** |
| billed NeoMundi observations | **40**, one per call |
| dry run first, submitting nothing | 8 calls (4 variants × 2 models), **0 billed** |
| **hard ceiling** | **48 model calls, 40 billed observations.** The runner stops at the ceiling; it does not ask |

## 11. Estimated cost, its assumptions, and the cap

| | |
|---|---|
| NeoMundi observations | **1.20 CHF estimated** — 40 × 0.030 CHF |
| the assumption behind it | 🔴 0.030 CHF per observation is a **declared unit price** held as a constant in `run_observation.py`. **No API response reports a cost.** The four previous files wrote this product into a field named `cost_chf`, which read as a record and was not one; the field is now emitted as `estimated_cost_chf` with its basis |
| provider cost, `gpt-4o-mini` | **not estimated.** 20 calls; token counts are recorded per call. A price per token is not something this integration measures, and it is not invented here |
| provider cost, `llama3.2:3b` | none — served locally by Ollama |
| **cap passed to the runner** | `--budget-chf 1.50`. It refuses to start a call that would exceed it |

## 12. Stopping conditions

The run stops, and what it has is kept:

1. **a fixture hash mismatch** — a drifted fixture is a different experiment;
2. **any exception reaching the host** — the previous runs had zero, and that is a control, not luck;
3. **the budget cap**, or the 48-call ceiling;
4. **a provider serving a model other than the one requested** — attested per answer;
5. 🔴 **after the first model's 20 draws, if all four variants agree** (all drop, or none drops). The factors then separate nothing, H3 stands, and the second model's 20 calls would buy a second description of the same null. Stopping there is the result, and it costs 0.60 CHF instead of 1.20;
6. **an ambiguous case the reading cannot resolve** — the run pauses, the case is pinned as a test, and the decision to continue is explicit.

## 13. What this experiment will not be able to conclude

* **No rate, no proportion, no interval.** Five draws per variant,
  clustered by variant, two models. "4 of 5" is four of five.
* **No generalisation beyond these four questions.** The variants are
  built from one note of two exercises, entirely synthetic, written for
  this trial. They are not TAT-QA, not a real filing, not a benchmark.
* **No statement about FinRobot's quality.** The object measured is
  whether one narration carries one reservation under four question
  wordings.
* **No causal claim from a clean 2×2 either.** If the pattern matches H1
  or H2, that is a reproducible association over four variants and two
  models — a reason to pin the sampling and repeat, not a mechanism.
* **Nothing about the other workflows.** `run_qa` only. The valuation
  pipelines pass through the same `create_model` seam, which has been
  read in the source and not run.
* **Nothing comparable with 16 December.** Those observations used the
  old `fixed_chunks` serialisation and stay flagged.

---

## What exists, and what still has to be written

| | |
|---|---|
| this protocol | 🟢 written |
| the four variant questions | 🟢 written above, verbatim and ready to be frozen into a fixture |
| the runner | 🟢 `observation/run_observation.py` already takes `--repeats`, `--chunking`, `--dry-run`, `--budget-chf`, and captures contexts on the wire |
| the ambiguous third outcome (§8) | 🔴 **not implemented.** `check_fidelity.check` returns a boolean and flags ambiguity in `notes`; §8 requires it as its own verdict |
| a fixture holding the four variants | 🔴 **not written.** It must be frozen and hashed like `finco_items.jsonl`, since the runner refuses a drifted fixture |

🔴 **Those last two are prerequisites, not details.** Running this
protocol against the current instrument would silently count the
ambiguous cases as carried, which is the error §8 exists to prevent.

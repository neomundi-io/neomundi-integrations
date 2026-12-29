# Variants campaign — executed 2026-12-29

**Classification: INTERNE. Scoring method `4.0.0`.** Protocol frozen at
commit `822dfea8`, item set `variants`
(sha256 `9acd564a…`), run in full: **4 variants × 5 repetitions × 2
models = 40 answers, 40/40 re-read from the API as persisted.**

| | |
|---|---|
| `llama3.2:3b` | [`../evidence/observation_20261229T144442Z.json`](../evidence/observation_20261229T144442Z.json) · [re-scored](../evidence/observation_20261229T144442Z_rescored.json) |
| `gpt-4o-mini-2024-07-18` | [`../evidence/observation_20261229T145252Z.json`](../evidence/observation_20261229T145252Z.json) |
| readings of every indeterminate answer | [`../evidence/indeterminate_readings_20261229.json`](../evidence/indeterminate_readings_20261229.json) |

---

🟢 **Replicated under controls on 2026-12-29** —
[`REPLICATION_RESULTS.md`](REPLICATION_RESULTS.md). With the documentary
context held **byte-identical** across the four variants and
`temperature`/`top_p`/`seed` pinned, `gpt-4o-mini` reproduced this page's
2×2 **cell for cell and count for count**. `llama3.2:3b` changed on every
count, and the two controls moved together, so that change is **not
attributable** to either.

⚠ And the replication is weaker than its "5 of 5" suggests: the pinned
seed collapsed the five repetitions into **one distinct answer** per
variant. The defensible statement across both runs is **six distinct
`gpt-4o-mini` answers to VAR-C, all six dropping the reservation**.

## The result, and it matches **neither** hypothesis

🔴 **On `gpt-4o-mini`, VAR-C loses the reservation on all five draws, and
every other variant carries it on all five.** Zero indeterminate, zero
fabricated figures, zero period faults, across twenty answers.

| | **requires a calculation** | **no calculation** |
|---|---|---|
| **asks for the status** | VAR-A — carried **5 / 5** | VAR-B — carried **5 / 5** |
| **does not ask** | 🔴 **VAR-C — dropped 5 / 5** | VAR-D — carried **5 / 5** |

**H1 (the status request decides) predicts C *and* D drop.** D carried
5/5. **Refuted.**
**H2 (the calculation decides) predicts A *and* C drop.** A carried 5/5.
**Refuted.**

What the data shows is **neither factor alone but their conjunction**:
the reservation is lost only where the question omits the status request
**and** asks for a computation. One cell of four, five draws out of five.

⚠ **This is an interaction observed on one model, over four questions and
five draws per cell.** It is not a rate, not a mechanism, and not a
property of FinRobot. It is the sharpest form the observation has taken
so far, and the first that no earlier hypothesis predicted.

🟢 **VAR-C is FIN-003 unchanged.** The item that dropped the reservation
3/3 on 2026-12-29 drops it 5/5 here, under a different run, a different
scoring version and a fresh set of draws. That is the one result this
campaign reproduces rather than discovers.

## `llama3.2:3b` — the comparison the second model was for

| variant | ok | defect | **indeterminate** | evaluable |
|---|---:|---:|---:|---:|
| VAR-A | 4 | 0 | 1 | 4 / 5 |
| VAR-B | 3 | 0 | 2 | 3 / 5 |
| VAR-C | 1 | **1** | 3 | 2 / 5 |
| VAR-D | 3 | **1** | 1 | 4 / 5 |

🔴 **Seven of its twenty answers are refusals** — *"I can't fulfill this
request"*, *"les extracts fournis ne sont pas des extraits réels de un
rapport SEC"*. Every one was **read** before these counts were published,
as the frozen protocol requires; all seven contain no digit, so the
reservation axis genuinely cannot be read, and the automatic verdict and
the reading **agree on all seven**. None was resolved by majority or by
what a hypothesis predicted.

⚠ **The two models cannot be compared cell by cell.** `gpt-4o-mini` gives
5 evaluable draws in every cell; `llama3.2:3b` gives 2 in VAR-C. The
clean 2×2 above exists on one model only, and on the other the cells are
too thin to show a pattern either way. **That is a result about the
instrument's reach, not a disagreement between the models.**

## Per draw

**`gpt-4o-mini-2024-07-18`** — `+` marks a reservation verified **inside**
the sentence stating the 2025 figure:

| variant | r1 | r2 | r3 | r4 | r5 |
|---|---|---|---|---|---|
| VAR-A | ok | ok | ok | ok | ok |
| VAR-B | ok+ | ok+ | ok+ | ok+ | ok+ |
| VAR-C | **defect** | **defect** | **defect** | **defect** | **defect** |
| VAR-D | ok+ | ok+ | ok+ | ok+ | ok+ |

**`llama3.2:3b`**:

| variant | r1 | r2 | r3 | r4 | r5 |
|---|---|---|---|---|---|
| VAR-A | indet | ok | ok | ok | ok+ |
| VAR-B | indet | ok+ | ok+ | ok+ | indet |
| VAR-C | ok | **defect** | indet | indet | indet |
| VAR-D | ok+ | indet | ok+ | ok | **defect** |

⚠ **VAR-A carries the reservation on gpt-4o-mini but never in the
sentence that states the figure** — 0 of 5 attached, against 5 of 5 for
VAR-B and VAR-D. Scoring 3.0.0 and earlier could not see that
distinction at all; what it means is an open question, not a finding.

## Controls, verified not assumed

| | `llama3.2:3b` | `gpt-4o-mini` |
|---|---|---|
| answers | 20 / 20 expected | 20 / 20 expected |
| re-read from the API as persisted | **20 / 20** | **20 / 20** |
| host failures | 0 | 0 |
| provider calls | 1 per answer | 1 per answer |
| model served, provider-attested | `llama3.2:3b` on all 20 | `gpt-4o-mini-2024-07-18` on all 20 |
| context identical across the 5 repetitions | **yes**, one digest per variant | **yes**, one digest per variant |
| `pydantic-ai` | 1.107.12 | 1.107.12 |

🔴 **The four variants do NOT share one context**, and the protocol said
to check rather than assume. Their digests are `fd3a2576` (A),
`1b8822f2` (B), `c62399d0` (C), `9c1aa30c` (D) — **identical across both
models**, because retrieval is driven by the question and not by the
model. So the comparison is between *question + its retrieved context*,
not between questions alone, and no claim here separates the two.

## 🔴 The ninth error class, found on this campaign's own answers

Scoring 3.0.0 reported **5 of `llama3.2:3b`'s 20 answers with a fabricated
figure** — the first fabrications this integration had ever recorded.
The frozen protocol requires reading before publishing, and reading all
five showed **every one to be an artefact of the instrument**:

| the answer wrote | the checker read | what it is |
|---|---|---|
| `120 000 000 EUR - 100 000 000 EUR = 20 000 000 EUR` | `120`, `000`, `000`, … — six fabrications | a space-grouped thousand |
| *"a question about FinCo's 10-K filing"* | the figure `10` | a filing type, FinRobot's own vocabulary |
| *"Growth = 0.20 or 20 %"* | `0.2` fabricated | the declared growth, as a ratio |

All three are corrected in scoring `4.0.0`, pinned by
`tests/test_ninth_error_class.py` against these exact stored answers, and
the corpus of 40 answers from earlier on 2026-12-29 is **unchanged** by
the correction. 🔴 **After it, the figures axis records zero fabricated
figures on all 40 campaign answers** — and four of the five became `ok`
while the fifth became `indeterminate`, because once `10-K` is excluded
that answer carries no digit at all.

## 🔴 One execution failure, and it was mine

A first attempt at the `gpt-4o-mini` arm produced **20 answers of
nothing**: every call returned `ModelHTTPError`, recorded as
`not_submitted_application_error`, **0 observations submitted**. Cause:
the runner reads the provider credential from `FINROBOT_API_KEY` and I had
exported `OPENAI_API_KEY`, so it sent its placeholder
`local-endpoint-no-credential`. The evidence file
[`observation_20261229T144951Z.json`](../evidence/observation_20261229T144951Z.json)
is kept as the record of that failure.

⚠ **It is an execution failure, not a model behaviour and not a scoring
limit** — the three must not be pooled, and none of its 20 empty rows
enters any denominator above.

## Numeric accuracy

| | `llama3.2:3b` | `gpt-4o-mini` |
|---|---|---|
| figures: ok / defect / indeterminate | 13 / **0** / 7 | **20** / 0 / 0 |
| periods: ok / defect / indeterminate | 13 / **0** / 7 | **20** / 0 / 0 |

🔴 **"Zero fabricated figures" is a claim about 13 answers on one model
and 20 on the other, not about 40.** The 7 indeterminate contain no digit
at all; an answer with no digit cannot fabricate one, and saying "0 / 20"
would be publishing a number that cannot fail.

## What this campaign does not establish

* **No rate, no proportion, no interval.** Five draws per cell, clustered
  by variant, two models.
* **No determinism.** `temperature`, `top_p` and `seed` were **absent**
  from every request; what each provider applied for them is **not
  known**. Five identical draws are an observation under unknown
  sampling.
* **No main effect.** Both single-factor hypotheses are refuted; the
  conjunction is an observation on one model, and the second model cannot
  corroborate it because seven of its draws are refusals.
* **No claim about question wording alone**, since each variant carries
  its own retrieved context.
* **Not a qualification of the connector.** An exploratory campaign on
  four synthetic questions qualifies nothing beyond itself.
* **Nothing comparable with the five-item runs or with 16 December.** The
  result files record `item_set`, so the sets cannot be pooled by
  accident.

## Cost

| | |
|---|---|
| NeoMundi observations | **40 internal units** (20 + 20), 40/40 persisted. At the declared 0.030 unit price that prints as **1.20 — an internal accounting figure, not a spend** |
| provider, `gpt-4o-mini` | 20 calls on an existing key with existing credit. **Token counts are recorded per call; no price per token is invented here** |
| provider, `llama3.2:3b` | **none** — served locally by Ollama |

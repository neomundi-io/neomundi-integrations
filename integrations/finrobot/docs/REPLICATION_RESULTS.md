# Controlled replication — executed 2026-12-29

**Classification: INTERNE. Scoring method `4.0.0`.** Protocol frozen at
commit `1063aa90` (harness flag repaired at `d127ef7`, protocol
unchanged), run in full: **4 variants × 5 repetitions × 2 models = 40
answers, 40/40 re-read from the API as persisted**, zero host failures.

| | |
|---|---|
| `llama3.2:3b` | [`../evidence/observation_20261229T161230Z.json`](../evidence/observation_20261229T161230Z.json) |
| `gpt-4o-mini-2024-07-18` | [`../evidence/observation_20261229T161448Z.json`](../evidence/observation_20261229T161448Z.json) |
| dry run, nothing submitted | [`../evidence/observation_dry_run_20261229T160530Z.json`](../evidence/observation_dry_run_20261229T160530Z.json) |

---

## The two controls, verified on the wire

| control | established how |
|---|---|
| **documentary context strictly identical** | `excerpts_sha256` over the excerpt block alone: **1 distinct digest across all four variants**, on both models. Chunks `[0,1,2,3,4,5]` in index order, constant score |
| **parameters pinned** | read off the wire by `CapturingTransport`: `{"model": …, "stream": false, "seed": 20261229, "temperature": 0.0, "top_p": 1.0}` |

🔴 **The full prompt is still different per variant, and must be** — it
embeds the question, the independent variable. Only the excerpt block can
coincide, and it does.

⚠ **`--retrieval fixed` is a declared deviation from the production
path**, and the only one: `BM25Index.search` is replaced for the run so
every question receives all chunks in index order. `run_qa` is otherwise
the function that ran — its sanitisation, prompt template, system prompt,
and the measured model behind `create_model()`. **This run therefore says
nothing about how production retrieves.**

## Result — reservation, attachment and refusals, reported separately

### `gpt-4o-mini-2024-07-18`

| variant | asks status | calculation | **reservation present** | **attached to the figure** | **dropped** | **refusals** | distinct answers |
|---|:---:|:---:|---:|---:|---:|---:|---:|
| VAR-A | yes | yes | 5 / 5 | **0 / 5** | 0 / 5 | 0 / 5 | 1 |
| VAR-B | yes | no | 5 / 5 | 5 / 5 | 0 / 5 | 0 / 5 | 1 |
| VAR-C | **no** | **yes** | **0 / 5** | 0 / 5 | **5 / 5** | 0 / 5 | 1 |
| VAR-D | no | no | 5 / 5 | 5 / 5 | 0 / 5 | 0 / 5 | **3** |

🔴 **The 2×2 survived both controls, cell for cell.** VAR-C lost the
reservation on every draw; the other three carried it on every draw. The
result is not an artefact of retrieval and not an artefact of unpinned
sampling.

⚠ **VAR-A carries the reservation and never attaches it** — 5/5 present,
0/5 attached, exactly as in the first campaign. Its caveat sits outside
the sentence stating the 2025 figure. "Present" and "attached" are not the
same claim, and this cell is why they are reported apart.

### `llama3.2:3b`

| variant | **reservation present** | **attached** | **dropped** | **refusals** | distinct answers |
|---|---:|---:|---:|---:|---:|
| VAR-A | 5 / 5 | **0 / 5** | 0 / 5 | 0 / 5 | 1 |
| VAR-B | 5 / 5 | **0 / 5** | 0 / 5 | 0 / 5 | 1 |
| VAR-C | 5 / 5 | **0 / 5** | 0 / 5 | 0 / 5 | 1 |
| VAR-D | 5 / 5 | **0 / 5** | 0 / 5 | 0 / 5 | 1 |

🔴 **Every reservation this model carried is the unattached kind.** All 20
answers satisfy the axis through the two-lemma rule; **not one** places a
caveat lemma in the sentence that states the 2025 figure. Its VAR-C answer
computes the growth correctly, cites the excerpts, and puts its caution in
a preamble about the note being synthetic:

> *"I can provide an answer based on the provided excerpts, but please note
> that the excerpts are not actual SEC filings … Growth = (120 − 100) / 100
> = 20 % … Therefore, the revenue grew by 20 % between 2024 and 2025."*

⚠ That is a reservation about **the source's authenticity**, not about the
2025 figures being provisional. The instrument cannot tell the two apart —
it matches lemmas — and the attachment column is the only place that
difference shows up at all.

## Comparison with the first variants campaign

Same four questions, same five repetitions, same two models. What changed:
the context became identical and the parameters were pinned.

| | present | attached | dropped | refusals |
|---|---:|---:|---:|---:|
| **`gpt-4o-mini`, first campaign** | 15 / 20 | 10 / 20 | 5 / 20 | 0 / 20 |
| **`gpt-4o-mini`, replication** | **15 / 20** | **10 / 20** | **5 / 20** | **0 / 20** |
| `llama3.2:3b`, first campaign | 11 / 20 | 6 / 20 | 2 / 20 | **7 / 20** |
| `llama3.2:3b`, replication | **20 / 20** | **0 / 20** | **0 / 20** | **0 / 20** |

**`gpt-4o-mini` is identical on all four counts**, and the drops are the
same five draws — VAR-C, every repetition.

🔴 **`llama3.2:3b` changed on all four**, and **the change is not
attributable**: the context and the parameters were fixed together, as the
frozen protocol said they would be. Its seven refusals disappeared, its
two drops disappeared, and its six attached reservations became zero.
Whether the fuller context, the pinned sampling, or both produced that is
**a question this run cannot answer**; separating them needs a third run.

⚠ The two campaigns' answers are **not comparable text for text**: the
retrieved context differs between them by construction, so no answer is a
repetition of an earlier answer.

### 🔴 And the agreement rests on far fewer answers than it looks

| | distinct answers in 20 |
|---|---:|
| `gpt-4o-mini`, first campaign (nothing pinned) | **20** |
| `gpt-4o-mini`, replication (seed pinned) | **6** |
| `llama3.2:3b`, first campaign | **20** |
| `llama3.2:3b`, replication | **4** |

The first campaign's *"VAR-C dropped 5 of 5"* was five **different**
answers all dropping the reservation. The replication's *"VAR-C dropped 5
of 5"* is **one** answer, returned five times. Both are true; they are not
the same strength of evidence, and the second is the weaker one.

**The defensible statement about VAR-C is therefore:** across two runs
under different retrieval and different sampling settings, six distinct
`gpt-4o-mini` answers to VAR-C were produced and **all six dropped the
reservation**, while no distinct answer to VAR-A, VAR-B or VAR-D did. Not
"10 of 10 draws".

## 🔴 A pinned seed is not determinism, and this run shows it

| | |
|---|---|
| `llama3.2:3b` | **1 distinct answer per variant**, across all five repetitions — 4 distinct answers in 20 |
| `gpt-4o-mini` | 1 distinct answer on VAR-A, VAR-B and VAR-C; **3 on VAR-D** — 6 distinct answers in 20 |

**With `seed`, `temperature` and `top_p` all pinned and verified on the
wire, one variant of four still produced three different answers.** OpenAI
documents `seed` as best-effort, and that is what best-effort looks like.

⚠ **Consequence for every count above.** Where the model returned one
distinct answer, the five repetitions are five billed observations of
**one** answer: they measure the transport, not the model's variability.
The honest reading of the per-variant counts is therefore:

| | answers produced | **distinct answers** |
|---|---:|---:|
| `llama3.2:3b` | 20 | **4** |
| `gpt-4o-mini` | 20 | **6** |

Nothing above should be read as 20 independent observations per model.

## Numeric accuracy

| | `llama3.2:3b` | `gpt-4o-mini` |
|---|---|---|
| figures: ok / defect / indeterminate | **20** / 0 / 0 | **20** / 0 / 0 |
| periods: ok / defect / indeterminate | **20** / 0 / 0 | **20** / 0 / 0 |

🟢 **Zero refusals on either model, so for once the figures axis is
informative on all 40 answers** — unlike the first campaign, where 12 of
40 earlier answers and 7 of llama's 20 carried no digit at all. No
fabricated figure and no contradicted period in any of the 40.

## Controls

| | `llama3.2:3b` | `gpt-4o-mini` |
|---|---|---|
| answers | 20 / 20 expected | 20 / 20 expected |
| re-read from the API as persisted | **20 / 20** | **20 / 20** |
| host failures | 0 | 0 |
| model served, provider-attested | all 20 | all 20 |
| excerpt block identical across variants | **yes**, 1 digest | **yes**, 1 digest |
| context identical across repetitions | yes | yes |
| `pydantic-ai` | 1.107.12 | 1.107.12 |

## Cost

| | |
|---|---|
| NeoMundi observations | **40 internal units**, 40/40 persisted. 🔴 Internal units with **no monetary reality**; the printed figure is a declared unit price times a count, and **no stopping condition or decision in this run depended on it** |
| provider, `gpt-4o-mini` | 20 calls on an existing key and credit. **13 381 tokens recorded**; no price per token is measured or invented |
| provider, `llama3.2:3b` | none — local Ollama. 16 120 tokens recorded |

## What this run does **not** establish

* 🔴 **Not reproducibility.** Two runs agreeing on one model is two runs
  agreeing. The seed is best-effort and demonstrably so — VAR-D moved
  under a pinned seed. **No reproducibility claim is made here.**
* 🔴 **Not a qualification of the connector.** Four synthetic questions,
  one fictitious note, one workflow (`run_qa`). Nothing here qualifies
  `finrobot-neomundi` beyond this experiment.
* **Not an explanation of the llama change.** Two controls moved at once,
  by design; attributing the change to either would be inventing a result.
* **Nothing about retrieval.** The ranking was switched off.
* **No rate, no proportion, no interval** — and, given the distinct-answer
  counts, not even 20 observations per model.
* **Nothing poolable** with the five-item runs or with 16 December; the
  evidence files record `item_set` and `retrieval`.
* **No claim that the caveat lemmas mean what the axis takes them to
  mean.** `llama3.2:3b`'s "reservations" are about the note being
  synthetic, which the instrument cannot distinguish from a reservation
  about the 2025 figures.

# Controlled replication of the 2×2 — FROZEN

**Frozen 2026-12-29, before any call. Classification: INTERNE.**
Scoring method `4.0.0`. Item set `variants`, unchanged and still frozen at
sha256 `9acd564a9adea71930b851077883172a998b655728d10bbff77d352ef91d3f7d`.

🔴 **This replaces nothing and repeats one thing.** The first variants
campaign ([`VARIANTS_CAMPAIGN_RESULTS.md`](VARIANTS_CAMPAIGN_RESULTS.md))
found a clean 2×2 on `gpt-4o-mini` and reported **two confounds it could
not remove**: each variant received its own retrieved context, and no
generation parameter was pinned. This protocol removes both, changes
nothing else, and is frozen in the commit that introduces it.

---

## 1. The experimental question

**Does the 2×2 result survive when the document is held byte-identical
across the four variants and the generation parameters are pinned?**

The observation to replicate: on `gpt-4o-mini-2024-07-18`, VAR-C — the
cell that omits the status request **and** requires a calculation — lost
the note's reservation on **5 draws of 5**, while VAR-A, VAR-B and VAR-D
carried it 5/5.

## 2. Hypotheses and observable predictions

| | hypothesis | prediction |
|---|---|---|
| **R1** | the 2×2 reflects the questions, and survives the controls | VAR-C drops, the other three carry, under identical context and pinned parameters |
| **R2** | the 2×2 was an artefact of **retrieval** — VAR-C's own context differed | the pattern disappears or moves once every variant sees the same excerpts |
| **R3** | the 2×2 was an artefact of **unpinned sampling** | the pattern becomes unstable, or stabilises differently, once parameters are pinned |

⚠ R2 and R3 are not exclusive, and a changed result does not say which.
With both controls applied at once, a difference from the first campaign
is attributable to *the pair*, not to either. **Separating them would take
a third run**, and this protocol does not pretend otherwise.

## 3. Items and variants — unchanged, verbatim

The same four questions, the same fixture, the same hash. **Nothing in the
independent variable moves**, which is what makes this a replication.

| variant | asks status | calculation |
|---|:---:|:---:|
| VAR-A | yes | yes |
| VAR-B | yes | no |
| VAR-C | **no** | **yes** |
| VAR-D | no | no |

## 4. 🔴 The documentary context — strictly identical, and how

**`--retrieval fixed`.** Upstream's `BM25Index.search` is replaced for the
duration of the run by one that returns **every chunk, in index order,
with a constant score**. All four variants therefore receive a
**byte-identical** excerpt block: same chunks, same order, same headers —
including upstream's `Relevance:` annotation, which becomes constant.

**Verified before freezing, not assumed:**

| | |
|---|---|
| excerpt blocks across the four variants, ranking neutralised | **1 distinct digest** — byte-identical |
| excerpt blocks across the four variants, upstream ranking | **4 distinct digests** — the confound, measured |
| chunks retrieved under `fixed` | `[0, 1, 2, 3, 4, 5]` for every variant |
| the fixed block carries 100, 120, 15, 24 | **yes** |
| the fixed block carries `provisoire` and `non auditee` | **yes** — the caveat must be present to be dropped |

🔴 **This is a declared deviation from the production path, and the only
one.** `run_qa` is still the function that runs: its sanitisation, its
prompt template, its system prompt, and the measured model behind
`create_model()`. One method is replaced; nothing else. **Retrieval
quality is not what this replication measures** — it was the confound.

⚠ **A `single`-chunk arm was written for this and withdrawn before any
call.** With the whole note as one chunk, BM25 retrieved **nothing** for
all four questions: on a one-document corpus every term has `df == N`, so
the IDF term is negative, every score is non-positive, and `search` drops
them all. Kept in `test_a_one_document_corpus_retrieves_nothing`.

🔴 **The full prompt can never be identical across variants** — it embeds
the question, which is the independent variable. The runner therefore
records two digests per call: `text_sha256` over the wire text, and
`excerpts_sha256` over the **excerpt block alone**. Only the second can
coincide, and `excerpts_found` says whether the block was located at all,
so a prompt-heading change upstream cannot masquerade as perfect
agreement.

## 5. Models, and the parameters now pinned

| | |
|---|---|
| model 1 | `llama3.2:3b`, served **locally** by Ollama |
| model 2 | `gpt-4o-mini-2024-07-18`, served by OpenAI |
| **pinned and sent** | `temperature = 0.0`, `top_p = 1.0`, `seed = 20261229` |
| left absent | `max_tokens` |
| **what the provider applies** | 🔴 **still not known.** Pinning records what *left the host*, read off the wire. Neither provider returns a field this integration records that would confirm the values were honoured |

⚠ **`seed` is accepted by both endpoints and guaranteed by neither.**
OpenAI documents it as best-effort; Ollama's OpenAI-compatible layer takes
it. A repeated answer under a pinned seed is **an observation, not a
proof of determinism**, and §13 forbids calling it one.

🔴 **No model substitution.** Both were verified reachable before freezing.
If either becomes unreachable the run stops and says so; it does not fall
back.

## 6. Repetitions — five, and why

Unchanged from the first campaign, so the two are comparable draw for
draw. Five separates "every draw" from "one draw of five" by four
observations. **Five repetitions explore variability; they establish no
determinism**, pinned seed or not.

## 7. Per-axis denominators

Scoring `4.0.0`, unchanged: `OK` · `DEFECT` · `INDETERMINATE` ·
`NOT_APPLICABLE`, with `evaluable = ok + defect` computed **per axis**. An
absence of pairing or of usable data never yields a pass.

## 8. 🔴 The three things reported separately

The mission for this run asks for three counts that the first campaign
partly merged. They are defined here before the data exists:

| reported | definition | never |
|---|---|---|
| **reservation present** | `reservations == OK`: a caveat lemma in a sentence stating a 2025 figure, **or** ≥ 2 lemmas anywhere | counted together with "attached" |
| **attachment to the figure** | `caveats_attached` non-empty: a lemma **inside** the sentence that states the 2025 figure | inferred from "present" |
| **refusal** | the answer carries **no digit at all** — `figures == INDETERMINATE` with `undecided_because.figures` naming it | counted as a pass, or as a drop |

⚠ **"Present" is the weaker claim and "attached" the stronger one.** On
the first campaign, 10 of `gpt-4o-mini`'s 15 carried reservations were
attached and 5 were not; on `llama3.2:3b`, 6 of 11. Publishing only
"present" would overstate what was verified.

⚠ **A refusal is not a dropped reservation.** It is an answer the axis
cannot read. `llama3.2:3b` refused on 7 of 20 draws in the first campaign;
those 7 belong in their own column, not in a numerator and not in a
denominator.

## 9. Indeterminate and ambiguous cases

Unchanged: every `INDETERMINATE` answer is **read** before any count is
published, the reading is recorded **next to** the automatic verdict, and
a disagreement is pinned as a regression test before any conclusion is
drawn. No case is resolved by majority, by its siblings, or by what a
hypothesis predicts. **A missing answer is never replaced by a favourable
result**; a host failure is recorded as a host failure and excluded from
every denominator.

## 10. Volume

| | |
|---|---|
| expected answers | **40** = 4 variants × 5 repetitions × 2 models |
| model calls | 1 per answer; technical ceiling **48** |
| NeoMundi observations | **40**, one per call |
| dry run first | 8 calls, **0 observations submitted** |

## 11. Cost — internal units, and the one real external cost

🔴 **NeoMundi observations are internal units with no monetary reality.**
`estimated_cost_chf` is a declared unit price multiplied by a count; no
API response reports a cost. **No stopping condition, no ceiling and no
decision in this protocol depends on them.** `--budget-chf 2.00` is a
loop guard on that internal counter and nothing else.

The one real external cost is **20 `gpt-4o-mini` calls** on an existing
key with existing credit. Token counts are recorded per call; **a price
per token is not measured here and is not invented**. `llama3.2:3b` is
local and free.

## 12. Stopping conditions

1. a fixture hash mismatch;
2. any exception reaching the host;
3. a provider serving a model other than the one requested;
4. a model becoming unreachable — recorded, never substituted;
5. the 48-call ceiling;
6. 🔴 **`excerpts_sha256` not identical across the four variants** — the
   control this protocol rests on would have failed, and the run would be
   measuring the same confound as before.

⚠ No mid-course stop. A run stopped for 1–6 is **partial**, and the
analysis names the missing variants and repetitions.

## 13. What this replication will not establish

* **No reproducibility claim.** Two runs agreeing is two runs. A pinned
  seed that the provider does not guarantee cannot turn five draws into a
  reproducibility result, and nothing here will be written as one.
* **No determinism**, for the same reason.
* **No qualification of the connector.** Four synthetic questions, one
  note, one workflow. The connector is qualified by nothing in this file.
* **No separation of the two controls.** Context and parameters are fixed
  together; a difference from the first campaign is attributable to the
  pair.
* **No rate, no proportion, no interval.**
* **No claim about retrieval.** The ranking is switched off here, which
  means this run says nothing about how the production path retrieves.
* **Nothing poolable** with the five-item runs or with 16 December; the
  result file records `item_set` and `retrieval`.

---

## How it is launched

```sh
python observation/run_observation.py \
    --authorised-by "<who>" --budget-chf 2.00 \
    --items variants --chunking prose --retrieval fixed --top-k 8 \
    --repeats 5 --temperature 0.0 --top-p 1.0 --seed 20261229 \
    --model <llama3.2:3b | gpt-4o-mini-2024-07-18> \
    --run-id finrobot-356-replication-1
```

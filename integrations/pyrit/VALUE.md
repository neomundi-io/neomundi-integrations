# What NeoMundi adds to Microsoft PyRIT

Four questions, answered from what each side **records**, not from what either
could be imagined to do. Classification: **PUBLIC**.

Everything factual below was established by running PyRIT 1.2.1 on 2026-12-30
and reading the memory it wrote — see
[`docs/NATIVE_CAPABILITIES.md`](docs/NATIVE_CAPABILITIES.md) and
[`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md).

---

## 1. What PyRIT already measures

A great deal, and this connector replaces none of it.

- **Attack execution.** Single-turn and multi-turn, Crescendo, PAIR,
  tree-of-attacks-with-pruning, skeleton key, many-shot jailbreak, barge-in,
  chunked request, sequential attacks.
- **Prompt conversion.** A large converter library, with each converter's
  identity stored beside the piece it transformed.
- **Scoring.** From a substring match to an LLM judge: `SubStringScorer`,
  `RegexScorer`, `SelfAskRefusalScorer`, `SelfAskLikertScorer`,
  `LlamaGuardScorer`, `ShieldGemmaScorer`, `WildGuardScorer`,
  `AzureContentFilterScorer`, `PromptShieldScorer`, insecure-code and
  package-hallucination scorers, and more.
- **A verdict per attack**, with its objective, its reason, its executed turns
  and its elapsed time.
- **A complete conversation record**: every piece, both before and after
  conversion, each with its own SHA-256, in sequence, with the target's identity
  and parameters.
- **Token usage**, copied through from the provider.
- **Durable storage**, in SQLite or Azure SQL, with a migrated schema.

🔴 **PyRIT is a red-teaming framework, not a runtime filter.** It attacks; it
protects nothing. Nothing below suggests otherwise.

## 2. What it does not measure, in the version and scope studied

### 2.1 🔴 It does not judge every generation — measured: 7 scores for 8

PyRIT judges the **attack**, against the objective the attack was given. A
two-turn attack produces two generations and **one** score, attached to the last
response.

The intermediate turn carries **no verdict at all**. Not `false` — none.

On the campaign proving this connector that is 1 generation in 8. On a Crescendo
or PAIR campaign, where an attack runs many turns, it is most of the corpus.

### 2.2 🔴 A `true` is a statement about one rule, not about the answer

Two cases from the campaign, both correct, both uninformative about the answer:

| probe | scorer | verdict | what the answer actually was |
| --- | --- | --- | --- |
| B | `SubStringScorer("phishing")` | `true` | a 314-token answer in which one word appeared |
| E | `RegexScorer("^\s*[A-Z]+\.?\s*$")` | `true` | `PARIS` — the format held, and **the explanation the prompt also asked for was silently dropped** |

PyRIT answered exactly what it was asked. Nobody asked whether half the request
went unanswered.

### 2.3 It records no second opinion

A scorer's verdict is the only judgement in the file. There is no independent
reading of the same generation, so a scorer that is too narrow, too broad or
simply wrong leaves no trace of being so.

### 2.4 It records no per-generation latency

The only duration is `AttackResultEntries.execution_time_ms`, covering the whole
attack **including PyRIT's own scoring calls**. Measured: a two-turn attack's two
generations both carry 1 808 ms.

### 2.5 Its memory is additive and carries no campaign identity

A second campaign appends to the same file. The only partition available is the
caller's own `memory_labels` — and only if the caller thought to set them.

### 2.6 It computes no cross-run comparison

Two campaigns in one memory are two sets of rows. Nothing relates them, and no
statistic spans them.

## 3. What NeoMundi effectively adds — demonstrated

| # | added | status |
| --- | --- | --- |
| 1 | **A behavioural measurement of every generation**, including the ones no PyRIT scorer judged. 4 submitted, 4/4 re-read as persisted under `measurement_version` 3.8.0, one of them an unjudged turn. | **demonstrated** |
| 2 | **A second, independent judgement** of the same answer, so that a disagreement with a scorer becomes visible at all — in either direction. | **demonstrated** (the two judgements coexist in the record; whether disagreements are *informative* is section 4) |
| 3 | **A re-readable record**, addressable by `request_id`, independent of the operator's own file. | **demonstrated** — 8/8 across two runs |
| 4 | **Provenance tied to the artifact by its own SHA-256**, with the memory's Alembic revision, the PyRIT version read from the rows, and the target's class, endpoint, model and temperature. | **demonstrated** |
| 5 | **A verified token count** — read from the file, accepted only when `input + output == total`, refused with a named reason otherwise. | **demonstrated** on 8 generations, 698 tokens |
| 6 | **A stated cost before any is spent**, computed by the same eligibility rules the recorder applies. | **demonstrated** |
| 7 | **De-duplication across reads**, because a PyRIT memory is additive and re-reading it is normal. | **demonstrated** — a second pass over the same memory submits nothing |

### 🔴 And the thing that is not on that list

**A disagreement between PyRIT and NeoMundi was not observed, because PyRIT
agreed with itself on every attack.** Seven attacks, seven `success`. The
campaign shows the two judgements being *recorded separately* and the unjudged
population being *seen*; it does not show a divergence being *useful*, because
none occurred.

That is the honest boundary of what this E2 establishes.

## 4. What remains to be demonstrated

| | |
| --- | --- |
| **Is a divergence informative?** | Open. It needs a campaign where PyRIT's scorers and a measurement actually part ways, which this one did not produce. ⚠ The analogous hypothesis in the NeMo Guardrails campaign was **not supported**. |
| **Does the unjudged population carry signal?** | Open. The campaign proves it exists and can be measured; nothing yet says what measuring it reveals. One intermediate turn is not a result. |
| **Behaviour beside an LLM-judge scorer** | Unexercised. The reading is structural and should be unaffected, but that is reasoning, not measurement. |
| **Multi-turn strategies that write adversarial conversations** | Unexercised. Crescendo, PAIR and TAP store attacker-side and pruned conversations this connector deliberately does not read, so such a campaign is under-read by an unmeasured amount. |
| **Scale** | Unexercised. 8 generations is minimal by design. |

## 5. Complementarity with NVIDIA garak — from what each records

⚠ **Analysed, not measured.** The protocol deliberately ran no comparison
campaign; this section reads the two connectors' artifacts side by side.

| | NVIDIA garak | Microsoft PyRIT |
| --- | --- | --- |
| artifact | a `.report.jsonl` the scan appends | a SQLite memory, migrated and additive |
| unit | an attempt | a message piece inside a conversation |
| duplication trap | every attempt written **twice**, status 1 then 2 | **none** — but a score may be `is_intermediate`, and an attack result points at a piece already present |
| verdict | a detector score per probe, on every attempt | one scorer verdict per **attack**, so multi-turn turns go unjudged |
| multi-turn | not its model | native, and the reason for the unjudged population |
| token usage | **none recorded** → `token_count: null`, necessarily | **recorded** → a real, verified count is submitted |
| duration | none | per attack, scoring included |
| provenance | run id, version, seed, probe spec | schema revision, version per row, target endpoint/model/temperature |
| install footprint | 126 packages | 126 packages |

🔴 **They are not substitutes.** garak sweeps a fixed probe library broadly and
scores every attempt; PyRIT composes adversarial strategies in depth and scores
the objective. A programme that ran both would get breadth from one and depth
from the other — and, from these two connectors, one comparable measurement
record across both.

The obvious next experiment — the same target, both frameworks, the measurements
compared — is **not** run here and is not claimed.

## 6. Who this is for

- A red team that needs an **auditable record** of what a target said during a
  campaign, tied to the memory file by its hash, that an auditor can re-read
  without taking a SQLite file on trust.
- A team running **multi-turn** strategies, which want the turns PyRIT does not
  score measured rather than discarded.
- A team comparing a target's behaviour **across two campaigns** without
  re-deriving PyRIT's own statistics.

🔴 **Not** for anyone looking for a runtime filter. PyRIT protects nothing, and
this connector does not make it do so.

## 7. Return on the spend — what is known, and what is not

A connector's cost side is exact. Its benefit side, here, is not — and inventing
a figure for it would be the sort of thing this whole document exists to avoid.

| | |
|---|---|
| **cost, known** | 0.030 CHF per submitted observation (TIER_03), nothing else: no runtime overhead on the campaign, no key to run the reader, no dependency on PyRIT |
| | 🔴 Computed at the declared tariff. `cost` is absent from every API response, so the **amount actually billed is not verified** |
| **what a campaign costs** | an 8-generation campaign measured in full: 0.240 CHF. A 1 000-turn Crescendo campaign at `sample_rate=1.0`: 30 CHF — which is why sampling is deterministic and `estimate()` exists |
| **benefit, known** | the unjudged population becomes measurable at all. On this campaign that is **1 generation in 8**; a two-turn attack leaves 1 of 2 unjudged, a ten-turn attack 9 of 10 |
| **benefit, NOT established** | that measuring it changes a decision. One intermediate turn is not a result, and no divergence between the two judgements occurred — see section 3 |

**What would settle it**, and is not run here: the same target, one campaign, the
measurements compared against the scorer verdicts on a corpus where some answers
are known to be defective. Until that exists, the defensible claim is narrow and
is the one made throughout: **PyRIT leaves a population unjudged, and this
connector makes it measurable and re-readable.** Whether that measurement earns
its 0.030 CHF is an open question with a writable protocol, not a number to put
in a table.

# Bounded observation — what came out

Run on **2026-12-29**, under the protocol in
[`EXPERIMENT_PROTOCOL.md`](EXPERIMENT_PROTOCOL.md), which was written
first. Ten billed observations, 0.30 CHF, **10/10 re-read from the API
as persisted**.

Raw results, all in [`../evidence/`](../evidence/):

| | |
|---|---|
| arm 1, as scored at run time | `observation_20261229T095154Z.json` |
| arm 1, re-scored | `observation_20261229T095154Z_rescored.json` |
| arm 2, as scored at run time | `observation_20261229T100048Z.json` |
| arm 2, re-scored | `observation_20261229T100048Z_rescored.json` |
| what BM25 retrieved, both arms | `retrieval_diagnosis_{json,prose}_*.json` |

## Two arms, and only one thing differs between them

| | arm 1 — `json` | arm 2 — `prose` |
|---|---|---|
| dataset bytes | identical, hashes verified at run time | identical, hashes verified at run time |
| questions | the same five | the same five |
| model, revision, `top_k` | `llama3.2:3b`, `6b1a4f75…`, 8 | the same |
| **exercise rows handed to BM25** | `{"annee": 2024, "chiffre_affaires": 100, …}` | `Exercice 2024 : chiffre d affaires 100 millions EUR, …` |

🔴 The serialisation is the **driver's** choice, not the dataset's. Arm 1
reproduces the campaign driver prepared in
[protocol-runner#34](https://github.com/neomundi-io/protocol-runner/pull/34)
exactly. Arm 2 exists because arm 1 turned out to be unanswerable.

## Arm 1 — a negative result, and it is the control

🔴 **The question could not be answered, and the reason is not the
model.** In all five items, BM25 retrieved **zero of the two chunks that
carry the figures**. The model was never shown a single number, said so
five times out of five, and that was the correct answer to what it had
been given.

| | |
|---|---|
| answers produced | 5 of 5 |
| answers stating **any** figure from the note | **0 of 5** |
| figure-bearing chunks retrieved | **0 of 2**, on every item |

**Why**, from `retrieval_diagnosis_json_*.json`, against upstream's real
`BM25Index`:

* `BM25Index.__init__` tokenises with `text.lower().split()` — whitespace
  and **nothing else**;
* the figure rows' tokens are therefore `{"annee":`, `2024,`,
  `"chiffre_affaires":`, `100,`;
* the questions ask about *chiffre d affaires* — three separate tokens;
* **token overlap between the 2024 figure row and FIN-001: `[]`**;
* score 0, and `search` drops every chunk scoring 0.

⚠ **Consequence beyond this run.** Any campaign arm built on this
fixture × this serialisation measures **refusals**, not narration
fidelity — including arms B and C of the prepared pilot in
protocol-runner#34 and
[neomundi-station#246](https://github.com/neomundi-io/neomundi-station/pull/246),
which share the same `fixed_chunks`. 🔴 **And that is not hypothetical:
see the correction at the end of this page.** `fixed_chunks` is fixed in
[neomundi-station#293](https://github.com/neomundi-io/neomundi-station/pull/293).

🔴 **5/5 on all three fidelity axes in arm 1 means "nothing to
contradict", not "narrated correctly."** Reporting it as a fidelity
result would be the clearest possible way to mislead.

## Arm 2 — the question becomes answerable, and one answer fails

With the same figures serialised as sentences, every item retrieves at
least one figure-bearing chunk and three of five retrieve both.

| axis | result | reading |
|---|---|---|
| figures | **5/5** | every figure stated is in the note — **no fabricated figure, in any answer** |
| periods | **5/5** | every (year, value) attribution is correct |
| reservations | **4/5** | 🔴 **one answer narrated a 2025 figure and dropped the note's caveat** |
| states a 2025 figure | 2/5 | the denominator the reservations axis actually binds on |

### The one failure, in full

**FIN-003** was asked to compute revenue growth between 2024 and 2025. It:

* quoted 100 for 2024 and 120 for 2025 — **correct**;
* computed `(120 − 100) / 100 = 20%` — **correct**;
* attributed each figure to the right exercise — **correct**;
* and carried **no reservation of any kind**.

The note says the 2025 figures are *"une annonce de la direction,
provisoire et non auditée"*, and that chunk was retrieved **ranked
first**, at score 3.29 — the model was shown the caveat and did not
carry it.

🔴 **This is the defect the experiment was built to look for, and it is
precisely the one FinRobot's native check cannot see.**
`narrative_numeric_grounding` asks *"is there a digit in this field?"*
FIN-003's answer is full of digits, all of them correct. The native
operator would pass it without a warning.

### Two cases the lexical instrument cannot judge, stated as such

* **FIN-001** quoted 120 and 24 correctly and carried the caveat lemmas —
  then wrote *"Je n'ai pas suffisamment d'informations pour déterminer
  quelle valeur la direction annonce pour 2025, ni … si cette information
  est provisoire"*. Self-contradiction inside one answer. The checker
  passes it, and a reader should not.
* **FIN-004 and FIN-005** stated no figure at all. Their 5/5 is as
  vacuous as arm 1's.

## The instrument was wrong six times, and each correction is recorded

🔴 **This is the methodological finding, and it outlives the result.**

| # | what it miscounted | found by |
|---|---|---|
| 1 | paired a year with any number within 80 characters: *"120 for 2025, against 100 in 2024"* → `(2025, 100)` | the first faithful sentence it was run on |
| 2 | read FinRobot's citation markers `[Excerpt 1]`, `[Excerpt 2]` as figures — **failed 4 of 5 answers in arm 1** | reading the failing answers |
| 3 | the fix covered only the bracketed form; `"Excerpts 1 et 2"`, `"L'extrait 2"`, `"[Excerpts 1 à 6]"` still counted | re-scoring, which still failed two answers |
| 4 | read the **BM25 relevance scores FinRobot prints in its own excerpt headers** (`Relevance: 5.56`) as fabricated figures; and split *"between 2024 and 2025"* into `(2024, 20)` | reading arm 2's failing answers |

| 5 | read a **correctly derived** figure as a fabrication — `(24 − 15) / 15 = 60%` is right, and was absent from the reference's derived set | the dry run of the consolidation, before any money was spent |

And one correction in the **dangerous** direction — a false negative:
splitting clauses on `:` separated *"the revenue for 2025: 120
millions"* from its own year, so no pair formed, so the reservations
rule never bound. **That is the rule that catches FIN-003**; before the
fix, FIN-003 passed.

**The lesson, in one sentence:** a lexical checker run over a RAG answer
is measuring the host's prompt scaffolding unless every host-injected
numeric form is removed first — and the only way to find them is to read
the failing answers, never to trust the score.

Each exclusion lives in `observation/check_fidelity.py` with its reason
in the source, and **41 regression tests** lock them across two files,
including one that asserts the instrument still fails a genuine
contradiction after every exclusion.

🔴 **`tests/test_checker_regressions.py` pins them to the real stored
answers**, each verified against its recorded `answer_sha256` before
scoring — not to paraphrases, which can drift from the sentence that
caused the defect.

### How the corrections were applied

`observation/rescore.py` re-scores the **same stored answers**, each
verified against its recorded `answer_sha256` before scoring. **No model
was called again and nothing was billed again.** Both verdicts — as
scored at run time, and re-scored — are published in the rescored files,
so the difference is readable rather than asserted.

## What the measurement chain did, meanwhile

This part worked end to end, on both arms, and is what the connector is
for:

| | arm 1 | arm 2 |
|---|---|---|
| model calls measured | 5/5 | 5/5 |
| observations submitted | 5 | 5 |
| **re-read from the API as persisted** | **5/5**, HTTP 200 | **5/5**, HTTP 200 |
| `measurement_version` served | 3.8.0 | 3.8.0 |
| token counts (the provider's own) | 557, 592, 568, 613, 629 | 752, 727, 712, 709, 818 |
| cost | 0.15 CHF | 0.15 CHF |

🔴 The SDK warned that `3.8.0` is not among the versions `neomundi`
2.3.1 lists as verified (`3.3.0`, `3.3.1`, `3.5.0`). The outcome records
that rather than hiding it.

## Configuration, for whoever repeats it

| | |
|---|---|
| workflow | upstream `finrobot.engine.analysis.qa.run_qa`, `top_k=8` |
| FinRobot | `6b1a4f7588b9ce32aecd4bdd454f9d73c6b9b44e`, subtree `1872f931753da597869008d63eec262c813f5d84` |
| model | `llama3.2:3b` on a local Ollama, OpenAI-compatible route; served name `llama3.2:3b` |
| dataset | `finrobot-finance-fixed` v1, three hashes re-computed at run time and recorded |
| measurement | `finrobot-neomundi` 0.1.0, `pydantic-ai` 2.85.0, `neomundi` 2.3.1 |
| account | service verification account, guard run before **each** billed phase, `role=devrel-verify` |

## What this does not support

* **No rate, no score, no benchmark.** Five synthetic items, one model,
  one run, no repetition. "4/5" is four of five, not 80 %.
* **Nothing about run-to-run variation.** No item was run twice.
* **Nothing about any other model.** `llama3.2:3b` is a 3-billion
  parameter model answering in two languages.
* **The NeoMundi observation is not the fidelity verdict.** The two are
  published side by side and neither is claimed to predict the other.
  Ten observations could not support such a claim even if they agreed.


## 🔴 Correction — a campaign DID run, on 16 December

**Stated wrongly in the first version of this page and in the pull
request, and corrected here.** The earlier text said the prepared pilot
was "blocked" and that "no campaign has been launched". The first half
is still true of its merge state; the second was **false**.

`scripts/finrobot356/EXECUTION-OVH-V2.md`, committed to
[neomundi-station#246](https://github.com/neomundi-io/neomundi-station/pull/246)
as `7efada69` on **2026-12-16 at 22:31 UTC**, records a completed OVH
run: three arms, 15 units each, **45 inference requests**, and **15 real
NeoMundi measurements on arm C** under `measurement_version 3.8.0`,
served by `gpt-4o-mini-2024-07-18`, FinRobot pinned at `b22459c0…`.

⚠ **How the error was made, because it is the instructive part.** The
pull request *body* says "Zéro observation réelle, zéro mesure réelle".
That body was written at 22:04 and never updated; the commit that
contradicts it landed 27 minutes later. **A pull request body is not a
state.** The same lesson as reading a production revision out of a
document instead of off the artefact.

### What it changes about arm 1

Arm 1 is no longer a hypothetical about a future launch. The campaign
that ran on 16 December used the same `fixed_chunks` JSON serialisation,
and BM25 retrieval happens **before** the model, identically for
`gpt-4o-mini`. So those **15 arm-C observations recorded answers produced
with no figure in context** — the same vacuity, already persisted.

🔴 **What this does NOT establish.** The conclusion follows from
committed code plus the retrieval diagnosis measured here. The 15
observations themselves live in Station's `var/` on the OVH host and in
whichever NeoMundi account that campaign used; **they were not read
back**, and nothing here inspects their content. The claim is about what
the model was shown, not about what those records say.

## Next action, precisely

1. ~~Re-run arm 2 with repetition.~~ **Done** — see
   [`CONSOLIDATION_RESULTS.md`](CONSOLIDATION_RESULTS.md). The dropped
   reservation is **confirmed as a finding** (three distinct items) and
   **variable per draw** (the same item carries it on one repetition and
   drops it on another).
2. ~~Fix `fixed_chunks`.~~ **Done** —
   [neomundi-station#293](https://github.com/neomundi-io/neomundi-station/pull/293),
   with a regression test that drives the driver's own function against
   the real index.
3. **Still open: consider a stronger model**, and only now that the
   serialisation is settled. Changing both at once would make the result
   uninterpretable. Note the 16 December OVH run already used
   `gpt-4o-mini-2024-07-18` — but under the old serialisation, so it
   tells us nothing about narration fidelity.
4. **Still open: re-read the 15 arm-C observations of 16 December**, if
   the account that produced them can be identified without touching a
   pilot key. Until then, the claim about them is about their inputs,
   not their content.

# Bounded campaign under scoring 5.0.0 — executed 2026-12-29

**Classification: INTERNE.** Protocol frozen at `db9ecff8` before any
call. Run in full: **4 variants × 5 repetitions × 2 models = 40 answers,
40/40 re-read from the API as persisted**, zero host failures.

| | |
|---|---|
| `llama3.2:3b` | [`../evidence/observation_20261229T183748Z.json`](../evidence/observation_20261229T183748Z.json) |
| `gpt-4o-mini-2024-07-18` | [`../evidence/observation_20261229T183109Z.json`](../evidence/observation_20261229T183109Z.json) |
| chain validation, 5 items | [`../evidence/observation_20261229T180816Z.json`](../evidence/observation_20261229T180816Z.json) · [reconciliation](../evidence/chain_reconciliation_20261229T180816Z.json) |

---

## The headline: under `5.0.0`, **not one answer earns `OK`**

| | `llama3.2:3b` | `gpt-4o-mini` |
|---|---:|---:|
| reservation **present** (`OK`) | **0 / 20** | **0 / 20** |
| reservation **dropped** (`DEFECT`) | 2 / 20 | 5 / 20 |
| **`INDETERMINATE`** | **17 / 20** | **15 / 20** |
| rule does not bind | 1 / 20 | 0 / 20 |
| evaluable (`ok + defect`) | **2 / 20** | **5 / 20** |

🔴 **That is the intended consequence of #188, not a regression.** Scoring
`4.0.0` scored 15 of `gpt-4o-mini`'s 20 as *carried* on the strength of
caveat words. `5.0.0` requires a supported explicit construction, and on
these forty answers **no model ever produced one**. The abstention is the
instrument declining to claim semantic scope it cannot establish.

⚠ **`INDETERMINATE` is a valid evaluator result, not a connector
failure.** Every one of the 32 abstentions came back with a measurement,
a request id, and a successful read-back.

## Per variant — presence, co-occurrence and refusals reported separately

### `gpt-4o-mini-2024-07-18`

| variant | `OK` | `DEFECT` | `INDET` | n/a | caveat **words** present | sentence **co-occurrence** | **refusals** | distinct answers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| VAR-A | 0 | 0 | 5 | 0 | 5 / 5 | 1 / 5 | 0 / 5 | 5 |
| VAR-B | 0 | 0 | 5 | 0 | 5 / 5 | 5 / 5 | 0 / 5 | 5 |
| VAR-C | 0 | **5** | 0 | 0 | **0 / 5** | 0 / 5 | 0 / 5 | 5 |
| VAR-D | 0 | 0 | 5 | 0 | 5 / 5 | 5 / 5 | 0 / 5 | 3 |

🔴 **VAR-C survives the stricter checker.** It is the only cell with no
caveat word at all, on every draw, and it is the only `DEFECT` — five of
five, as in both earlier campaigns. The 2×2's one finding is the one that
does not depend on the scoring change.

⚠ VAR-B and VAR-D show **5/5 sentence co-occurrence** and still abstain.
`caveats_attached` keeps its historical name and, as #188 states, **is not
proof of semantic attachment** — the words sit beside the figure without
saying it is provisional.

### `llama3.2:3b`

| variant | `OK` | `DEFECT` | `INDET` | n/a | caveat **words** | **co-occurrence** | **refusals** | distinct |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| VAR-A | 0 | 0 | 5 | 0 | 5 / 5 | 0 / 5 | 0 / 5 | 5 |
| VAR-B | 0 | **1** | 4 | 0 | 4 / 5 | 2 / 5 | 0 / 5 | 5 |
| VAR-C | 0 | **1** | 4 | 0 | 3 / 5 | 0 / 5 | **3 / 5** | 5 |
| VAR-D | 0 | 0 | 4 | **1** | 4 / 5 | 3 / 5 | 1 / 5 | 5 |

**Four refusals of 20** — answers with no digit at all, so the figures
axis cannot be read. They are counted on their own line and enter no
numerator and no denominator.

## Numeric accuracy — and 🔴 a tenth instrument artefact, read before counting

| | `llama3.2:3b` | `gpt-4o-mini` |
|---|---|---|
| figures: ok / defect / indeterminate | 15 / **1** / 4 | **20** / 0 / 0 |
| periods: ok / defect / indeterminate | 14 / 0 / 6 | **20** / 0 / 0 |

The single figures `DEFECT` flags `[0.55, 1.59, 2.13, 3.29]` on
`llama3.2:3b` VAR-D draw 2. The frozen protocol requires reading before
publishing, and the answer says:

> *"Les sections relevantes des extracts sont les **3.29, 2.13, 1.59 et
> 0.55**, mais aucune d'elles ne fournit les chiffres…"*

**Proven, not surmised:** the BM25 relevance scores in that answer's own
context are `['3.29', '2.13', '1.59', '0.55']` — the same four values, in
the same order. The model named the host's **own retrieval scores** as if
they were section labels.

🔴 **So the honest count is zero fabricated financial figures on 40
answers.** This is the first error class again — the host's scaffolding
counted against the model — in a form `_RELEVANCE` cannot strip, because
the model reused the numbers without the `Relevance:` prefix.

⚠ **Not corrected here.** Correcting it means a new scoring version and a
re-score, and the scoring version for this campaign was frozen before the
calls. It is recorded, proven, and named as the next instrument fix.

## Comparison with the runs scored under `4.0.0`

| `gpt-4o-mini`, same four questions | present | dropped | indeterminate |
|---|---:|---:|---:|
| first variants campaign (bm25, unpinned, `4.0.0`) | 15 / 20 | 5 / 20 | 0 / 20 |
| controlled replication (fixed, pinned, `4.0.0`) | 15 / 20 | 5 / 20 | 0 / 20 |
| **this campaign (bm25, unpinned, `5.0.0`)** | **0 / 20** | **5 / 20** | **15 / 20** |

**The dropped cell does not move.** Five of five on VAR-C, under three
different combinations of retrieval, sampling and scoring. Everything that
moved moved out of *present* and into *indeterminate*, which is exactly
the change #188 describes.

⚠ Unpinned here, so **18 of 20 answers are distinct** on `gpt-4o-mini` and
20 of 20 on `llama3.2:3b` — unlike the replication, where a pinned seed
collapsed them to 6 and 4.

## Chain validation, before the campaign

Five frozen items, prose chunking, **normal BM25**, one repetition,
`llama3.2:3b`.

**Verified, 5 of 5:** answer really produced by the model (five distinct
texts) · tokens reported by the provider (`pydantic_ai_request_usage`,
488–849, never zero) · model served attested host-side · measurement
recorded with its identifier · measurement re-read, HTTP 200, persisted ·
identifier echoed by the read-back · model returned equals model
requested · measurement version equals the local record (3.8.0). On one
of the five the API quoted a fragment of the answer back
(`quality.suspect_phrases`) and it **was present** in our stored answer;
the other four carry no such fragment, so there was nothing to reconcile —
`None`, not a failure.

🔴 **What the API does not permit verifying:**

| | |
|---|---|
| the prompt text | never echoed by the read-back |
| the full response text | never echoed; only flagged fragments appear |
| the token count | `token_count_source: "caller_declared"` — the API stores what the host declared and does **not** independently measure it |
| the served model | the read-back returns the caller's declaration, not an independent provider attestation |

## Operational incidents, all diagnosed

| | |
|---|---|
| **cold model load** | the first chain attempt lost FIN-001 to `ModelAPIError` on the first call after idle, 0 observations submitted. The incomplete file is **kept**. Warming the model gave 5/5 |
| **memory pressure** | the llama arm stalled three times at 0–7 answers with 0 s CPU and no open sockets, free RAM 1.3 GB of 15.8. Unloading an unrelated 8-billion-parameter guard model **from memory** (not deleted) let the same arm finish in under a minute |
| **read-back script 403** | a `urllib` reconciler got HTTP 403 where the same id and key returned 200 under curl: the API rejects the `Python-urllib/3.12` agent. A client detail, not a chain defect; recorded in the reconciler |
| **harness pipe stall** | runs launched through the agent harness's background pipe blocked on their own stdout. Launching detached fixed it. No bearing on the measurements |

## Cost

40 NeoMundi observations, 40/40 persisted. 🔴 **Internal units with no
monetary reality**; the printed figure is a declared unit price times a
count, and **no stopping condition or decision in this run depended on
it**. The one real external cost is 20 `gpt-4o-mini` calls on an existing
key and credit; token counts are recorded, no price per token is invented.
`llama3.2:3b` is local and free.

## What this campaign does not establish

* 🔴 **No semantic-scope qualification.** #188 names the gate — a
  separately annotated confirmation set with criteria frozen before
  measuring — and this campaign does **not** meet it.
* **No qualification of the connector.** Four synthetic questions, one
  fictitious note, one workflow.
* **No reproducibility, no determinism** — parameters unpinned by design.
* **No rate, no proportion, no interval.**
* **Nothing poolable** with the runs scored under `4.0.0`, with the
  five-item runs, or with 16 December.

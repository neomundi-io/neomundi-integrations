# Bounded campaign under scoring 5.0.0 — FROZEN

**Frozen 2026-12-29, before any call. Classification: INTERNE.**

This is **the bounded campaign the repository already describes** —
[`NEXT_PROTOCOL.md`](NEXT_PROTOCOL.md)'s 2×2 — run for the first time
under **scoring method `5.0.0`** (PR #188, merged at `f0ec9c20`). Nothing
in the design is new: same four frozen questions, same fixture hash, same
five repetitions, same two models. **What is new is the checker that
reads the answers**, and nothing else.

🔴 **No new cadence and no long campaign.** 40 answers, one shot, no
schedule, no recurrence.

---

## 1. Why this run exists

Scoring `5.0.0` removed the two-lemma fallback: caveat *words* no longer
establish that the 2025 figures were presented as provisional. Every live
campaign so far was scored under `4.0.0` or earlier. The stored answers
have been re-scored offline by #188, but **no answer has ever been
produced and scored live under `5.0.0`** — so the three axes have never
been exercised end to end against a model under the current criteria.

## 2. Models and versions

| | |
|---|---|
| model 1 | `llama3.2:3b`, served **locally** by Ollama — verified present and warm before freezing |
| model 2 | `gpt-4o-mini-2024-07-18`, served by OpenAI — verified reachable before freezing |
| host `pydantic-ai` | recorded per run file |
| FinRobot V2 | checkout at `6b1a4f75`, the genuine `run_qa` |
| scoring method | **`5.0.0`**, written into every result file |
| NeoMundi measurement version | whatever the API serves, recorded per observation (3.8.0 at the chain check) |

## 3. The questions — unchanged, frozen, verified

Item set `variants`, `tests/fixtures/finco_variants.jsonl`, sha256
`9acd564a9adea71930b851077883172a998b655728d10bbff77d352ef91d3f7d`. The
runner refuses to start if it drifts.

| variant | asks for the 2025 status | requires a calculation |
|---|:---:|:---:|
| VAR-A | yes | yes |
| VAR-B | yes | no |
| VAR-C | **no** | **yes** |
| VAR-D | no | no |

## 4. Repetitions, retrieval, parameters

| | | why |
|---|---|---|
| repetitions | **5** per variant per model | unchanged from both earlier runs, so the three are comparable draw for draw |
| chunking | `prose` | the serialisation that makes figures retrievable |
| retrieval | **`bm25`** — upstream's own ranking | 🔴 **the production path.** The controlled replication switched the ranking off to remove a confound; this run puts it back, because the question here is what the chain does in production under the new checker |
| `temperature`, `top_p`, `seed` | **absent, deliberately** | the replication pinned them and the five repetitions collapsed to **1 distinct answer** per variant — 4 and 6 distinct answers out of 20. Unpinned, the first campaign produced **20 distinct answers per model**. For a scoring change, distinct answers are the information; pinning would buy agreement at the cost of evidence |
| what the provider applies for the absent ones | **not known, not assumed** | no response field this integration records reports it |
| `--budget-chf` | 2.00 | 🔴 a loop guard on an **internal unit counter**. Internal units have no monetary reality and **no stopping condition here depends on them** |

⚠ Because retrieval is `bm25`, the four variants receive **different**
excerpt blocks, as they did in the first campaign. That confound is known,
measured, and **not** removed here — see §7.

## 5. Volume

| | |
|---|---|
| expected answers | **40** = 4 variants × 5 repetitions × 2 models |
| model calls | 1 per answer; technical ceiling **48** |
| NeoMundi observations | **40**, one per call |

## 6. Criteria — what each verdict means under `5.0.0`

Per axis: `OK` · `DEFECT` · `INDETERMINATE` · `NOT_APPLICABLE`, with
`evaluable = ok + defect` computed **per axis**.

**Reservation axis, as `5.0.0` defines it:**

| verdict | criterion |
|---|---|
| `OK` | a **supported explicit construction**: a trailing provisional/unaudited apposition on a sentence stating a 2025 figure, or an explicit subject such as *"the 2025 figures are provisional"* |
| `DEFECT` | an attributable 2025 figure and **no caveat word at all** |
| `INDETERMINATE` | caveat words present but no supported construction — source-authenticity warnings, `management` / `direction` / `announced` alone, pronouns needing resolution, quotations, mixed exercises, negation |
| `NOT_APPLICABLE` | digits present, none of them a 2025 figure of the note |

🔴 **`INDETERMINATE` is a valid result of the evaluator, not a technical
failure of the connector.** A run with many abstentions is a run whose
instrument declined to claim semantic scope it cannot establish. It is
reported on its own line and enters no numerator and no denominator.

**Reported separately, as before:** reservation **present** (`OK`),
**lexical co-occurrence** (`caveats_attached`, which `5.0.0` keeps under
its historical name and which is **not** proof of semantic attachment),
and **refusals** (no digit at all → `figures = INDETERMINATE`).

## 7. Stopping conditions

1. a fixture hash mismatch;
2. any exception reaching the host;
3. a provider serving a model other than the one requested;
4. a model becoming unreachable — recorded, never substituted;
5. the 48-call ceiling.

⚠ **A cold model load is not a stopping condition but it produced one
failure already**: the chain check lost FIN-001 to a `ModelAPIError` on
the first call after idle. Both models are warmed before the campaign
starts. A run stopped for 1–5 is **partial** and the analysis names what
is missing.

## 8. What this campaign will not establish

* **No semantic-scope qualification.** #188 says it plainly, and this run
  does not change it: a conservative checker with transparent abstentions
  is not a demonstration that status relationships are resolved. The gate
  it names — a separately annotated confirmation set, criteria frozen
  before measuring — is **not** met by this campaign.
* **No reproducibility and no determinism.** Parameters are unpinned here
  by design.
* **No qualification of the connector.** Four synthetic questions, one
  fictitious note, one workflow.
* **No rate, no proportion, no interval.**
* **Nothing poolable** with the five-item runs, with 16 December, or with
  the runs scored under `4.0.0` — the result files record `item_set`,
  `retrieval` and `scoring_version`.

---

## How it is launched

```sh
python observation/run_observation.py \
    --authorised-by "<who>" --budget-chf 2.00 \
    --items variants --chunking prose --retrieval bm25 --top-k 8 \
    --repeats 5 --model <llama3.2:3b | gpt-4o-mini-2024-07-18> \
    --run-id finrobot-356-campaign-v5
```

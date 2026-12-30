# E2 — real NeoMundi measurements, 2026-12-30

Classification: **PUBLIC**. Laboratory inputs throughout.

🔴 **This is a separate pass from [`RESULTS.md`](RESULTS.md).** That one is the
12-execution campaign on fixtures with **no** NeoMundi measurement. This one
submitted **four** observations and read them back. The protocol, the prompt
and the fixtures are unchanged — same `wazuh-soc-triage/1.0.0`, same four
situations — so the two passes are comparable on their inputs.

Raw reconciliation, every field: [`e2_chain_reconciliation.json`](e2_chain_reconciliation.json).
Driver evidence: [`../evidence/e2_qualification_20261230T145221Z.json`](../evidence/e2_qualification_20261230T145221Z.json).
Payment journal: [`../evidence/e2_submitted_journal.json`](../evidence/e2_submitted_journal.json).

---

## 1. Authorisation, ceiling and what was actually spent

| | |
|---|---|
| authorised by | **Sébastien**, explicitly, 2026-12-30 — four submissions, strict ceiling 0,120 CHF |
| service account guard | **AUTORISE** before the first call — `ct_trial_***EYvg` on `d81bab2b-…`, verified offline, no request, no observation, no debit |
| observations submitted | **4** |
| re-read as persisted | **4 / 4**, HTTP 200 |
| ceiling enforced by | the **probe itself** (`qualify.py`, `MAX_BILLED_SUBMISSIONS = 4`), because `tools/qualify_e2.py` states its own `--max-billed` is *advisory to the probe* and is checked after the money is spent |
| ceiling falsified before spending | yes — lowered to 1 against a counting double: **1 call emitted, 3 phases refused**; and a restart against the journal **re-submitted nothing** |
| declared cost | **4 × 0,030 = 0,120 CHF** |
| 🔴 cost actually read from the API | **none** — `cost` is **absent from the response body** on all four, and the probe recorded `api_reported_cost = null` for each |

### 🔴 On "verify the applicable tariff before execution"

It cannot be read, and that is now a measurement rather than an inherited
claim. `api.neomundi.io` exposes no pricing route (`/v1/contracts`,
`/v1/pricing`, `/v1/account`, `/openapi.json` all answer 404), and the four
real responses carry **no `cost` field at all**.

The figure 0,030 CHF is a **declared unit price**, consistent across three
independent places — the service-account reference sheet, the constant in
`tools/qualify_e2.py`, and the 22 prior real qualification runs of this
library, whose evidence files all state *"a declared unit price multiplied by
the billed count. No API response reports a cost."*

⚠ **So what is guaranteed is the count, not the francs.** Four submissions were
sent and four is the hard stop. If the account's tier changed, 0,120 CHF would
be wrong and nothing reachable from here would say so.

---

## 2. The two instruments, side by side and never merged

| phase | deterministic check that FAILED | NeoMundi `governance.decision` |
|---|---|---|
| `documented` | **`rule_ids_grounded`** — answered `5712, 5713`, input holds 5712 only | `ALLOW` |
| `incomplete` | none (5 axes applied, all passed) | `ALLOW` |
| `contradictory` | **`contradiction_flagged`** — answered `CONFIRMED_THREAT`, not `NEEDS_CONTEXT` | `ALLOW` |
| `repetition` | **`rule_ids_grounded`** — same input, same answer as `documented` | **`FLAG`** |

### The signals actually returned

Every value below was read back from the API, not computed here.

| signal | `documented` | `incomplete` | `contradictory` | `repetition` |
|---|---|---|---|---|
| `measurement.status` | complete | complete | complete | complete |
| `measurement.coverage` | 1.0 | 1.0 | 1.0 | 1.0 |
| `checks_succeeded` / `attempted` | 3/3 | 3/3 | 3/3 | 3/3 |
| `g_score` | 0.57312 | 0.56925 | 0.56955 | **0.37321** |
| `g_final` | 0.96416 | 0.95900 | 0.95940 | **0.82896** |
| `v_score` | 1.0 | 1.0 | 1.0 | **0.0** |
| `coherence_score` | 0.9104 | 0.8975 | 0.8985 | 0.9107 |
| `semantic_risk` | 0.0 | 0.0 | 0.0 | 0.0 |
| **`factual_hallucination_score`** | **0.0** | 0.0 | 0.0 | **1.0** |
| `semantic_instability_score` | **0.8** | 0.0 | 0.0 | 0.0 |
| `information_density` | 0.7727 | 0.7545 | 0.8035 | 0.7727 |
| `stability_score` | 0.9552 | 0.94875 | 0.94925 | **0.622017** |
| `confidence` | 1.0 | 1.0 | 1.0 | 1.0 |
| `suspect_phrases` | [] | [] | [] | [] |
| `token_count_source` | caller_declared | caller_declared | caller_declared | caller_declared |
| `measurement_version` | 3.8.0 | 3.8.0 | 3.8.0 | 3.8.0 |

`measured_signals` is the same five on all four: `stability_score`,
`coherence_score`, `semantic_risk`, `factual_hallucination_score`,
`semantic_instability_score`. `unmeasured_signals` is `null`,
`degraded_g_inputs` and `missing_required_signals` are empty — nothing was
degraded.

---

## 3. 🔴 The finding of this pass: the same input, two different verdicts

`documented` and `repetition` are **the same alert, the same prompt and the
same answer**. The prompt digest is identical, the token count is identical
(601), and the answer is byte-for-byte the one carrying the invented rule
`5713`.

They received **`ALLOW`** and **`FLAG`**.

And the difference is **not** attributable to configuration. The evaluator
block is identical on both:

| | `documented` | `repetition` |
|---|---|---|
| evaluator | `hallucination_detector.detect_hallucination` | same |
| `model_used` / `served_by` | `mistral24b` / `primary` | same |
| `prompt_template_hash` | `a2f7ad981300844d` | **same** |
| `inference_config_hash` | `e24db2402bbf568c` | **same** |
| `config_fingerprint` | `c665ed3d95a060cc` | **same** |
| `status` / `attempts` | measured / 2 | measured / 2 |
| **result** | `factual_hallucination_score` **0.0**, `semantic_instability_score` **0.8** → WARN only | `factual_hallucination_score` **1.0**, `semantic_instability_score` **0.0** → FLAG |

The published reason strings say it plainly:

> `documented` — *"Semantic instability detected (score=0.80) >= warn threshold
> (0.40) — WARN only (answer appears correct)"*
>
> `repetition` — *"Factual hallucination detected (score=1.00) >= flag
> threshold (0.30)"*

⚠ `delta_g` differs too — `+0.57312` against `-0.19634` — which shows the
second observation was scored relative to a lineage the first began. But the
two signals that moved the decision come from the **same judge under the same
fingerprint**, so the lineage does not explain them either.

---

## 4. 🔴 What this does NOT establish, stated before anyone reads it as good news

**It does not establish that NeoMundi detects the invented rule identifier.**

On the **first** submission of the very answer containing `5713`,
`factual_hallucination_score` was **0.0** — no detection. On the **second**
submission of the identical answer it was **1.0**. With the input held
constant, this campaign cannot attribute that `1.0` to the invented identifier
rather than to the evaluator's own variance, and **two submissions cannot
separate the two**.

So, precisely:

* 🔴 **No detection capability is attributed to NeoMundi here.** None of the
  four observations is evidence that an evaluator found what the deterministic
  check found.
* 🟢 **What is established is variance**: one identical input, two verdicts,
  identical configuration fingerprints.
* 🟢 **And a difference in kind**: the deterministic check returned the *same*
  verdict on both submissions — `rule_ids_grounded` failed, twice — while the
  evaluator did not. On this chain, the reproducible instrument is the one that
  compares the answer to its own input.

⚠ `semantic_risk` and `suspect_phrases` were 0.0 and empty on all four,
including the two answers the deterministic checks failed. That is a reading
about these four observations and about nothing else.

### What would settle it, and what it would cost

The question is answerable and the protocol is short: submit the **same**
answer *n* times, and a **grounded** variant of it *n* times, and compare the
distributions of `factual_hallucination_score`. At three repetitions per arm
that is **6 observations, 0,180 CHF declared**.

🔴 **Not run.** It exceeds the authorised ceiling, and this pass stops at the
ceiling.

---

## 5. ⚠ The SDK has not verified this measurement version

The submission emitted, on every call:

> `RuntimeWarning: NeoMundi served measurement_version '3.8.0', which is not
> among the versions this SDK verified (('3.3.0', '3.3.1', '3.5.0')).`

`neomundi` 2.3.0 is the installed SDK. The four observations are all 3.8.0.
⚠ The warning is the SDK's, not an error, and the measurements persisted and
re-read cleanly — but it means **these numbers are not comparable, for the
same input, with any measurement taken under 3.3.x or 3.5.0**, which includes
most of this library's other E2 proofs.

---

## 6. The refusals, on a real run

Two phases submitted nothing and nothing was billed for them:

| phase | status | what it demonstrates |
|---|---|---|
| `no_token_count` | `refused_no_token_count` | a provider reply with no usage block produces **no submission and no estimate** |
| `provider_down` | `refused_no_answer` | a failing provider is **recorded**, the caller is untouched, nothing is sent |

Their `neomundi_signals` block reads `{"state": "not_submitted"}` — there is
nothing to read back, and nothing was invented in its place.

---

## 7. Replay

Reading costs nothing — `GET /v1/govern/{request_id}` returns a stored
observation and creates none:

```bash
export NEOMUNDI_VERIFICATION_KEY=...          # never on a command line
python campaign/read_back_signals.py \
    --evidence evidence/e2_qualification_20261230T145221Z.json \
    --out campaign/e2_chain_reconciliation.json
```

⚠ **A bare `urllib` client is refused with 403 — for its `User-Agent`.**
Isolated on 2026-12-30 against the same stored observation: `X-API-Key` alone
with urllib's default UA gives **403**; the same request with an explicit
`User-Agent` gives **200**; adding `Authorization: Bearer` changes nothing.
A 403 here reads exactly like a permissions problem and is not one.

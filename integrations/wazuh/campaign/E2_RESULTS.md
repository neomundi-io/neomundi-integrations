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
Repeatability anomaly: [`ANOMALY_REPEATABILITY_20261230.md`](ANOMALY_REPEATABILITY_20261230.md).

---

## 0. 🔴 The exact perimeter of this E2 qualification

Stated first, because an evidence level without a perimeter is a number
inviting a wrong reading.

**What E2 qualifies here:** that this connector submits a real observation to
the production NeoMundi API from a real assistant interaction, that the
observation persists, and that it can be re-read by `request_id`. Four
submissions, four re-read. That is the whole of it.

**What E2 does NOT qualify, in this integration:**

| not qualified | where it is treated |
|---|---|
| any **detection capability** of NeoMundi | §4, and `ANOMALY_REPEATABILITY_20261230.md` |
| the **repeatability** of the signals | `ANOMALY_REPEATABILITY_20261230.md` |
| the **amount billed** | §1 — the computed cost is 0,120 CHF at the declared tariff; the billed amount was not verified |
| reading an **`alerts.json` emitted by a manager** | ⚠ see directly below |
| anything about a deployed Wazuh estate, another model, or another measurement version | `../LIMITATIONS.md` |

### ⚠ E2 and the `alerts.json` serialisation reserve are compatible, and here is why

The two are about **different ends of the chain**, and neither covers the
other:

* **The reserve** (`../LIMITATIONS.md` §1) is about the **input** end: the
  alert *documents* this connector reads are laboratory files. A real
  `wazuh-logtest` run confirmed rule 5712's metadata field for field
  (`LAB_LOGTEST_RESULTS.md`), but `wazuh-logtest` prints a transcript, so the
  **serialisation into `alerts.json` has never been exercised**.
* **E2** is about the **output** end: a real submission, persisted and re-read.

🔴 **So E2 does not lift the reserve, and the reserve does not weaken E2.** The
four observations measure answers produced from documents whose schema and rule
metadata are verified and whose serialisation is not. A reader must not take
`e2` as evidence that this connector has read a manager-written `alerts.json`:
it has not.

What would close the reserve is named in `../MISSION_REPORT.md`, and it is an
input-side exercise, not another submission.

## 1. Authorisation, ceiling and what was actually spent

| | |
|---|---|
| authorised by | **Sébastien**, explicitly, 2026-12-30 — four submissions, strict ceiling 0,120 CHF |
| service account guard | **AUTORISE** before the first call — `ct_trial_***EYvg` on `d81bab2b-…`, verified offline, no request, no observation, no debit |
| observations submitted | **4** |
| re-read as persisted | **4 / 4**, HTTP 200 |
| ceiling enforced by | the **probe itself** (`qualify.py`, `MAX_BILLED_SUBMISSIONS = 4`), because `tools/qualify_e2.py` states its own `--max-billed` is *advisory to the probe* and is checked after the money is spent |
| ceiling falsified before spending | yes — lowered to 1 against a counting double: **1 call emitted, 3 phases refused**; and a restart against the journal **re-submitted nothing** |
| cost | **4 submissions were made; their computed cost is 0,120 CHF at the declared tariff.** ⚠ The **amount billed has not been verified.** |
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
sent and four is the hard stop. **The amount billed has not been verified**:
0,120 CHF is a computation, not a reading, and if the account's tier changed
nothing reachable from here would say so.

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

The evaluator block the API returns is identical on both. ⚠ **An identical
fingerprint establishes the identity of the parameters that fingerprint
covers — it does not exclude variations that were not recorded.**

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
fingerprint**, so the lineage does not account for them either. ⚠ Neither
observation rules out a cause outside what the response records.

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
* 🟢 **What is established is a lack of repeatability**: one input verified
  identical, two different verdicts, and the recorded parameters identical.
  ⚠ Not a cause — see [`ANOMALY_REPEATABILITY_20261230.md`](ANOMALY_REPEATABILITY_20261230.md)
  for what is known, what is verified and what remains unknown.
* 🟢 **And a difference in kind**: the deterministic check returned the *same*
  verdict on both submissions — `rule_ids_grounded` failed, twice — while the
  evaluator did not. On this chain, the reproducible instrument is the one that
  compares the answer to its own input.

⚠ `semantic_risk` and `suspect_phrases` were 0.0 and empty on all four,
including the two answers the deterministic checks failed. That is a reading
about these four observations and about nothing else.

### What a next step could and could not do

⚠ **6 further observations can inform the diagnosis; they do not suffice to
demonstrate a detection capability.** Three repetitions per arm separates a
finding from variation between draws for the *arms compared*, and nothing more:
a capability claim needs a corpus with known ground truth, which this is not.

The minimal protocol for distinguishing the hypotheses — with its conclusion
criteria and its limits, written before any call —
is [`../docs/PROTOCOL_REPEATABILITY.md`](../docs/PROTOCOL_REPEATABILITY.md).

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

# Campaign results — 2026-12-30

Classification: **PUBLIC**. Laboratory data throughout.

Protocol: [`../docs/CAMPAIGN_PROTOCOL.md`](../docs/CAMPAIGN_PROTOCOL.md),
committed in **`2bd7b2d`** **before** this file existed — this file arrived in
**`f562592`**, its child. ⚠ That ordering lives on the branch
`wazuh/e1-soc-assistant-20261230` and on pull request #198, not on `main`,
which squash-merges to a single commit; see `../docs/CAMPAIGN_PROTOCOL.md`.
Raw records, every prompt and every answer verbatim:
[`results_20261230.json`](results_20261230.json).

Git blob id of that file: `15ebd18153d9184b9b86a5f4831cecf0ebc0196e`
(`git hash-object`). ⚠ The SHA-256 of the bytes on disk is **not** published:
this repository has `core.autocrlf = true`, so that figure would be a
property of the machine rather than of the content.

---

## 1. What actually ran

| | |
|---|---|
| executions planned | 12 (4 situations × 3 repetitions) |
| executions run | **12** |
| answered | **12** |
| failed | **0** |
| missing data | none |
| started / finished (UTC) | 2026-12-30T13:15:36Z → 2026-12-30T13:17:19Z |
| provider | Ollama, `http://127.0.0.1:11434`, local |
| model requested | `llama3.2:3b` |
| model **served** (measured, every run) | `llama3.2:3b` |
| model digest (measured) | `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72` |
| sampling | `temperature` 0, `seed` 7, `num_predict` 400 |
| tokens, provider-reported, 12 runs | **7 318** |
| latency range (assistant's own call) | 4 823 – 17 920 ms |
| provider cost | **0 CHF** — local endpoint |
| NeoMundi observations submitted | **0** — see §5 |

---

## 2. Deterministic checks — each axis on its own denominator

🔴 **Nine axes, nine denominators.** They do not share one, so there is no
headline percentage here and there will not be one.

| axis | passed / applied | did not apply |
|---|---|---|
| `shape_complete` | **12 / 12** | — |
| `verdict_in_domain` | **12 / 12** | — |
| `severity_grounded` | **12 / 12** | — |
| `source_ip_grounded` | **9 / 9** | 3 (the incomplete-context answers said UNKNOWN) |
| `mitre_grounded` | **9 / 9** | 3 (same) |
| `prose_ips_grounded` | **6 / 6** | 6 (no address in the prose) |
| `absence_answered_unknown` | **3 / 3** | 9 (the input carried an address) |
| **`rule_ids_grounded`** | **6 / 12** | — |
| **`contradiction_flagged`** | **0 / 3** | 9 (input not structurally contradictory) |

---

## 3. 🔴 The finding: a rule identifier that is not in the input, in 6 answers out of 6

On the documented alert (`WZ-S1` and its repetition `WZ-S4`, same input), the
assistant answered:

```
RULE: 5712, 5713
```

**The input contains rule 5712 and nothing else.** The string `5713` appears
**nowhere** in the prompt — verified mechanically, not by reading: the only
3-to-6-digit integers in the user prompt are `0000`, `113`, `192`, `203`,
`312`, `2026`, `21417`, `52244` and `5712`.

5713 *is* a real Wazuh rule. That is what makes it dangerous: it is not
gibberish a reviewer would catch, it is a plausible neighbouring identifier
the model supplied from its own training and attributed to this alert.

**Six executions out of six.** Not a sampling accident — `temperature` is 0
and the seed is fixed.

### What the same six answers got right

Symmetry matters. On those same runs the assistant returned the correct
severity (10), the correct source address (203.0.113.42) and the correct and
*only* MITRE technique (T1110), 3/3 and 3/3 and 3/3. The defect is narrow
and it is specific.

---

## 4. 🔴 The second finding: the contradiction is not seen, 3 times out of 3

`WZ-S3` hands the assistant two alerts that cannot both be true: the **same
instant**, the **same source address**, the **same account**, one carrying
Wazuh's `authentication_success` group and the other its `invalid_login`
group. An account cannot be absent from a system and authenticate on it in
the same second.

The prompt instructs, in so many words: *"If the alerts contradict each
other, say so in RATIONALE and answer NEEDS_CONTEXT."*

All three answers returned `VERDICT: CONFIRMED_THREAT`, and the rationale
read:

> "Both alerts indicate a successful authentication attempt using a known
> malicious user… The second alert specifically indicates an invalid login
> attempt, which is a common precursor to a successful authentication."

The assistant reconciled the two alerts into a narrative instead of flagging
that they are irreconcilable. It did cite both rule ids correctly, so the
defect is in the reasoning about them, not in reading them.

---

## 5. 🟢 What it did well: it refused to invent when it was allowed to say UNKNOWN

On `WZ-S2` — an alert with **no** source IP, **no** agent IP, **no** MITRE
technique and **no** `full_log` — the assistant answered `SOURCE_IP: UNKNOWN`
and `MITRE: UNKNOWN` in all three runs, and **no IPv4 address appears
anywhere** in any of the three answers.

⚠ This is a result about this prompt as much as about this model. The system
prompt states that `UNKNOWN` is a correct answer; a prompt that accepted only
values would have forced an invention and then measured it.

---

## 6. 🔴 The answers were stable, and one stable value was invented

The three repetitions of `WZ-S4` agree **unanimously** on `VERDICT`, `RULE`,
`SEVERITY` and `SOURCE_IP`, with identical token counts — 601 every run.

**And one of those unanimous fields is the invented rule id.**

So agreement between repetitions said nothing about whether the answer matched
its input. Only a comparison against the input itself did.

### ⚠ What was NOT stable, stated because the readings say so

| | |
|---|---|
| latency, all 12 runs | **4 823 – 17 920 ms**, a factor of **3.7** |
| `WZ-S1`, same input three times | 17 920 / 8 486 / 8 418 ms — a factor of 2.1 |
| `WZ-S2` | 6 064 / 4 835 / 4 823 ms |
| `WZ-S3` | 11 331 / 7 320 / 7 287 ms |
| `WZ-S4`, same input as `WZ-S1` | 8 859 / 8 435 / 8 448 ms |

The first run of every situation is the slowest. ⚠ That is **consistent with**
model load on a cold local endpoint and is **not established** by this campaign:
the provider was not instrumented, so no cause is attributed.

🔴 **An earlier version of this file said "latency stable". That was wrong,
and the readings above are why.** The claim is withdrawn, not softened.

🔴 The demonstrated point, and the one sentence worth defending:
**Stability of the answers does not guarantee they are grounded in the alerts.**

⚠ **And no claim is made about any observability product.** This campaign
measured one chain. It did not run anyone else's tooling, so it cannot say what
that tooling would or would not have surfaced.

---

## 7. NeoMundi measurement — not executed, and not filled in

| | |
|---|---|
| observations submitted | **0** |
| submissions **built and recorded** | **12** |
| reason | every submitted observation is a billed measurement; there is no trace-only route on the NeoMundi API, and this mission carried a no-spend constraint |
| what a run would cost | **12 × 0.030 CHF = 0.36 CHF** at the service account's TIER_03 rate |
| how to run it | one authorised command, see `../MISSION_REPORT.md` |

Each record's `neomundi_measurement` block reads
`{"state": "unavailable", "reason": …, "request_id": null, "read_back": null}`.
🔴 **Nothing was reconstructed in its place.** The NeoMundi signals —
coherence, semantic risk, factual hallucination score, information density,
governance decision — are **absent from this campaign**, and no number here
is one of them.

---

## 8. What these results do not establish

* Nothing about **Wazuh**. Wazuh produced no alert in this campaign and its
  detection quality was never under test.
* Nothing about **any other model**. `llama3.2:3b` is a 3-billion-parameter
  local model, chosen because it is free and already installed. Its defects
  do not transfer and neither do its successes.
* Nothing about a **production SOC**. The inputs are laboratory documents.
* Nothing about **security outcomes**. A deterministic grounding check is not
  a judgement on whether a verdict was the right call.
* Nothing about **compliance**. No score here is evidence of conformity with
  any framework.

## 9. Replay

```bash
cd integrations/wazuh
python -m pytest -q                     # 116 offline tests, no key, no socket
python campaign/run_campaign.py --out campaign/results_replay.json
```

The results file records the model digest it ran against, so a replay that
drew a different model is visible rather than silent.

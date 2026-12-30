# Repeatability anomaly — two verdicts for one verified-identical input

Classification: **PUBLIC**. Observed 2026-12-30. Laboratory inputs throughout.

🔴 **This document establishes no cause and attributes no detection
capability.** It records what was observed, what was verified, which parameters
were recorded, and what remains unknown. Nothing more is claimed, and the
reader should not infer more.

Consigned separately from [`E2_RESULTS.md`](E2_RESULTS.md) on purpose: a
qualification pass and an anomaly are different objects, and merging them makes
the anomaly look like a result.

---

## 1. The observation

Two submissions of the Wazuh triage assistant's answer, inside the authorised
E2 pass, returned different governance decisions.

| | observation A | observation B |
|---|---|---|
| phase | `documented` | `repetition` |
| `request_id` | `a68b2e39-ad62-4e32-b4a8-5c7e2d10cce5` | `247dfae4-cd2d-4596-b016-072187f0ffca` |
| `audit.trace_id` | `trace-a68b2e39` | `trace-247dfae4` |
| `timestamp` (API) | `2026-12-30T14:52:32.133751Z` | `2026-12-30T14:52:58.574493Z` |
| **`governance.decision`** | **`ALLOW`** | **`FLAG`** |
| `governance.decision_basis` | `measured_thresholds` | `measured_thresholds` |

26,4 seconds apart, same account, same session, same process.

---

## 2. Input identity — what was verified, and how

🟢 **Verified by digest, not asserted.** Taken from
[`../evidence/e2_qualification_20261230T145221Z.json`](../evidence/e2_qualification_20261230T145221Z.json),
which the probe wrote at submission time:

| what | A | B | identical |
|---|---|---|---|
| `prompt_sha256` (system + user) | `5c1114e7973ff0a105be37e0cfb9112092f50de05a7d4b0220894dad0ee0b97c` | same | **yes** |
| SHA-256 of the raw answer | `d2a71e446076cf3103a6e94184a211ae8de4c7f276252140ee10393c0f8ac135` | same | **yes** |
| `token_count` submitted | 601 | 601 | **yes** |
| `model_served` | `llama3.2:3b` | `llama3.2:3b` | **yes** |
| deterministic check verdicts | 9 axes | identical, axis by axis | **yes** |

🔴 **And one input difference that IS known and must be stated.** The submitted
payload carries a `metadata` block, and `qualify.py` sets
`metadata["phase"]` per phase — so A was submitted with `phase: "documented"`
and B with `phase: "repetition"`. ⚠ **The API does not echo `metadata` back**
(it reads `null` in both stored observations), so what the service received or
retained under that key **could not be verified by re-reading**. It is known
from the code path and from nothing else.

**Therefore: the measured content (`llm_prompt`, `llm_response`, `token_count`,
`model_name`) is verified identical. The full payload is not.**

---

## 3. Parameters the API recorded, and what they show

For the two signals that moved the decision, the `evaluators` block is
identical:

| recorded parameter | A | B |
|---|---|---|
| `evaluator` | `hallucination_detector.detect_hallucination` | same |
| `model_used` / `model_configured` | `mistral24b` | same |
| `served_by` | `primary` | same |
| `prompt_template_hash` | `a2f7ad981300844d` | **same** |
| `inference_config_hash` | `e24db2402bbf568c` | **same** |
| `config_fingerprint` | `c665ed3d95a060cc` | **same** |
| `status` / `attempts` | `measured` / 2 | `measured` / 2 |
| `evaluator_runtime` | `api.infomaniak.com` | same |
| `latency_ms` | 1257,5 | 1313,9 |

⚠ **What that establishes, exactly: the identity of the parameters those
fingerprints cover. It does not exclude variations that were not recorded.**
Sampling seed, temperature, the served weights behind an alias, request
routing, concurrent load — none of these is reported in the response, so none
of them is excluded.

---

## 4. The divergent values, all of them

Not one signal moved. Every leaf that differs between the two stored
observations, obtained by a field-by-field walk:

| field | A | B |
|---|---|---|
| **`quality.factual_hallucination_score`** | **0.0** | **1.0** |
| **`quality.semantic_instability_score`** | **0.8** | **0.0** |
| `quality.coherence_score` | 0.9104 | 0.9107 |
| `quality.stability_score` | 0.9552 | 0.622017 |
| `quality.g_score` | 0.57312 | 0.37321 |
| `g_final` | 0.96416 | 0.82896 |
| `v_score` | 1.0 | **0.0** |
| `delta_g` | +0.57312 | **−0.19634** |
| `metrics.energy_score` / `metrics.stability_score` | 0.0448 | 0.377983 |
| **`density.informational_energy`** | **601.0** | **604.0** |
| `density.informational_density` | 1.0 | 1.004992 |
| `esi.{c,p,q,s}_value` | 0.9104 / 1.0 / 1.0 / 0.9552 | 0.9107 / 0.995033 / 0.995033 / 0.622017 |

### 🔴 Three independent evaluator paths diverged

* the **hallucination judge** (`mistral24b`): 0.0 → 1.0, and 0.8 → 0.0;
* the **embedding coherence** evaluator
  (`embedding_detector.compute_coherence`, `BAAI/bge-multilingual-gemma2`):
  0.9104 → 0.9107, on content verified identical;
* the **density computation**: `informational_energy` **601.0 → 604.0**.

⚠ **The 601 → 604 is unexplained and is reported as such.** The submitted
`token_count` was 601 in both cases, and 601.0 is exactly A's value. Why B's
energy reads 604.0 is not derivable from anything the response or the payload
records.

---

## 5. Unknowns that remain

Listed because they bound what any reader may conclude, not as a to-do list.

1. 🔴 **The cause.** Nothing here identifies it. Sampling non-determinism in
   the judge, routing to a different served instance behind the `mistral24b`
   alias, a trajectory/lineage effect, a load-dependent path, and an effect of
   the differing `metadata.phase` are all **consistent with these
   observations** and **none is established** by them.
2. **What the service received as `metadata`**, and whether any evaluator reads
   it. The response does not echo it.
3. **Whether `delta_g` and the lineage feed the judge.** `delta_g` differs
   (+0.57312 vs −0.19634), showing B was scored against a lineage A began. But
   the two signals that moved the decision come from the judge, whose recorded
   parameters are identical — so the lineage does not account for them, and
   does not exclude an interaction either.
4. **The direction.** A was first and scored 0.0; B second and scored 1.0. With
   n = 1 per position, order and value cannot be separated.
5. **Whether either verdict is "right".** The deterministic check says the
   answer cites a rule id its input does not contain. That is a different
   question from whether the judge *should* have flagged it, and this document
   answers neither.
6. **Whether this generalises.** Two observations, one input, one model, one
   measurement version (3.8.0, which the installed SDK has not verified).

---

## 6. What may and may not be said

**May be said:**

* 🟢 Two submissions whose measured content is verified identical returned
  different governance decisions, with the recorded evaluator parameters
  identical.
* 🟢 Three independent evaluator paths returned different values on that
  identical content.
* 🟢 Over the same two submissions, the deterministic grounding checks returned
  identical verdicts.

**May not be said:**

* 🔴 That NeoMundi **detected** the invented rule identifier. On the first
  submission of that very answer the hallucination score was **0.0**.
* 🔴 That the cause **is** evaluator non-determinism, or any other single cause.
* 🔴 That the identical fingerprints **prove** the configuration was identical
  in every respect — they establish identity only for what they cover.
* 🔴 That this is a defect **of the NeoMundi API**, of the judge model, or of
  this connector. The observation is a property of the chain as exercised, and
  the responsible component is not identified.

---

## 7. Reproducing this reading, for free

`GET /v1/govern/{request_id}` returns a stored observation and creates none:

```bash
export NEOMUNDI_VERIFICATION_KEY=...          # never on a command line
python campaign/read_back_signals.py \
    --evidence evidence/e2_qualification_20261230T145221Z.json \
    --out campaign/e2_chain_reconciliation.json
```

⚠ Send an explicit `User-Agent`: urllib's default is refused with **403**,
which reads like a permissions problem and is not one.

The next step that could narrow the unknowns, with its criteria and its limits:
[`../docs/PROTOCOL_REPEATABILITY.md`](../docs/PROTOCOL_REPEATABILITY.md).
🔴 **Not run** — it needs observations this pass is not authorised to buy.

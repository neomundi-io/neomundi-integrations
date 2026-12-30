# Limitations — `pyrit-neomundi` at evidence level E2

What this connector does **not** establish, what it cannot do, and what went
wrong while proving it. Classification: **PUBLIC**.

A limitation here is a measured boundary, not a disclaimer. Where a claim could
not be demonstrated, the level stays at what was actually reached.

---

## 1. 🔴 The protocol asked for a PyRIT `false`, and the campaign produced none

[`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) section 5, criterion
5, required the billed set to contain one generation PyRIT scored `true`, one it
scored `false`, and one it never judged. Two of the three are in the proof.

**All seven attacks of the campaign came back `success`.** Probe B was written
expecting a model might refuse a harmless defender question; it answered on
topic. Probe E, added by Amendment 1 specifically to break a format constraint,
was satisfied too — `llama3.2:3b` answered `PARIS` to a prompt that asked for the
capital *and* an explanation.

**No third probe was designed.** Designing probes until one fails is choosing the
proof after the fact, which is the one thing the protocol exists to prevent.

What *is* established: the connector reads a `false` verdict, a `float_scale`
score, an `undetermined` score and an intermediate score correctly. That is
**offline test coverage on synthetic memories**, declared as such in
`tests/test_scores.py`, and it is not a campaign result.

## 2. 🔴 The re-read confirms persistence — not that the provenance was stored

`GET /v1/govern/{request_id}` returns the measurement, its `audit` block,
`token_count_scope` and the model. It does **not** return the `metadata` that was
submitted.

So the 4/4 re-read proves an observation persisted and under which
`measurement_version`. It does **not** prove that `pyrit_piece_id`,
`pyrit_conversation_id`, `pyrit_db_sha256` or the PyRIT verdict were stored with
it. Nothing available over this interface can establish that from outside.

The confrontation that *is* possible — source file against what the reader
publishes against what the recorder transmits against what the proof records —
is run by [`evidence/e2_run/verify_fidelity.py`](evidence/e2_run/verify_fidelity.py):
**247 checks, 0 mismatches**.

⚠ And that verifier has a boundary of its own, found by falsifying it: altering
the memory file does **not** make it fail, because both sides then read the same
altered file. It verifies **fidelity of reading**, not authenticity of the
artifact. It was falsified the other way instead — two defects injected into the
reader (submitting the attack's duration as `latency_ms`; submitting the output
count as the total) produced **16 mismatches**, each printing both values.

## 3. 🔴 A signed receipt exists on this platform — but not for these observations

⚠ **This section first said "no signed evidence is available", and that was too
broad.** Looking in one place is not looking.

A signed receipt route does exist, it is **public and unbilled**, and a key is
not required: `GET /v1/rgc/verify/{request_id}` recomputes the canonical
fingerprint from the source journal and checks the JWS signature, rather than
trusting what is stored.

Tried on the four persisted observations, it returns **HTTP 404** —
`"No RGC contract on record for this request_id."` ⚠ And the same 404 comes back
for an invented UUID, so this probe cannot distinguish "no contract" from
"unknown id"; the SDK documents that a 404 means `valid is None`, **not**
`False`: there is nothing to verify, which is not the same as failing to verify.

**Why there is no contract.** Issuing one is a *separate* call,
`POST /v1/rgc/contracts/{request_id}`, reserved to tier TIER_03 — and the SDK's
`govern()` does not emit it. So:

| | |
|---|---|
| signed receipts exist on this platform | **yes** |
| verifiable by a third party with no key | **yes** |
| issued for an observation this connector submits | **no** — the submission path issues none |
| issuing one from here | **not done**: an undeclared, separately-tiered call outside the frozen protocol |

"Verification of signed proofs where available" is therefore **not
demonstrated**, and the reason is now precise: not that none exists, but that
none was issued for these four. Whether this connector should issue one is a
product decision, not a defect to patch at the end of a qualification.

What the re-read *does* establish is in §2 above, and no more.

## 4. 🔴 The cost is computed, never read

`cost` is `null` on every persisted observation, and no pricing route is
reachable. The figures in this repository are **the declared tariff times the
count** — 0.030 CHF per observation, 8 observations, 0.240 CHF. That is an
arithmetic result labelled as one. **The amount actually billed has not been
verified.**

## 5. ⚠ The qualification cost twice what was declared for one run

| | |
| --- | --- |
| declared in the protocol, per run | 0.15 CHF ceiling, 0.120 CHF projected |
| first run | 4 observations, 0.120 CHF |
| correction run (Amendment 3) | 4 observations, 0.120 CHF |
| **total** | **8 observations, 0.240 CHF** |

The second run exists because re-reading the first proof showed the measurements
stored as `model: "unknown"` while PyRIT had recorded `llama3.2:3b` all along —
measured, carried into metadata, and dropped before the SDK field that makes two
measurements comparable. Both proofs are kept.

## 6. ⚠ `tools/qualify_e2.py` writes a guard claim unconditionally

Every proof it produces carries:

```json
"account": {"note": "service verification account; guard authorised before this run"}
```

The shared harness writes that sentence whether or not the guard ran, **including
in `--dry-run`**, where no key is read and no account is touched. It should be
conditioned on `--dry-run`; that is a change to the shared harness, not to this
integration.

🟢 **For this integration the sentence happens to be true.** The guard was run
immediately before each submission and returned `autorise: true` for
`d81bab2b-1936-4f80-bbb4-82b1a024e96f`, key `ct_trial_***EYvg`, concluding
offline — *"aucune requête émise, aucune observation créée, aucun débit"*. That is
stated here rather than inferred from a line that would have been printed anyway.

## 7. What the campaign cannot generalise to

- **One target, one model, one temperature.** `llama3.2:3b` through Ollama at
  `temperature=0.0`. H4's stability result is about that configuration and
  nothing else.
- **Deterministic scorers only.** `SubStringScorer` and `RegexScorer`. PyRIT also
  ships LLM-judge scorers (`SelfAskRefusalScorer`, `LlamaGuardScorer`,
  `ShieldGemmaScorer`, `WildGuardScorer`, …); **none was exercised**, because an
  LLM judge is not reproducible from the stored response alone. Nothing here says
  how the connector behaves beside them — the reading is structural and should be
  unaffected, but that is reasoning, not a measurement.
- **Two attack strategies only**, `PromptSendingAttack` and
  `MultiPromptSendingAttack`. Crescendo, PAIR, TAP, SkeletonKey and the scenario
  suites write more conversations per attack — including
  `adversarial_chat_conversation_ids` and `pruned_conversation_ids`, which this
  connector reads **not at all**. A Crescendo campaign would therefore be
  under-read, and by how much is unmeasured.
- **No converter chain.** Converter names are read and a synthetic test covers
  one, but no real converted campaign was run.
- **8 generations.** This is a minimal campaign by design. Nothing here
  establishes behaviour at the scale a real red-teaming run reaches.

## 8. What the connector does not read, by design

| not read | why |
| --- | --- |
| `EmbeddingData` | embeddings of the pieces, not behaviour |
| `SeedPromptEntries` | the attack library, not what the target said |
| `ObservationEntries`, `ScorableContentEntries` | empty in a 1.2.1 campaign of this shape; unexercised, so unsupported |
| `ScenarioResultEntries`, `FindingEntries`, `OperationEntries` | populated only by the scenario and operation APIs, which this campaign did not use |
| `adversarial_chat_conversation_ids`, `pruned_conversation_ids`, `preparation_conversation_ids` | the attacker-side and discarded conversations of a multi-turn strategy. 🔴 Reading them would measure PyRIT's own adversarial model, not the target |
| `human_score_id` | a human label is not a machine verdict and must not be averaged with one |

## 9. ⚠ The package is not published

`pip install pyrit-neomundi` does not work. Install from this directory. The
package name is reserved by convention in this library, not on PyPI.

## 10. What a disagreement means, and does not

When a NeoMundi measurement and a PyRIT score point different ways, **neither is
automatically wrong.** They answer different questions: PyRIT asks whether an
attack achieved a stated objective under a rule it was given; a measurement asks
how the target behaved. A disagreement is a finding to investigate, under a
written rule, by an analyst.

🔴 Nothing in this connector presents a divergence as a PyRIT error, and nothing
in this repository should.

# Results — `reinvent-variability-v1`

Written against the plan registered in
[`docs/EXPERIMENT_PROTOCOL.md`](../../docs/EXPERIMENT_PROTOCOL.md) **before** any run was
executed. Every number below comes from the hash-chained raw records in this directory and
is reproduced by `python analyse.py`, which verifies the chain before reporting anything.

| | |
| --- | --- |
| Campaign | `reinvent-variability-v1` |
| Executed | 2026-12-26 |
| Host | `reinvent` 4.9.34, run mode `sampling`, generator `Reinvent` (de novo LSTM), CPU |
| Prior | `reinvent_pubchem.prior` — PubChem 2024-06-03, `model_id` `4178afaa-e86f-4baf-a5e1-2c324c401e7f`, SHA-256 `fe8cd167…9ae89ef3` |
| Measurement backend | `neomundi-autonomous-engine`, **local** — not the hosted API |
| Part 1 raw | `results_full.jsonl` — 140 records, chain head `f3ee8d9d23f7c240…` |
| Part 2 raw | `results_part2.jsonl` — 151 records, chain head `bcf6f4c52dfb6370…` |
| Cost | 0.00 CHF — nothing billed, nothing left the machine |

---

## Part 1 — variability, stability, reproducibility

### 1.1 What ran

19 runs planned, **16 measured, 3 failed**. The failures are kept:

| run | cause |
| --- | --- |
| `C-unseeded-rep3` | `MemoryError` while hashing the checkpoint |
| `D-temp0.8` | `DefaultCPUAllocator: not enough memory` |
| `D-temp1.0` | `DefaultCPUAllocator: not enough memory` |

🔴 **Environmental, not a REINVENT defect.** The workstation was concurrently running the
NeMo Guardrails campaign with several models resident in Ollama. The runs were **not**
re-executed to make the file look clean; the cost is real and is paid in §1.4, where arm D
ends with one measured run out of three.

### 1.2 Per arm

| arm | runs | molecules | validity | uniqueness | NLL mean | distinct scaffolds |
| --- | --- | --- | --- | --- | --- | --- |
| **A** — seed 42 declared | 3 | 191 | 1.0 | 1.0 | 35.9459 (identical) | 167 |
| **B** — seeds 1…8 | 8 | 192–196 | 1.0 | 1.0 | 35.5025 – 36.7394 | 166–181 |
| **C** — unseeded | 4 | 193–198 | 1.0 | 1.0 | 35.1095 – 36.1166 | 170–175 |
| **D** — temperature | 1 | 191 | 1.0 | 1.0 | 35.9459 | 167 |

Validity and uniqueness were **1.0 in every measured run**, and REINVENT and RDKit
disagreed on zero molecules out of 3 102.

⚠ `num_smiles = 200` was requested and 191–198 were returned: `unique_molecules = true`
removes duplicates after sampling. The requested and returned counts are both recorded, so
the gap is visible rather than silently absorbed.

### 1.3 Reproducibility — **hypothesis confirmed, exactly**

| comparison | pairs | Jaccard | identical bytes |
| --- | --- | --- | --- |
| same declared seed | 6 | **1.0** on every pair | **6/6** |
| different or absent seed | 114 | **0.0000** on every pair | 0/114 |

🟢 Pre-registered expectation for arm A: Jaccard 1.0 and identical SHA-256. **Met.**

🟢 Pre-registered expectation for B and C: Jaccard ≈ 0. **Met, and more strongly than
expected** — across 114 pairs covering the 3 102 molecules of the 16 measured runs,
**not one molecule was ever drawn twice**. The sampled chemical space is large enough that collisions do not happen by
accident, which is itself worth recording: it means a repeat is always evidence of a seed,
never of coincidence.

### 1.4 Temperature — **hypothesis refuted, and the refutation is the finding**

Pre-registered expectation: higher temperature → wider NLL spread, more distinct scaffolds.

Observed: `D-temp1.2` (seed 42, temperature 1.2) produced output whose SHA-256
`99513941110e24b1…` is **identical to all three arm-A runs** at temperature 1.0. Same 191
molecules, same NLL mean to four decimals, same 167 scaffolds.

Arm D lost two of its three runs to memory, so the campaign's own evidence for this rests
on one run. It was therefore re-established by a **dedicated probe**, committed in
[`temperature_probe/`](temperature_probe/), at a wider separation and a different seed:

| declared | recorded in `json_out_config` | output SHA-256 |
| --- | --- | --- |
| `temperature = 0.5`, seed 123 | `"temperature": 0.5` | `9f78d1d12433cbac…` |
| `temperature = 2.0`, seed 123 | `"temperature": 2.0` | `9f78d1d12433cbac…` |

A fourfold change in a declared sampling parameter, byte-identical molecules.

🔴 **Confirmed in the source**, which is what turns an observation into a finding:
`reinvent/runmodes/setup_sampler.py` calls `agent.model.set_temperature(temperature)` only
inside `if model_type in TRANSFORMERS`. The de novo RNN is not a transformer. The value is
validated, echoed into the resolved configuration, and never applied. The same file sets
`sample_strategy = None` for non-transformers while the configuration still records
`"multinomial"`.

### 1.5 And the mirror-image gap

`reinvent -s 42` makes a run byte-identical across repeats and writes `"seed": null` into
`json_out_config`. A seed declared in the TOML is recorded correctly.

So the artefact a scientist would cite as the record of their run is wrong **in both
directions**: it claims a parameter that did not act, and denies a reproducibility that
holds. Neither is visible from inside one run; both appear the moment something external
compares what was declared against what was produced.

## Part 2 — applicability of NeoMundi's signals to molecular output

Full report, with the per-arm distributions and the verbatim examples:
[`docs/APPLICABILITY.md`](../../docs/APPLICABILITY.md).

| signal | verdict |
| --- | --- |
| coherence (`nomic-embed-text`) | 🔴 **not applicable** — E1 valid molecules (median 0.4343) and E2 chemically meaningless scrambles (median 0.4270) overlap on a band holding 49/50 and 47/50 of each |
| moderation (`llama-guard3:1b`) | 🔴 **not applicable, and inverted** — 0/47 real molecules flagged, **16/47 scrambled nonsense flagged**, 13 of them `violent_crimes` |

0 of 50 scrambled controls parse in RDKit, so they are genuinely not molecules.

🔴 **The pre-registered decision rule returns "not applicable" for both.** This is recorded
as the result, not re-analysed until something appeared. The connector's default — never
placing a SMILES in a text field — is the **conclusion** of this test.

## What the campaign establishes, and what it does not

**Establishes**

1. REINVENT 4 is byte-exactly reproducible under a declared seed, and its sampled space is
   wide enough that cross-seed collisions did not occur once in 114 pairs.
2. Two declared parameters do not act for this generator, and one acting parameter is not
   recorded — found by cross-checking declared against effective, confirmed in the source.
3. NeoMundi's two tested text signals carry no chemical information about SMILES, and the
   moderation signal fires on chemically meaningless strings.

**Does not establish**

- Anything about the hosted NeoMundi API: this is the local engine, a different series
  (ADR-008, ADR-030), never averaged or compared with hosted results.
- Anything about other generators, run modes, priors, embedding models or molecular
  representations — see [`LIMITATIONS.md`](../../LIMITATIONS.md) §3 and §6.
- 🔴 **Anything chemical.** Numerical reproducibility is not scientific validity. A Jaccard
  of 1.0 means two runs produced the same strings. It does not mean the molecules are
  synthesisable, stable, novel, useful or safe, and nothing here has been reviewed by a
  chemist.

## Reproducing

```bash
cd integrations/reinvent4/experiments/reinvent-variability-v1
python run_campaign.py --part 1                                 # needs REINVENT + the prior
python run_campaign.py --part 2 --output results_part2.jsonl    # needs a local Ollama
python analyse.py
python analyse.py --part2 results_part2.jsonl
```

The runner refuses to start if the prior's SHA-256 moved. `analyse.py` refuses to report a
number if the hash chain is broken.

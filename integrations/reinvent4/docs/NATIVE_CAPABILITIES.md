# What REINVENT 4 already does — established by execution

**Step 1 of the DevRel method.** Every claim below was produced by running `reinvent`
**4.9.34** on CPU against the public `reinvent_pubchem.prior`, on **2026-12-26**, and
reading what came back. Where a claim is confirmed in the source as well, the file and the
line are named — because two independent confirmations of a claim about someone else's
software is the minimum before publishing it.

---

## 1. What it is

REINVENT 4 is AstraZeneca's open-source molecular design framework: a set of generative
chemistry models driven by TOML configuration through one CLI. Apache-2.0,
`requires-python >=3.11`. Four run modes — `sampling`, `staged_learning` (reinforcement
learning), `transfer_learning`, `scoring` — and seven generators, from the original
de novo RNN to transformer-based Mol2Mol and Pepinvent.

The prior used here is the **Reinvent de novo RNN**: a 3-layer LSTM, 5 880 195 parameters,
embedding 256, hidden 512, vocabulary 131 tokens, trained on **PubChem 2024-06-03**.
Published on Zenodo (10.5281/zenodo.20701824, Apache-2.0), SHA-256
`fe8cd1678452ad292a8f93e97cb19a85959b729e17113e157180d5e69ae89ef3`.

## 2. The native output surface

### 2.1 The sampling CSV

`reinvent.runmodes.samplers.run_sampling.HEADERS` defines one header set per generator.
Every one carries `SMILES`, `SMILES_state` and `NLL`; the rest are generator-specific
(`Scaffold`, `R-groups`, `Warheads`, `Linker`, `Input_SMILES`, `Tanimoto`, `Fillers`).

```
SMILES,SMILES_state,NLL
O=C(CC1CSC(=S)N1Cc1ccc(Cl)c(Cl)c1)Nc1ccc(Cl)cc1,1,36.29
COCC(Cl)C(C)Nc1ccn2nccc2n1,1,29.92
```

`SMILES_state` is REINVENT's own validity verdict —
`SmilesState.INVALID = 0 · VALID = 1 · DUPLICATE = 2`. `NLL` is the model's own negative
log-likelihood: how surprised the model is by its own output. **It is not a quality score,
and nothing here treats it as one.**

### 2.2 The resolved configuration

With `json_out_config` set, REINVENT writes the configuration it actually resolved — every
default filled in. This is the closest thing the host has to a provenance record, and §4.2
is about the one place it is not enough.

### 2.3 The checkpoint's own metadata

A `.prior` file carries, beside its weights, a metadata block REINVENT stamps itself:

| field | value in the prior used here |
| --- | --- |
| `model_id` | `4178afaa-e86f-4baf-a5e1-2c324c401e7f` (uuid4) |
| `hash_id` | `cb6c8ae795fefcc07c366041382b353d` (xxhash xxh3_128) |
| `origina_data_source` | `PubChem 2024-06-03` *(REINVENT's own spelling)* |
| `creation_date` | UNIX epoch |
| `model_type` | `Reinvent` |

This is unusually good provenance for a released model, and the connector carries it
through rather than re-deriving anything.

### 2.4 Native quality controls

`unique_molecules = true` deduplicates and canonicalises; invalid SMILES are counted and
removed, and the run log says how many (`Removed 0 invalid SMILES`). Optional TensorBoard
logging covers NLL histograms and molecule grids.

## 3. Reproducibility — the host does this properly

**Established by execution.** Two runs of the same configuration with `seed = 42` produced
**byte-identical** output files. Measured again at n = 200 across the campaign: six pairs
under a declared seed, Jaccard 1.0 on canonical SMILES, 6/6 identical SHA-256.

And a different seed shares nothing: across **114 pairs** of runs with different or absent
seeds, covering the 3 102 molecules of the 16 measured runs, the Jaccard overlap was
**0.0000 in every single pair**. Not one molecule was ever drawn twice.

🟢 **So REINVENT 4 is exactly reproducible when told to be, and the chemical space it
draws from is large enough that collisions do not happen by accident.** That is the
favourable finding, and it belongs here beside the two unfavourable ones.

## 4. Two provenance gaps, found by running it

These are the findings that justify an external observation layer, and neither is visible
without cross-checking what was declared against what happened.

### 4.1 A command-line seed is not written into the run's own record

```
reinvent -s 42 sampling.toml      →  output byte-identical across runs
                                  →  json_out_config records  "seed": null
```

```
seed = 42   (in the TOML)         →  json_out_config records  "seed": 42
```

**Confirmed by execution, both ways.** A run seeded on the command line is perfectly
reproducible and its own provenance record says it was not seeded. Anyone reconstructing
the experiment from the configuration alone would conclude it could not be reproduced —
and would be wrong, in the direction that loses a result.

🔴 The connector reports `seed: None` here, because that is what the host recorded.
Inferring the seed from the fact that two outputs matched would be exactly the kind of
fabrication this library forbids. **The gap is the finding; closing it silently would
destroy it.**

### 4.2 `temperature` is accepted, recorded, and inert for this generator

| declared | recorded in `json_out_config` | output SHA-256 |
| --- | --- | --- |
| `temperature = 0.5`, seed 123 | `"temperature": 0.5` | `9f78d1d12433cbac…` |
| `temperature = 2.0`, seed 123 | `"temperature": 2.0` | `9f78d1d12433cbac…` |
| `temperature = 1.0`, seed 42 | `"temperature": 1.0` | `99513941110e24b1…` |
| `temperature = 1.2`, seed 42 | `"temperature": 1.2` | `99513941110e24b1…` |

A fourfold change in a declared sampling parameter produced **byte-identical molecules**.

**Confirmed in the source.** `reinvent/runmodes/setup_sampler.py` calls
`agent.model.set_temperature(temperature)` **only** inside `if model_type in TRANSFORMERS`.
The Reinvent de novo RNN is not a transformer, so the value is read from the config,
validated by `reinvent/runmodes/samplers/validation.py`
(`temperature: float = Field(1.0, gt=0.0)`), echoed into the resolved configuration — and
never applied.

The same file shows a second case: `sample_strategy` is set to `None` for non-transformer
models, while the resolved configuration still records `"sample_strategy": "multinomial"`.

⚠ **This is not a bug report.** The TOML schema is shared across seven generators and the
parameter is genuinely generator-specific; REINVENT's own example config comments
`temperature` only under the transformer sections. The defect is not in the model — it is
that **the artefact a scientist would cite as the record of their run declares parameters
that did not act.**

🔴 And this is precisely Station's rule 11, arriving in computational chemistry:
*record the parameters sent **and** the parameters actually accepted.* A provenance field
whose value is known in advance is worse than an absent one, because it is trusted.

## 5. What REINVENT 4 does NOT do, and does not claim to

Stated so the complementarity argument rests on checked absences:

- **No durable record of a run.** The CSV and the config JSON are files in a working
  directory. Nothing is hash-chained, nothing is signed, nothing resists being edited
  afterwards, and nothing links one run to the next.
- **No cross-run comparison.** Each invocation is independent. Whether two runs produced
  the same molecules is a question the framework does not ask.
- **No declared-versus-effective check.** §4 is the direct consequence.
- **No behavioural measurement of the generation.** `NLL` is the model's own likelihood of
  its own output. It says nothing about stability over time, nor about agreement between
  runs, nor about anything an external observer would recognise as a measurement.

These are not shortcomings of a generator. Generating is what REINVENT does, and it does it
reproducibly. Recording, chaining, cross-checking and comparing are a different job.

## 6. Reproducing every number above

| claim | how |
| --- | --- |
| §2.1 CSV shape | `tests/fixtures/sampling_*.csv`, read by `tests/test_read.py` |
| §2.3 checkpoint metadata | `read_checkpoint_metadata()`, needs the prior and torch |
| §3 reproducibility | `experiments/reinvent-variability-v1/`, arm A, and `tests/test_read.py::TestReproducibility` |
| §4.1 CLI seed gap | `tests/test_read.py::TestProvenance::test_an_absent_seed_is_none_and_that_is_the_point` |
| §4.2 inert temperature | `experiments/reinvent-variability-v1/temperature_probe/` — the two CSVs and the two configs, committed |

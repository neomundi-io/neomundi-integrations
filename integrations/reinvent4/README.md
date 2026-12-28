# REINVENT 4 (AstraZeneca) × NeoMundi

[Français](README_FR.md) · [Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) · [What it adds](VALUE.md) · [Native capabilities](docs/NATIVE_CAPABILITIES.md) · [Applicability](docs/APPLICABILITY.md) · [Protocol](docs/EXPERIMENT_PROTOCOL.md)

**Research note** · [Two identical files. Where did 123 go?](docs/SEED_PROVENANCE.md)

**In two REINVENT 4.9.34 runs, both launch records specify 123 and both CSVs contain the same 46 data rows. The JSON shows 123 when the value comes from the input file and null when supplied on the command line.**

**Keep for each run**

1. The exact command line used to start the run, including all arguments.
2. The original configuration file (TOML).
3. The exact REINVENT version.
4. The JSON file exported by REINVENT.
5. The output files (CSV) and their SHA-256 hashes.

Keep the originals secure. Remove secrets and private paths from shared copies.

**What the MOLECULAR-02 campaign records**

The campaign tools, separate from this connector, create a launch receipt (receipt.json). It records the command arguments (args) and the seed in the exported JSON (saved_seed). In run C, the arguments show 123 while the JSON says null. REINVENT alone does not produce this receipt.

This connector reads the sampling CSV, the resolved configuration and the prior checkpoint
a finished REINVENT run already wrote. It never runs REINVENT, never re-derives its
verdicts, and never imports it.

---

## Status

| | |
| --- | --- |
| Category | Molecular AI |
| Maturity | experimental |
| Evidence level | **E2** — 3 real observations submitted, 3/3 re-read as persisted |
| Offline test suite | 42 tests, no key, no socket, no cost |
| Host verified | `reinvent` **4.9.34**, run mode `sampling`, generator `Reinvent` (de novo LSTM) |
| Prior verified | `reinvent_pubchem.prior`, PubChem 2024-06-03, Zenodo 10.5281/zenodo.20701824 |
| NeoMundi SDK | `neomundi` 2.3.1 |
| Real execution | 🟢 2026-12-26 — 3 runs submitted and persisted, `measurement_version` 3.8.0, 0.09 CHF |

🟢 **E2: three real observations, submitted and read back.** Three real REINVENT runs on
2026-12-26, against the service-verification account with its guard passed first, **3/3
re-read as persisted** under `measurement_version` 3.8.0.

🔴 **Three, not 570.** One observation is one RUN. A proof that submitted one observation
per molecule would have billed 190× more and misdescribed what happened.

🔴 **And no SMILES went into a text field — in the proof as in the default.** The
applicability study concluded the text signals carry no chemical information about SMILES,
so an E2 run that flipped that flag to obtain richer-looking signals would have
contradicted the connector's own finding. These observations therefore carry provenance,
counts, validity, uniqueness and NLL statistics, and **no semantic signal**. That is the
shape of a molecular observation, not a defect of the run.

⚠ Separately, the 19-run campaign in `experiments/` was measured by the **local** engine —
a different series, and **not** part of this E2 proof. See [LIMITATIONS](LIMITATIONS.md) §2.

---

## Two things to understand before anything else

### One observation is one RUN, never one molecule

A single REINVENT invocation produces hundreds or thousands of SMILES in one forward pass.
They are not hundreds of independent interactions. Submitting them as such would
misdescribe the execution **and** multiply a metered cost by the batch size.

The observation is the run: its provenance, its size, its validity and uniqueness, its NLL
distribution, the hash of its output file.

### A SMILES is not conversational text, and the default says so

`O=C(CC1CSC(=S)N1Cc1ccc(Cl)c(Cl)c1)Nc1ccc(Cl)cc1` is a structured chemical notation.
Whether a text-embedding signal carries any chemical information about it is an **empirical
question**, and this connector refuses to assume the answer: by default no SMILES reaches
the API's `llm_response` field at all.

`treat_smiles_as_text=True` exists so that the question can be *tested* — and
[docs/APPLICABILITY.md](docs/APPLICABILITY.md) reports what the test found, including
where the answer is no.

---

## Five minutes, no key, no cost, no REINVENT

The example replays real REINVENT output committed in this repository. It needs neither
REINVENT, nor torch, nor a NeoMundi key:

```bash
cd integrations/reinvent4
python -m pip install -e .
python examples/01_five_minutes_no_key.py
```

It reads three real runs — two produced under the same seed, one under another — and
prints what the connector would hand over for each, plus the reproducibility comparison
between them.

## Against your own REINVENT runs

```python
from reinvent4_neomundi import ReinventRunRecorder, read_run

run = read_run(
    "sampling.csv",  # REINVENT's own output
    config_path="_sampling.json",  # what `json_out_config` wrote
    model_file="priors/reinvent.prior",  # for the model_id and hash_id
)
outcome = ReinventRunRecorder(submit=False).record(run)
print(outcome.prepared)
```

`config_path` and `model_file` are optional. Without them the molecules are still read; the
provenance fields are simply reported as absent, never filled in.

## Installing

```bash
pip install reinvent4-neomundi
```

For a source installation, use this command instead.

```bash
python -m pip install -e integrations/reinvent4
```

Neither `reinvent` nor `torch` is a dependency: the connector reads files, it does not run
models. Two optional extras:

```bash
python -m pip install -e "integrations/reinvent4[rdkit]"        # the reference checks
python -m pip install -e "integrations/reinvent4[provenance]"   # read a .prior's model_id
```

🔴 **RDKit is a reference, never a corrector.** When RDKit and REINVENT disagree about a
molecule's validity, **both answers are kept** and the disagreement is counted. Without
RDKit every reference field stays `None` — "not measured", never "zero".

## What it submits

| field | source |
| --- | --- |
| `model_name` | the prior's own uuid4 `model_id` |
| `metadata.reinvent_*` | run type, generator, seed, `seeded`, device, sampling strategy, temperature, requested count, output SHA-256, REINVENT version |
| | molecules returned, valid count, REINVENT's validity rate |
| | distinct canonical molecules, uniqueness rate, distinct Bemis-Murcko scaffolds, REINVENT/RDKit disagreements |
| | NLL count, mean, standard deviation, min, max |
| `response_length` | total characters of SMILES — **never the SMILES themselves**, by default |

Every rate that could not be computed is `None`. None of them is ever `0.0` standing in
for "unknown".

## What the capability study found, by running it

See the capability study
([docs/NATIVE_CAPABILITIES.md](docs/NATIVE_CAPABILITIES.md)):

🟢 **Reproducibility in the tested sample.** Six run pairs under a declared
seed: Jaccard 1.0, byte-identical output. And across 114 pairs with different or absent
seeds, covering 3 102 molecules, the overlap was **0.0000 every time** — not one
molecule drawn twice.

**Seed provenance.** In the earlier qualification with seed 42 supplied on the command line, the exported JSON also recorded a null seed. This is separate from the runs with seed 123 described above.

**A separate temperature test**

Runs A and B produced identical CSVs at temperatures of 0.5 and 2.0. In REINVENT 4.9.34 the code applies this setting only to Transformer models. This test covered one LSTM model and one seed. The result is expected and is separate from the seed report. [See the code](https://github.com/MolecularAI/REINVENT4/blob/0f075b349ed22015e0406350c6f426701bb0815d/reinvent/runmodes/setup_sampler.py#L34-L54)

## Cost

🔴 **Every submitted observation is a billed measurement.** `submit=False` is the default:
it opens no socket and bills nothing. One run is one observation, so a 10 000-molecule
sampling run costs one measurement, not ten thousand.

## Refusals

1. The run produced no molecules, so there is nothing to observe and nothing is submitted.
2. `reinvent_seeded` is true when the configuration records a seed (including zero).
   If the file, key or value is missing, both `reinvent_seed` and `reinvent_seeded` are null.
   Older clients must preserve null as unknown. These fields cannot confirm what ran.
3. RDKit is absent, so uniqueness, scaffolds and the reference check are reported as not
   measured, never as zero.
4. A SMILES is never placed in a text field unless `treat_smiles_as_text=True` was set
   deliberately, and the payload records that it was.
5. The measurement backend failed, so the failure is reported with its exception class and
   never its message — and the calling script is untouched.

## Safety and scope

The campaign and examples use a de novo prior with **no objective, no scoring function, no
optimisation toward any property and no target**. Nothing optimises toxicity and nothing
produces a route to any substance.

🔴 **No NeoMundi measurement is a chemical, biological, clinical or regulatory validation.**
Numerical reproducibility of a generation says nothing about whether a molecule is
synthesisable, stable, useful or safe. A Jaccard of 1.0 means two runs produced the same
strings.

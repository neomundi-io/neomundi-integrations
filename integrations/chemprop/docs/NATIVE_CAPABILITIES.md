# What Chemprop already does — established by running it

**Step 1 of the DevRel method.** Every claim below was produced by installing
`chemprop` **2.3.1** on NeoMundi's OVH shared runner on **2026-12-27** and
running a real training. Nothing here comes from its documentation.

⚠ **It was installed on OVH, not on the workstation, and that was a constraint.**
Chemprop resolves to **81 packages and 6.1 GB** — torch, rdkit, lightning,
descriptastorus among them. The workstation had 2.4 GB free.

🔴 **Scope, fixed before any code.** Documentary governance only: the conditions
under which a result was produced, and whether it can be reproduced. No
molecule is designed, generated, optimised or evaluated here, and **NeoMundi
claims no biological, chemical, therapeutic or clinical validation** of anything
Chemprop produces.

---

## 1. What it is

Chemprop is a **message-passing neural network for molecular property
prediction**, from the Chemprop consortium (MIT, Python ≥3.11 <3.15). Five CLI
modes: `train`, `predict`, `convert`, `fingerprint`, `hpopt`.

🟢 **MIT licence**, which matters for a connector: artefacts, schemas and
examples can be read, quoted and redistributed without restriction.

## 2. What a training run writes

```
run01/config.toml                                   40+ resolved parameters
run01/splits.json                                   exact train/val/test indices
run01/model_0/best.pt                               hyper_parameters, output_columns, state_dict
run01/model_0/checkpoints/best-epoch=4-val_loss=1.60.ckpt
run01/model_0/checkpoints/last.ckpt
run01/model_0/trainer_logs/version_0/metrics.csv    per-epoch metrics
run01/model_0/trainer_logs/version_0/hparams.yaml   6 hyperparameters only
run01/model_0/test_predictions.csv
```

## 3. 🟢 Two things Chemprop does better than most of this field

### 3.1 The configuration is resolved and complete

`config.toml` records **every** parameter as actually used, not only those the
user passed — 40+ of them, defaults included:

```toml
task-type = regression
epochs = 5
split = RANDOM
split-sizes = [0.6, 0.2, 0.2]
pytorch-seed = 42
data-seed = 0
aggregation = norm
init-lr = 0.0001
…
```

🟢 **And it records BOTH seeds.** `pytorch-seed` governs weight initialisation,
`data-seed` governs the split. Recording one and not the other is the common
failure; Chemprop records both.

### 3.2 The split is indices, not proportions

```json
[{"train": [11, 4, 10, 2, 8, 1, 7], "val": [9, 3], "test": [0, 5, 6]}]
```

Not `{"train": 0.6}` — the **actual row indices**. Someone re-running the
experiment can reconstruct the exact partition instead of hoping the same seed
produces it. That is genuine reproducibility, and it is rare.

## 4. 🔴 And the two absences that annul it

Searched for `version`, `chemprop`, `sha`, `hash`, `md5`, `commit` across
**every** text artefact — `config.toml`, `splits.json`, `hparams.yaml`,
`metrics.csv` — then inspected the root keys of `best.pt`
(`hyper_parameters`, `output_columns`, `state_dict`). Zero matches.

### 4.1 The Chemprop version is recorded nowhere

Not in the configuration, not in the logs, **not in the shipped model**. A
configuration replayed under a different version can produce a different model,
and no artefact lets anyone notice.

### 4.2 The data is named by a relative path, with no fingerprint

```toml
data-path = ["tiny.csv"]
```

That is the whole reference. Two runs with byte-identical configurations may
have trained on different files.

### 4.3 ⚠ And the two combine with §3.2, which is the real problem

The exact indices of `splits.json` only mean something **against the same row
order of the same file** — which is precisely what §4.2 leaves unpinned. The
partition is recorded with precision against a reference that is not.

🔴 **So a Chemprop run is scrupulously documented and not reproducible**, and
the gap between those two statements is what this connector measures.

## 5. ⚠ Two traps in the artefact formats

### 5.1 `config.toml` is not valid TOML

Chemprop writes bare words unquoted:

```toml
task-type = regression      # not "regression"
accelerator = auto
aggregation = norm
```

`tomllib.loads` raises on this. A reader must repair the right-hand sides
before parsing, or lose the file entirely.

### 5.2 `metrics.csv` has two rows per epoch

Lightning writes validation metrics and training loss on **separate lines**,
each blank in the other's columns:

```csv
epoch,step,train_loss_epoch,val/mse,val_loss
4,4,,1.6004363298416138,1.6004363298416138
4,4,0.9856098294258118,,
```

Taking the last row returns a record whose `val_loss` is empty. The last
non-blank value of each column has to be read instead.

## 6. What Chemprop does NOT do, and does not claim to

- **No provenance ledger.** Files in a directory, editable and unsigned.
- **No cross-run comparison.** Each `--save-dir` is independent.
- **No record of the environment** — no torch version, no CUDA, no platform.
- **No statement about whether two runs are comparable.**

## 7. Reproducing

```bash
ssh neomundi-ci-shared
pip install "chemprop==2.3.1"
chemprop train --data-path tiny.csv --task-type regression \
  --epochs 5 --warmup-epochs 1 --save-dir run01 --pytorch-seed 42
```

⚠ `--epochs 2` is refused: Chemprop requires more epochs than warmup epochs, and
`--warmup-epochs` defaults to 2. The first run of this study hit exactly that.

| claim | how |
| --- | --- |
| §2 artefact layout | `tests/fixtures/run01/`, a real run |
| §3 config and splits | `tests/test_read.py::TestWhatChempropRecordsWell` |
| §4 the two absences | `tests/test_read.py::TestTheTwoGapsThatAnnulIt` |
| §5.1 invalid TOML | `tests/test_read.py::TestRobustness::test_the_unquoted_toml_chemprop_writes_is_read` |
| §5.2 two rows per epoch | `tests/test_read.py::TestMetrics::test_the_two_rows_per_epoch_trap_is_handled` |

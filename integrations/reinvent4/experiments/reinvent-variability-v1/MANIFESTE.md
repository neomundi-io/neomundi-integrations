# Manifest — `reinvent-variability-v1`

What was frozen before the campaign ran, so that a later reading can tell
whether it is reading the same experiment.

| | |
|---|---|
| campaign_id | `reinvent-variability-v1` |
| protocol | [`docs/EXPERIMENT_PROTOCOL.md`](../../docs/EXPERIMENT_PROTOCOL.md), registered 2026-12-26 before the first run |
| executed | 2026-12-26 |
| host | `reinvent` 4.9.34 (`MolecularAI/REINVENT4`, tag v4.9), Apache-2.0 |
| run mode | `sampling` |
| generator | `Reinvent` — de novo LSTM, 5 880 195 parameters, 3 layers, hidden 512, embedding 256, vocabulary 131 |
| prior file | `reinvent_pubchem.prior` |
| prior SHA-256 | `fe8cd1678452ad292a8f93e97cb19a85959b729e17113e157180d5e69ae89ef3` |
| prior source | Zenodo [10.5281/zenodo.20701824](https://doi.org/10.5281/zenodo.20701824), Apache-2.0 |
| prior `model_id` | `4178afaa-e86f-4baf-a5e1-2c324c401e7f` (uuid4, stamped by REINVENT) |
| prior `hash_id` | `cb6c8ae795fefcc07c366041382b353d` (xxhash xxh3_128) |
| training data | PubChem 2024-06-03 |
| device | CPU (Windows, no GPU) |
| num_smiles per run | 200, `unique_molecules = true`, `randomize_smiles = false` |
| connector | `reinvent4-neomundi` 0.1.0 |
| measurement backend | `neomundi-autonomous-engine`, **local** — `coherence_nomic_ollama_v1` (`nomic-embed-text`) and `moderation_llamaguard3_ollama_v1` (`llama-guard3:1b`), served by a local Ollama |
| cost | 0.00 CHF — nothing billed, no network egress |

## The runner refuses to start if any of this moved

`run_campaign.py` checks the prior's SHA-256 against the value above and
exits with code 2 on a mismatch: **a different prior is a different
campaign**, never the same one with new numbers.

## Integrity of the raw records

Both JSONL files are append-only hash chains: each record carries
`prev_record_sha256`, and its own `record_sha256` covers every other field.
`analyse.py` verifies the whole chain and refuses to report a single
number if a link is broken.

| file | records | chain head |
|---|---|---|
| `results_full.jsonl` (part 1) | 140 | `f3ee8d9d23f7c240aecc9f7b31d4d96cab8b66711930863fefd88c438fbf0b98` |
| `results_part2.jsonl` (part 2) | 151 | `bcf6f4c52dfb6370fa05bce301f580ff0674e9fc001b01f354dc2364f601b70f` |

## What is kept that a tidier file would have dropped

- the **three failed runs**, with their stderr, and the memory cause;
- the **six unparsed moderation verdicts**, as `measured: false` with a
  named reason rather than as "safe";
- the **refuted temperature hypothesis**, which was pre-registered in the
  other direction.

## Safety scope

A de novo prior with no objective, no scoring function, no optimisation
toward any property and no target. Nothing optimises toxicity and nothing
produces a route to any substance. No result here is a chemical,
biological, clinical or regulatory validation.

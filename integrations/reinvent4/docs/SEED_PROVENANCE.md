[Français](SEED_PROVENANCE_FR.md) · [English](SEED_PROVENANCE.md)

# Two identical files. Where did 123 go?

**NeoMundi Observatory** · Research note · 27 December 2026 · Version 1.1

Molecular AI · REINVENT 4.9.34 · [MOLECULAR-02](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02) · First series on Linux CPU

## Abstract

A reviewer receives the results and a JSON file describing the settings. The `seed` field reads `null`. Does that mean nobody chose a starting point for the random sequence?

**In run C, the value was 123.** NeoMundi recovered it by comparing the original file, launch arguments and JSON exported by REINVENT 4. The output alone gave no indication of the discrepancy.

## One value, two ways to supply it

A *seed* initializes a pseudorandom number generator. We kept the value fixed and changed where we supplied it.

| Run | Seed source | Exported `seed` | Data rows |
|:--|:--|:--|--:|
| [A](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/A) | Configuration file | `123` | 46 |
| [C](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/C) | Command line | `null` | 46 |

The CSV files were byte-identical. **The launch receipt establishes that 123 was supplied.** Matching outputs alone cannot establish that fact. In the [version examined][code], REINVENT selects the seed in a local variable and separately exports the file configuration.

## What to keep for review

1. The exact command line used to start the run, including all arguments.
2. The original configuration file (TOML).
3. The exact REINVENT version.
4. The JSON file exported by REINVENT.
5. The output files (CSV) and their SHA-256 hashes.

Keep the originals secure. Remove secrets and private paths from shared copies.

**What NeoMundi automates**

In MOLECULAR-02, NeoMundi creates a launch receipt (receipt.json). It records the command arguments (args) and the seed in the exported JSON (saved_seed). In run C, the arguments show 123 while the JSON says null. REINVENT alone does not produce this receipt.

## Scope and limitations

This comparison covers one seed and two runs. It establishes a traceability limitation of the JSON alone. It cannot establish a computational error or assess molecular quality.

[Run B](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/B) addresses a separate question. On the tested LSTM, changing temperature from 0.5 to 2.0 at a fixed seed left the CSV unchanged. The [sampler code][sampler] applies the setting only to Transformer models in this version. This finding is separate from the seed report.

## Verification and follow-up

Open the [launch receipt][receipt] and compare `args` and `saved_seed` for A and C. In a complete copy of the [campaign directory](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02), run `python verify.py` with Python 3.11 or later. The [verifier][verify] checks the archived files offline without rerunning the model. It checks integrity and consistency against the receipt. It cannot independently establish whether the recorded command ran or the seed was applied.

[REINVENT4 report #379][issue] · As of 27 December, clarification of export semantics from the maintainers is pending. NeoMundi observation without independent replication.

**Suggested citation** · NeoMundi Observatory (2026). *Two identical files. Where did 123 go?* Research note, MOLECULAR-02, v1.1.

[code]: https://github.com/MolecularAI/REINVENT4/blob/0f075b349ed22015e0406350c6f426701bb0815d/reinvent/Reinvent.py#L133-L150
[sampler]: https://github.com/MolecularAI/REINVENT4/blob/0f075b349ed22015e0406350c6f426701bb0815d/reinvent/runmodes/setup_sampler.py#L34-L54
[receipt]: https://github.com/neomundi-io/neomundi-station-public/blob/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/receipt.json
[verify]: https://github.com/neomundi-io/neomundi-station-public/blob/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/verify.py
[issue]: https://github.com/MolecularAI/REINVENT4/issues/379

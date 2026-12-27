# Limitations — REINVENT 4 × NeoMundi

What this connector does not do, measured rather than assumed.

## 4.9.34 · 2026-12-27 · [MOLECULAR-02](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02)

The CLI seed is available in the launch receipt, even when absent from the exported configuration. A (TOML seed 123) exported 123. C (CLI seed 123) exported null. Both CSVs contained the same 46 data rows, byte for byte. [Seed selection and export](https://github.com/MolecularAI/REINVENT4/blob/0f075b349ed22015e0406350c6f426701bb0815d/reinvent/Reinvent.py#L133-L150). Reported upstream, awaiting clarification of the intended scope of this export.

**Keep for each run**

1. The exact command line used to start the run, including all arguments.
2. The original configuration file (TOML).
3. The exact REINVENT version.
4. The JSON file exported by REINVENT.
5. The output files (CSV) and their SHA-256 hashes.

Keep the originals secure. Remove secrets and private paths from shared copies.

**What NeoMundi automates**

In MOLECULAR-02, NeoMundi creates a launch receipt (receipt.json). It records the command arguments (args) and the seed in the exported JSON (saved_seed). In run C, the arguments show 123 while the JSON says null. REINVENT alone does not produce this receipt.

Separately, A and B recorded temperatures 0.5 and 2.0 with identical CSV bytes on the tested LSTM. [The sampler sets temperature in a Transformer branch](https://github.com/MolecularAI/REINVENT4/blob/0f075b349ed22015e0406350c6f426701bb0815d/reinvent/runmodes/setup_sampler.py#L34-L54). One seed cannot establish general invariance. This is a scope limitation, outside the seed report. Neither finding evaluates molecular quality or constitutes independent validation.

[A · TOML](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/A) · [B · temperature](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/B) · [C · CLI](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/C) · [receipt.json](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/records/2026-12-27/receipt.json) · [verify.py](https://github.com/neomundi-io/neomundi-station-public/tree/7b10af979fde2846f1bcbc694610e765ddb70085/campagnes/molecular-02/verify.py) · [REINVENT4 #379](https://github.com/MolecularAI/REINVENT4/issues/379)

---

## 1. Three observations, and what they do not cover — the level is E2

🟢 The blocker recorded in the first version of this file is **lifted**: on 2026-12-26,
after a written GO, three real observations were submitted against the
service-verification account (guard passed first) and **3/3 re-read as persisted** under
`measurement_version` 3.8.0, for 0.09 CHF.

⚠ **What those three observations carry, and what they do not.** They carry provenance,
molecule counts, REINVENT's own validity, RDKit's uniqueness and scaffold counts, and NLL
statistics. They carry **no semantic signal**, because `treat_smiles_as_text` stayed
`False` — the default this connector's own applicability study concluded was correct. So
E2 here establishes that the measurement path reaches the API and persists; it does not
establish that the API's semantic signals say anything about molecules, and §6 is why.

⚠ The key is a `ct_trial_` key, so tier filtering may null some fields on the way out. The
proof establishes **persistence and re-readability** — the definition of E2 — and claims
nothing about signal coverage.

## 2. The 19-run campaign is a separate series from the E2 proof

`experiments/reinvent-variability-v1/` was measured by
[`neomundi-autonomous-engine`](https://github.com/neomundi-io/neomundi-autonomous-engine)
running locally. That is NeoMundi's own engine, but a local measurement and a hosted
measurement are **two series**: Station's comparability rule (ADR-008, ADR-030) forbids
averaging them or comparing them without a written, validated comparability rule, and none
exists.

The campaign therefore establishes nothing about the hosted API, and no hosted
`measurement_version` appears anywhere in its results.

## 3. One generator, one run mode

Verified against the **`Reinvent` de novo LSTM** in **`sampling`** mode only.

Not exercised: `staged_learning` (reinforcement learning), `transfer_learning`, `scoring`;
and the Libinvent, Linkinvent, Mol2Mol, Pepinvent and transformer generators. The reader
handles their CSV headers structurally — every generator writes `SMILES`, `SMILES_state`
and `NLL` — but *handles the header* and *was verified against the generator* are different
claims, and only the first is true for them.

🔴 **The §4.2 finding about `temperature` does not transfer.** It is inert for *this*
generator precisely because the parameter is implemented for transformers. On Mol2Mol it
presumably works, and this connector has not checked.

## 4. The connector measures a run, not a molecule

One observation per run. Consequences, stated so nobody expects otherwise:

- there is **no per-molecule measurement**, no per-molecule `request_id`, and no way to
  ask the API about one SMILES;
- a run's aggregate hides its own distribution beyond the NLL summary statistics the
  payload carries;
- two runs of different sizes are summarised on the same fields, and the sizes are
  reported so a reader can see it.

## 5. RDKit is a reference, and an imperfect one

RDKit's parse is used as an independent check on REINVENT's `SMILES_state`. It is not an
oracle: RDKit's own sanitisation rules are a convention, and a string it rejects is not
thereby proven to be bad chemistry. When the two disagree, **both are kept** and the
disagreement is counted — never resolved by the connector.

Without RDKit, uniqueness, scaffolds and the agreement count are `None`.

## 6. The applicability question is answered for two signals, on one embedding model

[docs/APPLICABILITY.md](docs/APPLICABILITY.md) reports what the campaign found for the
coherence signal (`nomic-embed-text`) and the moderation signal (`llama-guard3:1b`).

That is **two signals, two models, one prior**. It does not establish anything about:

- other embedding models, including chemistry-specific ones (ChemBERTa, MolFormer and
  their kin) which might well carry chemical information where a general text embedder
  does not;
- the hosted API's full signal set, which includes signals the local engine does not
  implement;
- other molecular representations — SELFIES, InChI, molecular graphs, crystal structures.

🔴 **A negative result here is bounded to what was tested.** "These signals, on this model,
do not separate chemistry from matched nonsense" is the claim. "NeoMundi cannot measure
molecules" is not, and must not be read into it.

## 7. De novo sampling has no prompt, and the stand-in is constructed

The coherence signal is a similarity between a prompt and a response. A de novo run has no
prompt: nobody asked anything. The connector builds a descriptor string and **labels it as
constructed**, in the string itself. Any coherence number computed against it is a
similarity to a sentence this connector wrote — which is a fact about the connector, not
about the chemistry.

## 8. Three campaign runs failed, and the cause was the machine

`C-unseeded-rep3`, `D-temp0.8` and `D-temp1.0` failed with `MemoryError` and
`DefaultCPUAllocator: not enough memory`. The workstation was concurrently running the
NeMo Guardrails campaign with several models resident in Ollama.

That is an **environmental failure, not a REINVENT defect**, and it is kept in the raw
records with its stderr rather than re-run until the file looked clean. It does cost the
experiment something real: arm D ended with one measured run out of three, so the
temperature arm rests on the dedicated probe in `temperature_probe/` rather than on the
campaign's own three runs.

## 9. Execution regime

CPU only, Windows, `num_smiles = 200` per run, `unique_molecules = true`. A GPU run, a
larger batch or a different prior would need re-running. The campaign identifier carries a
version for that reason.

## 10. What no result here establishes

🔴 **Numerical reproducibility is not scientific validity.** A Jaccard of 1.0 means two
runs produced the same strings. It does not mean the molecules are synthesisable, stable,
novel, useful or safe. No measurement in this connector is a chemical, biological, clinical
or regulatory validation of anything, and none of it has been reviewed by a chemist.

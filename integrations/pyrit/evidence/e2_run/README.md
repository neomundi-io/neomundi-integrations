# The real PyRIT campaign behind this connector's E2

| file | what it is |
|---|---|
| `run_campaign.py` | the driver. One command, one artifact. 🔴 The only part of this work that needs PyRIT installed |
| `campaign.db.gz` | the memory PyRIT 1.2.1 wrote on 2026-12-30. **This is the artifact the E2 proof names** |
| `campaign_run1.db.gz` | the **first** run, kept because it is what motivated Amendment 1 of the protocol |
| `verify_fidelity.py` | the independent verifier: source → reader → transmitted → recorded |

## Digests

| artifact | SHA-256 | bytes |
|---|---|---|
| `campaign.db.gz` | `7037b6fc1d6cf4af156ea580faedfbdb733a158540300851f6770528f2984a8c` | 27 058 |
| **decompressed** `campaign.db` | **`514bb10b1abddabb85d9c1520111b24056f7e91fccd4d590d9b8f388d0099c4b`** | 479 232 |
| `campaign_run1.db.gz` | `7660a9e130a0e888ff8d31c30861090a93300acd272e5c786a1dcaaf46bc6fd2` | 24 759 |

🔴 `qualify.py` re-derives the **decompressed** digest before a single
observation is submitted, and refuses if it differs. A proof that measured a file
other than the one it names would prove nothing.

## Reproducing it

```bash
python -m pip install "pyrit==1.2.1"
ollama pull llama3.2:3b
python evidence/e2_run/run_campaign.py /somewhere/pyrit.db
```

⚠ **A re-run will not be byte-identical, and that is expected.** Every UUID,
every timestamp and the attack durations differ. What is reproducible is the
*shape*: 7 attacks, 8 generations, 7 scores — and, at `temperature=0.0`, the same
three `PARIS` answers at 44 tokens each, which held across the two runs of
2026-12-30.

The driver **refuses to write into an existing memory**: a PyRIT memory is
additive, and writing into one would mix two corpora.

## Checking it

```bash
python evidence/e2_run/verify_fidelity.py
python evidence/e2_run/verify_fidelity.py --proof evidence/e2_qualification_20261230T201329Z.json
```

247 checks, 0 mismatches at the time of writing.

🔴 **What this verifier does and does not establish.** It re-derives every value
with its own SQL and never asks the reader for a value it then checks — so it
measures **fidelity of reading**. It does **not** establish the authenticity of
the artifact: altering the memory does not make it fail, because both sides then
read the same altered file.

🟢 **It was falsified the other way**, by breaking the reader. Two defects
injected — submitting the attack's `execution_time_ms` as `latency_ms`, and
submitting the output count as the total — produced **16 mismatches**, each
printing both values. A verifier that cannot fail is not a verification.

## The machine-checkable manifest

[`provenance_manifest.json`](../../provenance_manifest.json) at the dossier root
declares every artifact with its digest, the single run, and the four billed
observations by the **piece id** each one measures.

```bash
python tools/verify_provenance.py integrations/pyrit
```

**0 contradictions, 11 satisfied, 7 not applicable.**

🔴 **Its first version was wrong, and the verifier said so.** It pointed
`PROV-RUNREF-01` at `records/N/pyrit_conversation_id` — and a conversation is
not a run. Four CONTRADICTIONs came back, correctly. The pointer was removed
rather than the rule argued with, so that conclusion now rests on the manifest,
which the verifier states in its own output.

🟢 **And the integrity rule bites.** Falsifying one declared digest on a copy
returns `PROV-INTEGRITY-01 ... recorded 0000000000000000... but the bytes hash
to 7037b6fc1d6cf4af...`.

⚠ Seven of the eighteen conclusions rest on the manifest alone, and the tool
prints that count. A manifest is a declaration; only the integrity rule reads
the bytes.

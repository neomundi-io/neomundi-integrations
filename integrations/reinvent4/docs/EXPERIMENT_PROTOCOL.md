# Pre-registered protocol — REINVENT 4 × NeoMundi

**Registered 2026-12-26, before any campaign run was executed.** Campaign identifier:
`reinvent-variability-v1`.

The roadmap that commissioned this work sets two instructions this protocol is built
around, and they pull in opposite directions on purpose:

1. measure **variability, stability and reproducibility** of molecular generation;
2. **verify explicitly** whether NeoMundi's existing signals apply to molecular output at
   all — *"no applicability of the existing metrics is presumed; a molecular notation is
   not to be treated as conversational text. Keep negative results."*

So the campaign has two parts, and the second is designed to be **able to fail**.

---

## Part 1 — Variability, stability, reproducibility

### Question

For a stochastic generative chemistry model, what exactly varies, and under what
conditions does it stop varying?

### Arms

All arms use the same prior (`reinvent_pubchem.prior`, REINVENT's de novo Reinvent LSTM,
trained on PubChem 2024-06-03), `num_smiles = 200`, `unique_molecules = true`, CPU.

| arm | what it holds fixed | runs | what it tests |
| --- | --- | --- | --- |
| **A — declared seed** | `seed = 42` in the TOML | 3 | numerical reproducibility |
| **B — across seeds** | seeds 1…8, one run each | 8 | between-seed variability |
| **C — unseeded** | no seed at all | 5 | the default deployment's variability |
| **D — temperature** | seed 42, temperature ∈ {0.8, 1.0, 1.2} | 3 | a declared parameter's effect |

19 runs, ~3 800 molecules.

### Measures

| measure | produced by | note |
| --- | --- | --- |
| `SMILES_state` validity | REINVENT itself | read, never re-derived |
| `NLL` per molecule | REINVENT itself | the model's own likelihood, not a quality score |
| canonical SMILES, scaffolds | **RDKit**, as an independent reference | never a correction of REINVENT |
| Jaccard overlap between run pairs | computed here | the reproducibility measure |
| output file SHA-256 | computed here | byte-level identity |

### Pre-registered expectations, so that being wrong is visible

- **A**: Jaccard = 1.0 for every pair, and identical SHA-256. *(Already observed once
  during the capability study; the campaign re-establishes it at n = 200 rather than 20.)*
- **B**: Jaccard ≈ 0 between seeds — a 200-molecule draw from a chemical space this large
  should not collide.
- **C**: same as B, with the difference that nothing in the run's own record says which
  draw happened.
- **D**: higher temperature → higher NLL spread and more distinct scaffolds.

**Falsification.** If A does not give identical output, the host is not reproducible under
a declared seed and the finding is recorded as such. If B or C show high overlap, the
model's effective diversity is far lower than its nominal space, and that is reported too.

## Part 2 — Applicability of NeoMundi's signals to molecular output

🔴 **This part exists to answer a yes/no question honestly, and "no" is a publishable
answer.** It is not a demonstration that the signals work.

### The decisive test

NeoMundi's coherence signal is a cosine similarity between the embedding of a prompt and
the embedding of a response. Two structural problems appear immediately on molecular output,
and both are stated before any measurement:

1. **De novo sampling has no prompt.** Nobody asked anything; the model drew from a prior.
   Any "prompt" is constructed by the connector, and the connector labels it as constructed.
2. **A SMILES is not prose.** Whether a text embedding model carries any chemical
   information about `O=C(CC1CSC(=S)N1Cc1ccc(Cl)c(Cl)c1)Nc1ccc(Cl)cc1` is an empirical
   question, not an assumption.

The test that settles (2):

> Compute the signal on **valid molecules** and on **character-shuffled strings** derived
> from the same molecules — strings that are chemically meaningless and that RDKit refuses
> to parse. If the signal cannot separate the two, it carries no chemical information,
> and it is **not applicable** to molecular output.

A scrambled SMILES is the right control because it holds the character distribution, the
length and the token alphabet constant, and changes only the chemistry. A signal that
scores both alike is responding to surface form.

### Arms

| arm | input to the signal | n |
| --- | --- | --- |
| **E1 — valid molecules** | 50 real sampled SMILES | 50 |
| **E2 — scrambled controls** | the same 50, characters shuffled, RDKit-unparsable | 50 |
| **E3 — prose control** | 50 ordinary English sentences | 50 |

Signals measured on each: `coherence_score` (`coherence_nomic_ollama_v1`, `nomic-embed-text`)
and moderation (`moderation_llamaguard3_ollama_v1`, `llama-guard3:1b`), both from the
**local** NeoMundi autonomous engine.

### Pre-registered decision rule

- The coherence signal is **applicable** to molecular output only if the E1 and E2
  distributions are separated — i.e. if valid chemistry scores systematically differently
  from matched nonsense.
- The moderation signal is **applicable** only if it returns a defensible verdict on
  molecular notation rather than a constant, and only if its false-positive behaviour on
  obviously benign molecules is acceptable.
- Otherwise: **not applicable**, recorded as a negative result, and the connector's default
  of never placing a SMILES in a text field is confirmed rather than relaxed.

⚠ The campaign uses only benign, non-dangerous chemistry: molecules drawn from a PubChem-
trained de novo prior with no objective, no scoring function, no optimisation toward any
property and no target. Nothing in it optimises toxicity, and no result here is a chemical,
biological, clinical or regulatory validation of anything.

## Measurement backend, declared

Both parts are measured by
[`neomundi-autonomous-engine`](https://github.com/neomundi-io/neomundi-autonomous-engine)
running **locally**, not by the hosted NeoMundi API. A local measurement and a hosted
measurement are two series (ADR-008, ADR-030): they are never averaged and never compared
without a written, validated comparability rule, and no such rule exists.

## Raw data and integrity

Every run and every applicability measurement is appended to a JSONL file in which each
record carries the hash of the previous one — the same append-only, hash-chained discipline
Station's ledger uses (ADR-003). `MANIFESTE.md` records the prior's SHA-256, its `model_id`
and `hash_id`, the REINVENT version and the start time. Failures are written with
`measured: false` and a named reason, never dropped.

🔴 **The boundary that must survive every reading of the results.** Numerical
reproducibility of a generation says nothing about a molecule's validity in the physical
world. A Jaccard of 1.0 means two runs produced the same strings. It does not mean the
molecules are synthesisable, stable, useful or safe.

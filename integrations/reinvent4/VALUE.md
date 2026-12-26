# What this pairing adds — REINVENT 4 × NeoMundi

Honest form first: **REINVENT 4 does its own job well.** It is exactly reproducible when
told to be, it ships genuinely good model provenance, and it checks its own molecules.
This document is about the two things it does not do, and one of them was found by running
it rather than by reading about it.

---

## 1. What REINVENT 4 keeps, entirely

Everything. This connector reads files; it never runs REINVENT and never imports it:

- the generators, the run modes, the priors, the scoring functions, the diversity filters;
- `SMILES_state`, its own validity verdict, read as given and never overwritten;
- `NLL`, its own likelihood;
- `unique_molecules` deduplication and canonicalisation;
- TensorBoard logging, and the resolved-configuration JSON.

## 2. What REINVENT 4 already does, that nobody should rebuild

Said explicitly, because a connector that overstated the gap would be worth less than one
that named it:

🟢 **Reproducibility.** Declare `seed = 42` in the TOML and two runs are byte-identical.
Measured here at n = 200: six pairs, Jaccard 1.0, 6/6 identical SHA-256.

🟢 **Diversity.** Across 114 run pairs with different or absent seeds, covering the
3 102 molecules of the 16 measured runs, the canonical-SMILES overlap was **0.0000 in
every pair**. Not one molecule drawn twice.

🟢 **Model provenance.** A `.prior` carries a uuid4 `model_id`, an xxhash `hash_id`, its
training data source and a creation date. That is better than most released models offer.

## 3. What NeoMundi adds

### 3.1 The declared-versus-effective check — the finding that justifies the connector

Two parameters, declared in the configuration, faithfully echoed into the artefact a
scientist would cite as the record of their run, and **inert**:

| what the record says | what happened |
| --- | --- |
| `"temperature": 0.5` vs `"temperature": 2.0`, same seed | byte-identical molecules |
| `"sample_strategy": "multinomial"` | the code sets it to `None` for this generator |

And the mirror case:

| what the record says | what happened |
| --- | --- |
| `"seed": null` | the run was seeded with `-s 42` and is byte-identical across repeats |

🔴 **So the run's own provenance record is wrong in both directions**: it claims a
parameter that did not act, and denies a reproducibility that holds.

Neither is visible from inside a single run. Both are caught the moment something
**external** compares what was declared against what was produced — which is the entire
proposition. It is Station's rule 11 arriving in computational chemistry: *record the
parameters sent **and** the parameters actually accepted;* a provenance field whose value
is known in advance is worse than an absent one, because it is trusted.

⚠ And the connector's discipline matters here as much as its reading. It reports
`seed: None` — the record — rather than inferring 42 from matching output. A connector that
"helpfully" filled the field would have destroyed the finding.

### 3.2 A durable, hash-chained record across runs

REINVENT writes a CSV and a JSON into a working directory. Nothing is chained, nothing is
signed, nothing links run 3 to run 17, and nothing resists later editing.

A measurement record is append-only and re-readable by `request_id`. The campaign's own raw
file is hash-chained for the same reason, and `analyse.py` refuses to report a single
number before verifying the chain.

### 3.3 Cross-run comparison as a first-class object

"Did these two runs produce the same molecules?" is a question REINVENT does not ask —
each invocation is independent. Jaccard over canonical sets, byte-identity of outputs, NLL
distributions across arms: these exist only above the framework.

### 3.4 One observation per run, so the cost is sane

A 10 000-molecule sampling run is one execution and therefore **one** billed measurement,
not ten thousand. That is both honest about what happened and the only affordable shape.

## 4. What it does NOT add, said plainly

🔴 **It does not make NeoMundi's text signals work on molecules.** The campaign tested
that explicitly and [docs/APPLICABILITY.md](docs/APPLICABILITY.md) reports what it found,
negative parts included. The connector's default — never placing a SMILES in a text field —
is the conclusion of that test, not a precaution taken before it.

🔴 **It does not validate chemistry.** No measurement here says a molecule is
synthesisable, stable, novel, useful or safe. Numerical reproducibility is not scientific
validity, and the two are never allowed to stand in for one another in this directory.

🔴 **It does not replace GuacaMol, MOSES or RDKit.** Those are domain benchmarks and
toolkits for *molecular quality*. This measures *executions*.

🔴 **It is not a generator, a scorer, or a diversity filter.** It reads.

## 5. Complements, not replaces

| | |
| --- | --- |
| REINVENT's own `SMILES_state`, `NLL`, `unique_molecules` | kept, and this connector's input |
| RDKit | used **as a reference**, never as a corrector of REINVENT |
| GuacaMol / MOSES | molecular-quality benchmarks; a different object from execution measurement |
| TensorBoard, MLflow | run tracking; measurement attaches beside them |
| Maize (AstraZeneca's workflow orchestrator) | orchestration; each orchestrated step is still a run to record |

## 6. Who this is for, concretely

- **A computational chemist** who needs an experiment to be reproducible by someone else a
  year later, and who would otherwise cite a configuration file that misstates two of its
  own parameters.
- **A research-software team** that wants to know whether a prior swap or a library upgrade
  changed what their pipeline generates — a cross-run question the framework does not pose.
- **An audit or a regulatory dossier** that needs *which execution produced which
  molecules*, with an integrity property, rather than a CSV in a directory.

## 7. The arithmetic, as a method rather than a promise

- *What does a wrong provenance field cost?* Count the hours a reproduction attempt takes
  when the recorded configuration cannot reproduce the result — then note that the campaign
  found two such fields in a single afternoon, in a well-maintained, widely used framework.
- *What does the record cost?* One billed observation per run.

🔴 **No figure is supplied for someone else's laboratory.** The measured inputs for the
first line are in `experiments/reinvent-variability-v1/`, on one prior, one generator and
19 runs — and nothing beyond them.

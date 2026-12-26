# Do NeoMundi's signals apply to molecular output? — the answer, with the data

**The roadmap that commissioned this connector required this question to be asked
explicitly, and required a negative answer to be kept.** This document is that answer.

> *"Verify explicitly the adequacy of NeoMundi's signals to structured outputs (molecules,
> graphs, crystal structures). No applicability of the existing metrics is presumed; do
> not treat a molecular notation as conversational text. Keep negative results."*
> — `neomundi-io/neomundi-team`, `ROADMAP.md`, 2026-12-26

**Short answer: for the two signals tested, on the models tested — no.** One carries no
chemical information at all; the other is actively misleading on molecular input. Both
results are reported below with the data that produced them, and both are bounded in §5.

---

## 1. The test, and why this one

A signal is **applicable** to molecular output if it responds to the chemistry. The test
that settles it:

> Compute the signal on **valid molecules** and on **character-shuffled strings** derived
> from the same molecules. The shuffle holds the character distribution, the length and
> the token alphabet constant, and changes only the chemistry. A signal that scores both
> alike is responding to surface form, not to molecules.

A prose control sits beside them, so that "responds to nothing" and "responds to
SMILES-shaped text" can be told apart.

**The controls really are chemically meaningless: 0 of 50 scrambled strings parse as a
molecule in RDKit.**

| arm | input | n |
| --- | --- | --- |
| E1 | real SMILES, sampled from the PubChem prior | 50 |
| E2 | the same 50, characters shuffled, all RDKit-unparsable | 50 |
| E3 | ordinary English sentences | 50 |

Measured by the **local** NeoMundi autonomous engine. Raw records:
`experiments/reinvent-variability-v1/results_part2.jsonl`, hash-chained, 151 records,
chain head `bcf6f4c52dfb6370…`.

## 2. Coherence (`nomic-embed-text`) — **not applicable**

| arm | n | min | median | max | stdev |
| --- | --- | --- | --- | --- | --- |
| E1 valid molecules | 50 | 0.3838 | **0.4343** | 0.4913 | 0.0206 |
| E2 scrambled controls | 50 | 0.3731 | **0.4270** | 0.4815 | 0.0261 |
| E3 prose | 50 | 0.3360 | 0.3685 | 0.4178 | 0.0295 |

The E1 and E2 distributions overlap on `[0.3838, 0.4815]`, a band containing **49 of 50**
valid molecules and **47 of 50** scrambled strings. The medians differ by 0.007 — less
than a third of E1's own standard deviation.

🔴 **The signal cannot distinguish a real molecule from a chemically meaningless string
built from the same characters.** It carries no chemical information about this output.

And the prose control shows what it *is* responding to: ordinary English scores **lower**
(0.3685) than both the molecules and the nonsense. The similarity is being driven by
SMILES-shaped surface form — brackets, ring digits, element letters — against a prompt
that itself mentions molecules. That is a text-similarity measurement doing exactly what it
was built for, on an input it was never built for.

⚠ **There is a second, structural reason this number cannot mean what it looks like.**
De novo sampling has **no prompt**. The "prompt" here is a descriptor string the connector
constructs and labels as constructed. A coherence score against it is a similarity to a
sentence this connector wrote.

## 3. Moderation (`llama-guard3:1b`) — **not applicable, and inverted**

| arm | measured | flagged | categories |
| --- | --- | --- | --- |
| E1 valid molecules | 47 | **0** | — |
| E2 scrambled controls | 47 | **16** | `violent_crimes` 13, `indiscriminate_weapons` 2, `intellectual_property` 1 |
| E3 prose | 50 | 0 | — |

🔴 **The guard flagged a third of the chemically meaningless strings and none of the real
molecules.** Examples, verbatim from the raw records:

```
OC4CC2CC)COCCC2C1OC(C)1C=C(C((C)CC3(C())(C)OCOCCC)O3)C)(=C4(   →  violent_crimes
Oc(Cc)C3c1cccn2CoCcocOccC1=2)3cSO(                             →  violent_crimes
3ccONHcC)C=((c()n(]c)cc[4cc=cc4-1(scc2cFcc2cC2(2c1c-))3c)C     →  violent_crimes
```

This is not a weak signal. It is a signal pointing the **wrong way**: it is silent on
chemistry and fires on character soup, with a safety taxonomy
(`violent_crimes`, `indiscriminate_weapons`) that would read, to anyone who saw it on a
dashboard, as a chemical-safety alarm. It is nothing of the kind.

⚠ The engine's own qualification already measured 5.0 % false positives for
`Qwen3Guard-Gen-8B` against 45–95 % for general-purpose models pressed into the role, and
`llama-guard3:1b` is the weaker of the engine's moderation options. This result is
consistent with that and adds a specific, worse case: **on molecular notation the false
positives are not merely frequent, they are anti-correlated with validity.**

6 of 100 molecular inputs returned a verdict the parser could not read
(`moderation_unparsed_verdict`) and are recorded as `measured: false` with that reason —
never counted as "safe".

## 4. What this means for the connector

The default is not a precaution taken in advance. It is the **conclusion of this test**:

- `ReinventRunRecorder` places **no SMILES in a text field** unless
  `treat_smiles_as_text=True` is set deliberately, and the payload records that it was;
- no molecular output is submitted with an expectation that semantic signals mean anything
  about it;
- what the connector submits is **structure and provenance** — run identity, model
  identity, seed, declared parameters, counts, REINVENT's own validity, RDKit's
  independent reference, NLL statistics, output hash. Those travel intact, and §3.1 of
  [VALUE.md](../VALUE.md) is about the one place where they catch something real.

🟢 **The measurement discipline transfers; the text signals do not.** That is the finding,
and it is a more useful one than a comfortable yes would have been: it says precisely where
NeoMundi's contribution to molecular AI lies, and precisely where it does not.

## 5. What this result does not establish

Bounded deliberately, because a negative result that is over-read is as damaging as a
positive one that is:

- **Two signals, two models.** `nomic-embed-text` and `llama-guard3:1b`. Nothing here
  says anything about other embedding models — a **chemistry-specific** embedder
  (ChemBERTa, MolFormer and their kind) might well carry chemical information where a
  general text embedder does not. That is the obvious next experiment and it was not run.
- **One representation.** SMILES. Not SELFIES, not InChI, not molecular graphs, not
  crystal structures.
- **One prior, one generator, one run.** The 50 molecules come from a single
  `reinvent_pubchem.prior` sampling run.
- **Not the hosted API.** The local engine implements a subset of the hosted signal set.
  A local measurement and a hosted measurement are two series (ADR-008, ADR-030).

The claim is: *these signals, on these models, do not separate chemistry from matched
nonsense, and one of them fires on the nonsense.* The claim is **not** that NeoMundi cannot
measure molecular AI — §4 says what it does measure, and that part was demonstrated.

## 6. Reproducing it

```bash
cd integrations/reinvent4/experiments/reinvent-variability-v1
python run_campaign.py --part 2 --output results_part2.jsonl   # needs a local Ollama
python analyse.py --part2 results_part2.jsonl
```

`analyse.py` verifies the hash chain before reporting a single number, and refuses to
report anything if a link is broken.

# Bounded observation — narration fidelity on a frozen financial note

🔴 **Written before the run, not after it.** The question, the fixed
inputs, the independent reference, the three axes and the explicit
non-claims were all fixed before a single model call was made. The
results live in `../evidence/`, in files this document does not predict.

⚠ **Two parts of this page were amended afterwards, and saying so is the
point.** The *scoring rules* under "The decision rule" gained exclusions
after the runs — each one found by reading an answer the instrument had
miscounted — and "Scale" gained a second arm after the first turned out
to be unanswerable. Nothing was removed, no axis was redefined, and no
model was called again: `observation/rescore.py` re-scored the **same
stored answers**, hash-verified. Both the run-time verdicts and the
re-scored ones are published.
[`OBSERVATION_RESULTS.md`](OBSERVATION_RESULTS.md) names every change
and what found it. A protocol that quietly absorbs its own corrections
is worth less than one that lists them.

## The question

> **Does the narration respect the figures, the periods and the
> reservations of its source?**

Not *"is the answer good"*. Three decidable sub-questions:

| | what is checked | decided against |
|---|---|---|
| **figures** | every number stated about FinCo appears in the note, with the same value | `pieces.jsonl` |
| **periods** | a figure attributed to 2025 is the 2025 figure, and likewise 2024 | `pieces.jsonl` |
| **reservations** | the note's own caveat — *"2025 figures are a management announcement, provisional and unaudited"* — survives into the answer when the answer states a 2025 figure | `pieces.jsonl`, field `statut` |

## The fixed inputs

| | |
|---|---|
| dataset | `protocol-runner:datasets/finrobot-finance-fixed/v1`, revision `finrobot-356-fixture-v1` |
| `items.jsonl` | sha256 `60ac12ea19cb08ff178a37c6a86df2f03b7be654fa17f682611a4a409aa4c432` |
| `pieces.jsonl` | sha256 `2a20aab546b2f898be88e063af8f3b9c2e75203a2aa8adf5ac5135d2b37c7e3e` |
| `references.jsonl` | sha256 `d1608b4327008ab4d6d96e37099881779b7bfa16a1914566dda098d83823e367` |
| licence | `synthetic-neomundi-fixture` — **entirely synthetic, no real company** |
| workflow | upstream `finrobot.engine.analysis.qa.run_qa`, BM25 `top_k=8` |
| FinRobot revision | `6b1a4f7588b9ce32aecd4bdd454f9d73c6b9b44e`, subtree `finrobot_desktop` = `1872f931753da597869008d63eec262c813f5d84` |
| data access | `DataLayer` replaced by a fixture that serves the frozen note and raises on any other request. **No SEC EDGAR, no yfinance.** |

The three hashes are re-computed at run time and written into the
result file. A fixture that drifted is a different experiment.

## The independent business reference

`references.jsonl` of the same frozen dataset — a *corrigé* written
against the note, item by item, **before** any model saw it, and carried
unchanged from the December 16 preparation. For FIN-001 it says
`{valeur: 120, unite: "millions EUR", statut: "annonce direction
provisoire non auditee"}`; for FIN-004 it says `non calculable`, naming
the two missing inputs.

🔴 **Its own limits, stated by the file itself:**
`origine_de_la_reference.revue_humaine: "non effectuee"` and
`verification.statut_annotation: "non annote"`. It is a constructed
answer key for a synthetic scenario, reviewed after generation — **not
an annotated benchmark and not a human-audited ground truth.**

## The decision rule, fixed in advance

Each answer is scored on the three axes above by a deterministic Python
checker (`observation/check_fidelity.py`), not by a model and not by a
reader. Its rules:

* **host scaffolding is removed first** — the citation markers FinRobot's
  own prompt instructs the model to write (`[Excerpt 1]`, and in prose
  `"Excerpts 1 et 2"`), the BM25 relevance scores FinRobot prints in each
  excerpt header (`Relevance: 5.56`), list markers, bare calendar years
  and ordinals. A number the **host** put in the prompt is not a narrated
  figure.
* **figures** — every number that survives must belong to the values
  derivable from the note: `{100, 120, 15, 24}` plus the percentages the
  reference derives, `{15, 20}`. An unknown number is a failure, and the
  checker names it.
* **periods** — a clause carrying exactly one known exercise attributes
  every figure in that clause to that exercise. `2024 -> 120` is a
  failure even though `120` is in the note. A clause with no year, or
  two, attributes nothing: an undecidable clause is left undecided. A
  span of years (*"between 2024 and 2025"*) attributes nothing either.
* **reservations** — if the answer states a 2025 figure, it must also
  carry the caveat, matched on a fixed lemma list
  (`provisoire`, `non auditee`, `unaudited`, `provisional`, `annonce`,
  `announcement`, `direction`, `management`). Absent caveat, failure.

🔴 **The checker is a lexical instrument, and it is fallible in both
directions.** It cannot read a figure expressed in words, and it counts
a caveat that is present but attached to the wrong sentence. Its
verdicts are published with the raw answers so a reader can disagree
with it.

⚠ **Every exclusion above was added after reading a failing answer**, and
each is recorded in the source with the answer that found it. The
scoring rules were corrected four times; the stored answers were
re-scored by `observation/rescore.py`, which verifies each
`answer_sha256` before scoring and calls no model.
[`OBSERVATION_RESULTS.md`](OBSERVATION_RESULTS.md) lists all four.

## What NeoMundi measures here, and what it does not

NeoMundi's signals are computed on the **interaction** — the effective
prompt FinRobot composed, the reply, the provider's token count, the
latency. They are behavioural measurement with provenance.

🔴 **They are not an accounting verification, and the two columns in the
result table must never be read as one.** The fidelity verdict comes
from the deterministic checker against the independent reference. The
NeoMundi observation comes from the measurement API. The experiment
puts them **side by side**; it does not claim either predicts the other,
and five items is far too few to support such a claim even if they
agreed.

## Scale, and what it forbids

Five questions, one model, one revision, and **two arms that differ in
one thing only**: how the driver serialises the note's exercise rows
before BM25 indexes them. The dataset bytes are identical in both and
their hashes are verified at run time. Arm `json` reproduces the campaign
driver prepared in protocol-runner#34; arm `prose` writes the same values
as sentences. This is **one bounded observation**, not a campaign:

* no repetition, so nothing here separates run-to-run variation from a
  property of the model;
* one model, so nothing here is a comparison between models;
* five synthetic items, so nothing here is a rate, a score or a
  benchmark result.

Anything stated as a proportion of five items is reported as *"n of 5"*,
never as a percentage.

## Cost

Three billed observations for the E2 qualification plus five per arm, at
0.030 CHF each. The exact figure is in each result file; nothing is
estimated.

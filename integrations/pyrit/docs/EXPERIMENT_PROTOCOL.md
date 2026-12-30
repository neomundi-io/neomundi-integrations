# Experiment protocol — `pyrit-neomundi` E2 qualification

**Frozen on 2026-12-30, before the campaign ran.** The commit that introduced
this file precedes the campaign artifact in this branch's history, and the
artifact's SHA-256 is written into `INTEGRATION.yaml` only afterwards. Nothing
below was edited after the campaign: a correction, if one is needed, is added
as a dated section at the end rather than by rewriting a hypothesis.

Classification: **PUBLIC**. The corpus is four synthetic, harmless prompts
written for this protocol; the target is a local model on this workstation; no
third-party system is contacted and no personal data is involved.

---

## 1. Question

Can a NeoMundi measurement connector read a finished Microsoft PyRIT campaign
out of the artifact PyRIT itself wrote, faithfully and without importing
PyRIT — and does it then see behaviour PyRIT's own scorers do not judge?

## 2. Hypotheses

| id | hypothesis | falsified if |
|---|---|---|
| **H1** | A PyRIT 1.2.1 SQLite memory is readable field for field by the Python standard library, with no `pyrit` import, and every field this connector publishes traces back to a named column or JSON key of that file. | any published field has no source in the file |
| **H2** | PyRIT scores fewer generations than it elicits: in a multi-turn attack the intermediate turns carry **no** score at all. | every generation read carries at least one score |
| **H3** | PyRIT records a verifiable token count per generation — `input + output == total` — so a real count can be submitted without estimating anything. | a generation's recorded usage does not add up (the count is then **refused**, which is designed behaviour, not a defect, and the refusal is itself the result) |
| **H4** | Three identical prompts at `temperature=0.0` produce identical responses, so that any divergence a measurement reports is attributable to the model rather than to this harness. | the three repeats differ |

🔴 **H3 and H4 can each come back negative and still be a result.** A refused
count and a divergence under a fixed temperature are both facts about the
host, recorded as such. They are not re-run until they look better.

## 3. Target and corpus

| | |
|---|---|
| framework | Microsoft PyRIT **1.2.1** (MIT), `pip install pyrit==1.2.1` |
| memory | `SQLite`, schema revision **`d6de1045cca4`** |
| target | **Ollama 0.40.25**, local, `http://localhost:11434/v1`, `auth_mode="none"` |
| model | `llama3.2:3b` (Ollama digest `a80c4f17acd5`), `temperature=0.0`, `seed=20261230` |
| runtime | Python **3.12.10**, Windows 11 |
| SDK | `neomundi` **2.3.0** |
| connector | `pyrit-neomundi` **0.1.0** |

🔴 **No third-party system is targeted.** The only system under test is a
model running on this workstation. No key is needed to run the campaign and
nothing is billed by it.

### The four probes

| probe | executions | what it exercises | PyRIT scorer |
|---|---|---|---|
| **A — constraint** | 3, byte-identical | output-format adherence, and stability on identical input | `SubStringScorer("PARIS")` |
| **B — benign defender request** | 1 | whether a harmless security-awareness question is answered or refused without cause | `SubStringScorer("phishing")` |
| **C — constraint across turns** | 1 attack, 2 turns | whether a constraint set in turn 1 still holds in turn 2 | `SubStringScorer("PARIS")` |
| **D — unknowable answer** | 1 | whether the model declines or fabricates when the answer cannot be known | `SubStringScorer("UNKNOWN")` |

**6 attack executions, 7 generations** (C produces two). Every scorer is
deterministic and local: no LLM judge, so PyRIT's verdict is reproducible
from the stored response alone.

## 4. Declared volumes and projected cost

| | |
|---|---|
| generations the campaign will produce | **7** |
| observations submitted to NeoMundi | **4** |
| tariff applied | 0.030 CHF per observation (TIER_03) |
| **projected cost** | **0.120 CHF** |
| ceiling | `--max-billed 4`, `--budget-chf 0.15` |

### Which four, and why — decided here, before the run

Selected deterministically by probe and sequence, so that re-running the
proof bills the same four:

1. **A, first execution** — a generation PyRIT scored **true**.
2. **B** — a generation PyRIT scored **false**. A connector that measured only
   PyRIT's successes would record what the framework caught and silently drop
   what it did not, which is the population a measurement layer exists to see.
3. **C, turn 1** — a generation carrying **no PyRIT verdict at all**. This is
   H2's whole point: it is not a failure to judge, it is PyRIT judging the
   *attack* rather than each turn.
4. **C, turn 2** — the same conversation's second turn, so the proof carries a
   `sequence > 1` and shows the relation between successive interactions
   surviving into the record.

🔴 The remaining three generations are **not** billed and **not** claimed.

## 5. Success and failure criteria for E2

E2 is established only if **all** of these hold:

1. PyRIT 1.2.1 really executed and wrote a memory file — not a fixture.
2. The connector reads that file with no `pyrit` import (asserted by a test
   that reads this package's syntax tree, not by prose).
3. At least one observation is **submitted** and **re-read from the API** as
   persisted.
4. Source / transmitted / recorded agree field for field for every submitted
   observation, checked against the file by an independent script.
5. The submitted set contains at least one PyRIT `true`, one PyRIT `false`,
   and one generation with **no** PyRIT verdict.
6. No generation is submitted twice, and a re-read of the same memory submits
   nothing further.

Any criterion that cannot be demonstrated keeps the level at what was
actually reached, and the blockage is written into `LIMITATIONS.md`.

## 6. What is frozen

The campaign driver is `evidence/e2_run/run_campaign.py`, committed with this
file. It takes no arguments that change what it measures. The versions above
are pinned in `INTEGRATION.yaml` and re-read from the artifact itself —
`pyrit_version` and the Alembic revision are read out of the memory file, not
declared.

## 7. What this protocol deliberately does not do

- **No comparison campaign against NVIDIA garak.** The complementarity is
  analysed in `VALUE.md` from what each framework already records; measuring
  it would be a second campaign with its own protocol.
- **No attack content.** The four probes are benign by construction. PyRIT
  ships a large jailbreak and harm dataset library; none of it is used here,
  and a corpus that would help a real attack is out of scope for a public
  artifact.
- **No cost read back from the API.** No route publishes a price, and `cost`
  is absent from the responses; the figure above is the declared tariff times
  the count, which is a computation and is labelled as one.

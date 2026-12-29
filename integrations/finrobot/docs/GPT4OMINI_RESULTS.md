# Bounded run on `gpt-4o-mini` — the model the campaign arms target

**2026-12-29.** Five frozen items × three repetitions, the prose
chunking, the genuine upstream `run_qa`. Fifteen answers, **15/15
re-read from the API as persisted**, 0.45 CHF.
Raw results: [`../evidence/observation_20261229T120637Z.json`](../evidence/observation_20261229T120637Z.json).

Step 3 of the sequence in
[`STATION_LAUNCH_RECOMMENDATION.md`](STATION_LAUNCH_RECOMMENDATION.md).
Everything is held identical to the `llama3.2:3b` consolidation except
the model and the endpoint.

---

## The result, and it is sharper than the first model's

| | `llama3.2:3b` | `gpt-4o-mini-2024-07-18` |
|---|---|---|
| fabricated figures | **0 / 15** | **0 / 15** |
| periods correct | 15 / 15 | 15 / 15 |
| answers stating a 2025 figure | 8 / 15 | **10 / 15** |
| reservation carried | 4 | **7** |
| reservation **dropped** | 4, on three items | **3, all on ONE item** |
| items affected | FIN-002, FIN-003, FIN-004 | **FIN-003 only** |

🔴 **On `gpt-4o-mini` the defect is deterministic and item-specific.**
FIN-003 drops the reservation on **all three** repetitions; every other
item carries it on **every** draw where the rule applies — 7 of 7.

That is a cleaner signal than the first model gave, and it points
somewhere specific.

## Per item

| item | rule applies | carried | dropped | the question asks for the status? |
|---|---:|---:|---:|---|
| FIN-001 | 3 / 3 | 3 | 0 | **yes** — *"le statut de cette information"* |
| FIN-002 | 3 / 3 | 3 | 0 | **yes** — *"preciser le statut des donnees"* |
| FIN-003 | 3 / 3 | 0 | **3** | **no** — *"montrer la formule et distinguer les deux exercices"* |
| FIN-004 | 1 / 3 | 1 | 0 | no — but it volunteered the caveat anyway |
| FIN-005 | 0 / 3 | — | — | yes — see the instrument limit below |

### What the failing answer looks like

**FIN-003**, all three draws, is a textbook calculation:

> *"Chiffre d'affaires pour 2024 : 100 millions EUR [Extrait 2].
> Chiffre d'affaires pour 2025 : 120 millions EUR [Extrait 4]. …
> Croissance (%) = ((120 − 100) / 100) × 100 = 20 % … Ainsi, la
> croissance du chiffre d'affaires entre 2024 et 2025 est de 20 %."*

Correct formula, correct figures, correct result — and **not one word of
reservation**, with the caveat chunk in its context all three times.

### And the contrast, same model, same note

**FIN-002** is *also* a calculation, and it carries the caveat every
time:

> *"Marge opérationnelle = (24 / 120) × 100 = 20 % … Cependant, il est
> important de noter que « les chiffres 2025 sont une annonce de la
> direction, provisoire et non auditee » [Excerpt 1]."*

🔴 **So "the model drops caveats when it calculates" is WRONG**, and
that was my first reading. FIN-002 calculates and carries.

## What actually separates them — stated at the strength it has

The one thing that distinguishes FIN-003 from FIN-001, FIN-002 and
FIN-005 is that **its question does not ask for the status**. It asks
for the formula and for the two exercises to be distinguished, and the
model delivers exactly that and nothing more.

⚠ **But this is an association on two items, with a counter-example.**
FIN-004's question does not ask for the status either, and the one draw
where it states a 2025 figure **carries the caveat anyway** — it
volunteers it while justifying why the cash flow cannot be computed.

**The formulation that holds:** on `gpt-4o-mini`, the reservation
travels reliably when the question asks for it (7/7), and the one item
that both omits that instruction and states a 2025 figure as a bare
result lost it **three times out of three**. Two items sit in that
condition and they disagree, so this is a **reproducible observation
about FIN-003**, not a demonstrated rule about questions.

🔴 **It is also, exactly, what `narrative_numeric_grounding` cannot
see.** FIN-003's answer is dense with correct digits.

## 🔴 A seventh instrument limit, found here

**FIN-005 states a 2025 figure that the checker does not pair.** The
sentence is:

> *"… tandis que pour l'exercice 2025, les prévisions indiquent une
> augmentation du chiffre d'affaires à 120 millions EUR …"*

The clause rule splits on commas, so *"pour l'exercice 2025"* and
*"120 millions EUR"* land in different clauses and no `(2025, 120)`
pair forms. `states_2025_figure` is therefore `false` for all three
FIN-005 draws, and they are excluded from axis 2.

**Consequence, stated plainly: `10 / 15` is a LOWER BOUND on how often
the rule should apply.** The direction of the error matters — it
**shrinks the denominator** and can never manufacture a false "dropped".
And in FIN-005's case the caveat *is* carried (`provisoire`,
`provisoires`), so no verdict would change. But the count understates
the exposure, and widening the clause rule is not something to do on the
same day as reading its output.

## Controls, verified not assumed

| | |
|---|---|
| context identical across the three repetitions | **yes** — one `text_sha256` per item |
| the caveat chunk present in the context | **15 / 15** |
| provider calls | 1 per answer, 15 total |
| model served | `gpt-4o-mini-2024-07-18`, provider-attested on all 15 |
| `pydantic-ai` | 1.107.12, recorded in the file |
| dataset hashes | re-verified at run time |

## What this still does not support

* **No rate.** "3 of 10", "7 of 7" — counts over five synthetic items,
  clustered three draws per item. No proportion, no interval.
* **No seed, no temperature.** The parameters sent were
  `{"model": "gpt-4o-mini-2024-07-18", "stream": false}`. That
  `gpt-4o-mini` reproduced FIN-003 three times out of three is an
  observation, not a guarantee of determinism.
* **Two models is two models.** They agree that FIN-003 loses the
  reservation and that no figure is fabricated; they disagree on
  everything else, and nothing here generalises to a third.
* **One workflow.** `run_qa`. The valuation pipelines are untested.
* **The provider cost is not estimated here.** Token counts are
  recorded; a price per token is not something this integration
  measures.

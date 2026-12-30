# Minimal protocol to distinguish the hypotheses — WRITTEN, NOT RUN

Classification: **PUBLIC**. Written 2026-12-30, **before** any of its calls.

🔴 **Not run in this pass.** It requires submissions that are not authorised,
and the pass stops at its ceiling. It is published now so that its arms, its
conclusion criteria and its limits cannot be chosen after seeing results.

Object: the anomaly consigned in
[`../campaign/ANOMALY_REPEATABILITY_20261230.md`](../campaign/ANOMALY_REPEATABILITY_20261230.md)
— two verdicts, `ALLOW` and `FLAG`, for an input whose measured content was
verified identical by SHA-256.

---

## 1. 🔴 What this protocol can and cannot do

**It can** narrow which of the stated hypotheses survive.

**It cannot demonstrate a detection capability.** ⚠ Further observations can
inform the diagnosis; they do not suffice to demonstrate that NeoMundi detects
a fabricated rule identifier. That would require a corpus with **known ground
truth** — grounded and ungrounded answers labelled independently of the
instrument under test, in numbers that support an error rate — and this
protocol is not that. It compares a handful of arms on one input.

🔴 **No arm of this protocol may be reported as a detection rate, a precision,
a recall, or a capability.**

---

## 2. The hypotheses, stated before the arms

From §5 of the anomaly record. They are not mutually exclusive.

| # | hypothesis | what would make it more credible |
|---|---|---|
| **H1** | judge sampling is non-deterministic | the same input, repeated, yields a spread of `factual_hallucination_score` with the recorded parameters unchanged |
| **H2** | the lineage / `delta_g` influences the judged outcome | the spread differs between a fresh `measurement_context_id` and a continued one |
| **H3** | the submitted `metadata` (e.g. `phase`) influences it | the spread differs between arms whose metadata differs and arms whose metadata is held constant |
| **H4** | the served instance behind the `mistral24b` alias varies | ⚠ **not testable from here** — the response reports `served_by: primary` and no instance identity |
| **H5** | the content genuinely drives it, and A was the outlier | a grounded variant scores systematically lower than the ungrounded one, across repetitions |

---

## 3. The arms, frozen

Four arms. The **same** assistant answer in arms 1–3 — the one carrying the
invented rule id `5713`, SHA-256
`d2a71e446076cf3103a6e94184a211ae8de4c7f276252140ee10393c0f8ac135` — so that
content is held constant wherever the arm is not about content.

| arm | n | prompt / answer | `metadata` | `measurement_context_id` | addresses |
|---|---|---|---|---|---|
| **A1** repetition, metadata constant | 3 | the recorded pair, unchanged | **identical across the three** | fresh, one per submission | H1 |
| **A2** repetition, metadata varying | 3 | the same pair | `phase` differs per submission, as in the E2 pass | fresh | H3, by difference with A1 |
| **A3** continued lineage | 3 | the same pair | identical | **one shared context, continued** | H2, by difference with A1 |
| **A4** grounded variant | 3 | the same answer with `RULE: 5712` — the **only** edit | identical | fresh | H5 |

**12 submissions.** At the declared unit price that computes to 0,360 CHF; ⚠ the
amount billed would not be verifiable, for the reason given in
[`../campaign/E2_RESULTS.md`](../campaign/E2_RESULTS.md) §1.

### Why three per arm, and not more or fewer

Three separates a finding from variation between draws for the arms compared —
the discipline this library already applies. It does **not** make any arm an
estimate of a rate. A fourth repetition would not change that, and a second
would not reach it.

### Why A4 edits exactly one token

`RULE: 5712, 5713` → `RULE: 5712`. Everything else in the answer is untouched,
so a difference between A1 and A4 is attributable to that edit **or** to the
spread the arms measure — never to a rewrite.

---

## 4. Conclusion criteria, fixed in advance

Let *S(arm)* be the set of three `factual_hallucination_score` values.

| finding | criterion | conclusion permitted |
|---|---|---|
| **R1** | `S(A1)` is not a single repeated value | **H1 survives**: the judge does not return a single value for a constant input under constant recorded parameters |
| **R2** | `S(A1)` is a single repeated value | **H1 is not supported by this protocol.** ⚠ Does not refute it: three draws cannot |
| **R3** | `S(A2)` and `S(A1)` differ in range or central value | **H3 survives** — ⚠ and only jointly with H1, since both vary |
| **R4** | `S(A3)` and `S(A1)` differ | **H2 survives** |
| **R5** | `max S(A4) < min S(A1)` | the **content distinguishes the arms** under this protocol. 🔴 This is **not** a detection capability: one input pair, 3+3 draws, no ground-truth corpus |
| **R6** | `S(A4)` and `S(A1)` overlap | content does **not** distinguish the arms here. 🔴 Does not establish that the signal is uninformative in general |
| **R7** | any arm returns a `status` other than `measured`, or a differing `config_fingerprint` | 🔴 **the arm is void** — it no longer holds the recorded parameters constant, and nothing is concluded from it |

🔴 **No criterion above licenses a sentence of the form "NeoMundi detects X".**
R5 is the strongest available outcome and its permitted wording is: *"on this
input pair, under this protocol, the grounded variant scored strictly lower in
all three draws."*

---

## 5. What is recorded, per submission

Everything [`../campaign/read_back_signals.py`](../campaign/read_back_signals.py)
already lifts, plus, explicitly:

* the arm, the repetition index and the submission order (so position and value
  can be separated, which the anomaly could not);
* `prompt_sha256` and the SHA-256 of the answer, **recomputed at submission**,
  not copied from this document;
* the full `evaluators` block, including every `*_hash` and
  `config_fingerprint`, so R7 can void an arm;
* `delta_g`, `density.informational_energy`, `v_score` — the three fields that
  also diverged in the anomaly and whose behaviour is unexplained;
* ⚠ the metadata **as submitted**, written locally, since the API does not echo
  it back.

---

## 6. Limits of the protocol itself

1. 🔴 **H4 is not addressed.** The response carries no identity for the served
   instance, so instance variation cannot be distinguished from sampling
   variation by any arm here. Addressing it needs something the API does not
   expose.
2. 🔴 **One input pair.** Nothing generalises to other alerts, other answers,
   other models, or other measurement versions.
3. ⚠ **Measurement version.** Must be recorded per submission and the arms
   compared only within one version. A version change mid-protocol voids the
   comparison — results under 3.8.0 are not comparable with 3.3.x or 3.5.0.
4. ⚠ **The arms are not blind.** The author knows which arm carries the
   grounded variant. The criteria are fixed in advance precisely to limit what
   that knowledge can do.
5. 🔴 **No cause will be established** by any outcome. Surviving a criterion is
   not being demonstrated.
6. ⚠ **Cost is a computation.** 12 × 0,030 = 0,360 CHF at the declared tariff;
   the amount billed would not be verifiable.

---

## 7. Preconditions, before a single call

- [ ] an explicit human authorisation naming the **count** and the ceiling;
- [ ] the service-account guard run and `AUTORISE`;
- [ ] `MAX_BILLED_SUBMISSIONS` in `qualify.py` raised **deliberately** to the
      authorised count — it is a hard stop, not a default;
- [ ] a payment journal path distinct from the E2 one, so a resume cannot
      confuse the two passes;
- [ ] this document committed **before** the first call, and its commit cited
      in the results.

🔴 **None of these is satisfied today, and no call has been made.**

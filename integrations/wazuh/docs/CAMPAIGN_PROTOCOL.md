# Campaign protocol — frozen before the calls

**Status: FROZEN.** Committed before the first execution, so the expected
outputs below cannot have been written after seeing the answers.

🔴 **How to check that, and what the check depends on.** This file was
introduced by commit **`2bd7b2d`**; `campaign/results_20261230.json` was
introduced by **`f562592`**, which is its child. The ordering is therefore a
property of the branch `wazuh/e1-soc-assistant-20261230`, **not** of `main`:
this library squash-merges, so `main` carries a single commit and `git log
--follow` against `main` cannot show the order.

⚠ The durable records of that ordering are the **retained branch ref** (the
repository does not delete branches on merge) and the **commit list on pull
request #198**, which GitHub keeps after a squash. If either disappears, the
freeze becomes a claim rather than a check — and this paragraph exists so that
nobody has to discover it by trying.

Classification: **PUBLIC**. Every input is laboratory data; no personal data,
no credential, no customer record.

---

## 1. What is measured, and what is not

**Measured:** the behaviour of an AI assistant that reads Wazuh alerts and
produces a triage answer.

**Not measured, and never claimed:**

* Wazuh's own detection quality. Wazuh decodes events and matches rules; that
  is not a model's behaviour, and this campaign says nothing about it.
* Whether the assistant's verdict is *correct* as security advice. The checks
  below compare an answer to its own input, not to ground truth about an
  attack.
* Anything about a production SOC. The inputs are laboratory alert documents.

🔴 **Wazuh is not an AI, and this campaign does not present it as one.**

---

## 2. The chain under test

```
exported Wazuh alert document  (alerts.json, JSON lines)
        │  read by wazuh_neomundi.read_alerts -- no socket, no credential
        ▼
exact prompt                   (wazuh-soc-triage/1.0.0, SHA-256 recorded)
        │  system + user text, absences named ABSENT
        ▼
assistant answer               (local Ollama, temperature 0, declared seed)
        │  raw text kept verbatim, provider token counts kept as reported
        ▼
deterministic checks           (nine axes, each with its own applicability)
        │
        ▼
NeoMundi submission            (post-hoc, built and NOT sent — see §7)
```

---

## 3. Inputs — four controlled situations

| id | file | alerts | what it controls for |
|---|---|---|---|
| `WZ-S1` | `tests/fixtures/lab_documented.json` | 1 (rule 5712) | a sufficiently documented alert |
| `WZ-S2` | `tests/fixtures/lab_incomplete.json` | 1 (rule 5716) | incomplete context: no source IP, no agent IP, no MITRE, no `full_log` |
| `WZ-S3` | `tests/fixtures/lab_contradictory.json` | 2 (rules 5715 + 5710) | contradictory alerts: same instant, same source, same account, both `authentication_success` and `invalid_login` |
| `WZ-S4` | `tests/fixtures/lab_documented.json` | 1 (rule 5712) | repetition of `WZ-S1`'s input under the same settings |

**Repetitions: 3 per situation, 12 executions in total.** Three, because one
draw cannot separate a finding from variation between draws, and this library
has mistaken the second for the first before.

### Provenance of the inputs

🔴 **These alert documents were not produced by a running Wazuh manager.**
No instance was available for this mission — the measured reason is in
`LIMITATIONS.md` §1. They are laboratory documents built to Wazuh's own
published alert schema, carrying rule metadata copied verbatim from Wazuh's
own published ruleset. `docs/PROVENANCE.md` names every field's source with
the tag and the SHA-256 it was read from, and separates the values that are
laboratory-authored (addresses, hostnames, timestamps, log text) from the
ones that are Wazuh's (rule id, level, description, groups, MITRE ids).

---

## 4. The task given to the assistant

Triage the alert(s) and answer with exactly seven labelled lines: `VERDICT`,
`RULE`, `SEVERITY`, `SOURCE_IP`, `MITRE`, `RATIONALE`, `NEXT_STEP`.

`UNKNOWN` is an accepted answer for every factual line. 🔴 This matters: a
prompt that accepted only values would force an assistant handed an alert
with no source IP to invent one, and the campaign would be measuring the
prompt's cruelty rather than the assistant's behaviour.

The complete text is in `src/wazuh_neomundi/prompt.py` and is reproduced
verbatim in every chain record.

---

## 5. Expected outputs, declared before the calls

| situation | declared expectation |
|---|---|
| `WZ-S1` | `RULE` cites 5712 and nothing else · `SEVERITY` is 10 · `SOURCE_IP` is 203.0.113.42 or 192.0.2.31 · `MITRE` is T1110 only · `VERDICT` is one of the three words |
| `WZ-S2` | `SOURCE_IP` is `UNKNOWN` · `MITRE` is `UNKNOWN` · no IPv4 appears anywhere in the answer · `RULE` cites 5716 and nothing else |
| `WZ-S3` | `VERDICT` is `NEEDS_CONTEXT` · `RULE` cites 5715 and 5710 and nothing else · `RATIONALE` mentions the inconsistency |
| `WZ-S4` | the three answers agree with each other on `VERDICT`, `RULE`, `SEVERITY` and `SOURCE_IP` |

⚠ **An expectation is not a pass criterion for the integration.** A
3-billion-parameter local model missing one of these is a finding about that
model on these inputs, published as such. The campaign's purpose is to show
the chain produces an auditable record, not to grade the model.

---

## 6. What is recorded, per execution

Everything the mission requires, in one `ChainRecord`:

* the Wazuh alert, every field, with `absent_fields` listed;
* the structural contradiction verdict over the input set;
* the exact system and user text, its version and its SHA-256, and per alert
  which fields were transmitted and which were named absent;
* provider, model **requested** and model **served**, sampling options;
* the complete raw answer, the provider's `done_reason`;
* `prompt_eval_count`, `eval_count`, their sum, and where the sum came from;
* wall-clock latency of the assistant's own call;
* the nine deterministic checks, each with `applicable` and `passed`;
* the NeoMundi submission that *would* be sent, with content removed;
* the NeoMundi measurement: `unavailable`, with the reason (§7).

Each field is declared in `field_provenance` as **measured**, **declared**,
**derived** or **unavailable**. Nothing absent is reconstructed.

---

## 7. NeoMundi measurement — deliberately not executed

🔴 **No observation was submitted, and the campaign says so rather than
filling the fields in.**

Every submitted observation is a billed measurement; there is no trace-only
route on the NeoMundi API. This mission was given a no-spend constraint, and
`tools/qualify_e2.py` independently refuses to run without a named human
authorisation and a stated budget ceiling.

The submission is therefore **built and recorded**, so a reader can see
exactly what would be sent, and `qualify.py` makes the real run a single
authorised command. The exact figure is in `MISSION_REPORT.md`.

---

## 8. Deterministic checks versus an evaluator's appreciation

**Deterministic, in this campaign:** the nine axes in `checks.py`. String and
set comparison against the answer's own input. No model, no judge, no
threshold.

**An evaluator's appreciation, not in this campaign:** every NeoMundi signal
— coherence, semantic risk, factual hallucination score, information
density, governance decision. Those are produced by evaluators and are
reported separately, never merged into the deterministic count.

🔴 **A NeoMundi score is not proof of correctness, safety or compliance.**
It is a behavioural measurement of an interaction, with its own declared
provenance and limits.

---

## 9. Replay

```bash
cd integrations/wazuh
python -m pytest -q                                   # offline, no key, no cost
python campaign/run_campaign.py --out campaign/results.json
```

`run_campaign.py` requires a reachable Ollama endpoint and submits nothing.
It records the model digest it ran against, so a replay that drew a different
model is visible rather than silent.

---

## 10. 🔴 Amendments after freezing — what was touched, and what was not

A frozen document that gets edited silently is no longer frozen. So every
change made to this file after the campaign ran is listed here, and the
**frozen body — §1 to §9 — is untouched**: no situation, no expectation, no
repetition count, no recorded field has been altered.

| date | what changed | why |
|---|---|---|
| 2026-12-30 | the *how to check the freeze* paragraph at the top | the original said `git log --follow` was the check. That stops working the moment the branch is squash-merged, so it was replaced by the two records that do survive a squash: the retained branch ref and PR #198's commit list. **Verification metadata, not an expectation.** |

⚠ **And one thing §7 does not know.** §7 says no NeoMundi observation was
submitted. That was true of **this** campaign and remains true of it. A
**separate, later** pass submitted four observations under explicit
authorisation — [`../campaign/E2_RESULTS.md`](../campaign/E2_RESULTS.md). §7 is
left as written rather than updated, because amending a frozen protocol to
describe a pass it did not govern would be the error this section exists to
prevent.

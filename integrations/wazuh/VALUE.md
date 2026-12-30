# Value — what Wazuh keeps, what NeoMundi adds

---

## 1. The division of labour

**Wazuh keeps everything it already does**, and this connector changes none of
it: log collection, decoders, the rule set, correlation, file integrity
monitoring, vulnerability detection, active response, agent management, the
indexer and the dashboard. The connector is an external, read-only reader of
files Wazuh already wrote.

**NeoMundi adds one thing Wazuh structurally cannot provide**: a behavioural
measurement of the **AI assistant** that a SOC puts in front of those alerts —
the answer, its grounding in the alert it came from, and signed, independently
verifiable records of each interaction.

🔴 Those are not two views of the same thing. Wazuh measures the *estate*. This
measures the *assistant*.

---

## 2. The gap this closes, demonstrated rather than asserted

A SOC that adds an LLM triage step acquires a component with no native
accountability. The existing instrumentation around it reports latency, token
cost, error rate and — at best — output stability.

**The campaign of 2026-12-30 shows what that misses.** On a documented brute-
force alert carrying rule 5712 and nothing else, the assistant answered
`RULE: 5712, 5713` — in **six runs out of six**, at `temperature` 0 with a
fixed seed. The three repetitions agreed **unanimously**. Latency was stable,
cost was zero, no error was raised, token counts were byte-identical.

Every stability-and-cost dashboard in existence would have shown that chain
green. What caught it was a comparison of the answer against its own input.

🔴 **Consistency is not grounding.** That is the sentence, and it is now
backed by a published record: [`campaign/RESULTS.md`](campaign/RESULTS.md),
raw answers included.

---

## 3. What a team gets, concretely

| | |
|---|---|
| **One linked record per triage** | the alert, the exact prompt with its SHA-256, the complete answer, the model requested *and* the model served, the provider's own token counts, the assistant's latency, the deterministic checks — one `execution_id` ties them |
| **A chain that cannot be retrofitted** | an EU AI Act or ISO 42001 file asks what the system did at runtime; that is recorded while it runs or not at all |
| **Explicit absence** | every field is declared measured, declared, derived or unavailable. A reader never has to guess whether a number is a reading or an estimate |
| **Refusals instead of estimates** | no token count means no observation, not a guessed one |
| **Nothing at risk in the SOC** | read-only on exports, no active response, no rule change, no Wazuh credential, no exception into the host |

---

## 4. What it complements, and does not replace

* **Wazuh's own detection, correlation and active response** — untouched, and
  this connector is not an alternative to any of it.
* **A SOAR platform's playbooks** — orchestration is not measurement.
* **An LLM observability stack** (Langfuse, LangSmith, OpenTelemetry) — those
  record what happened; this qualifies whether what was said was grounded in
  what was shown. §2 is the case for needing both.
* **A human analyst's judgement** — a grounding check is not a security
  verdict, and this connector never issues one.

---

## 5. Typical use

1. **Before putting an assistant in front of analysts**: run a frozen campaign
   over controlled alerts and read the grounding axes. The frozen protocol and
   the replay script are shipped.
2. **Comparing two models or two prompts** on the same alerts, with a record
   that says which prompt version and which *served* model produced each
   answer — two results under different prompt versions are not comparable, and
   the record makes that visible instead of letting it pass.
3. **Answering an audit** about an AI component in the detection chain with
   linked records rather than log lines you assert yourself.
4. **Catching the failure mode in §2** before an analyst acts on an invented
   rule identifier.

---

## 6. The arithmetic, stated honestly

**What it costs to try: nothing.** The whole offline suite, both examples and
the notebook run with no key, no socket and no provider — 101 offline tests,
0 CHF. Driving a real local model is free too.

**What a measured observation costs:** 0.030 CHF each at the rate this
library's own service account pays. A twelve-execution campaign is 0.36 CHF.
Sampling is therefore the first thing to decide, and a team triaging thousands
of alerts a day should measure a sample, not the stream.

🔴 **What this does not buy.** No score here is evidence of correctness, of
security, or of compliance with any framework. A measurement tells you what an
interaction looked like; the decision about what to do with it stays with
people. ⚠ And no NeoMundi signal has been produced by this integration yet —
see [`LIMITATIONS.md`](LIMITATIONS.md) §3.

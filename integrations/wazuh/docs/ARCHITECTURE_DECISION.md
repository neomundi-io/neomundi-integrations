# Architecture decision — why this connector reads files

Classification: **PUBLIC**. Decided 2026-12-30.

---

## 1. The decision

**This connector reads Wazuh alert files that a Wazuh deployment has already
exported. It holds no Wazuh credential, opens no session against the Wazuh
API, and writes nothing to a Wazuh installation.**

Three reasons, in the order they bind.

### 1.1 Licence

Wazuh's Python framework ships inside the manager installation
(`/var/ossec/framework/`) and publishes no wheel. It is **GPL-2.0** at
4.14.12; this library is **Apache-2.0**. Linking an Apache-2.0 package against
a GPL-2.0 framework is a licence problem, not a packaging inconvenience.

🔴 And in **5.0 it got sharper**: the engine under `src/engine/` moved to
**AGPL-3.0-or-later** (read from `LICENSE` on `main`, 2026-12-30). A connector
designed against the framework would now have an AGPL seam in it.

Reading an exported file creates no such seam. A file a user's own Wazuh wrote
is the user's data.

### 1.2 Read-only is the only safe posture in a SOC

The thing this connector observes is a **detection platform**. If it could
write rules, enrol agents or trigger active responses, then a defect in the
measurement layer could degrade detection — and instrumentation that can take
down what it observes has negative value.

A file reader cannot do any of that. It is not a restraint the code exercises;
it is a capability the code does not have.

### 1.3 The measurement does not need the API

What gets measured is the **AI assistant's answer**, and the only Wazuh input
that requires is the alert the assistant was shown. A live API session would
add a credential, a network dependency and a failure mode, and would not add
one field to the measurement.

---

## 2. 🔴 What this costs, said once and plainly

**It is not a live connection, and this documentation never presents it as
one.** Specifically:

* there is **no streaming** — the reader processes a batch when you hand it
  one;
* there is **no completeness guarantee** — the reader can only see what the
  export contains, and it has no way to know an export is partial;
* 🟢 **This one is now closed**: a Wazuh manager wrote an `alerts.json` from
  controlled events and the connector read it, 2 341 field values compared with
  0 mismatches — `campaign/ALERTS_JSON_RESULTS.md`. ⚠ What the closure does
  *not* cover is a deployed estate: no agent, no endpoint, no cluster, no
  indexer.

The mission that produced this connector was explicitly allowed to deliver a
file-based integration provided it designated it as such. This section is that
designation.

---

## 3. Why Wazuh is not presented as the measured object

Wazuh decodes events, matches them against a rule set and writes alerts. That
is deterministic detection logic. It has no model, no sampling, no
non-determinism and no behaviour to qualify in the sense a behavioural
measurement API means.

🔴 **Presenting Wazuh as an AI would be false**, and measuring "Wazuh's
behaviour" with an LLM-measurement API would be a category error that produced
numbers with no referent.

The AI in this chain is the **assistant that reads the alerts**, and that is
what every artefact here measures.

---

## 4. Why the submission is built and not sent

Every submitted observation on the NeoMundi API is a billed measurement; there
is no trace-only route. So `measurement.build_submission` returns the exact
keyword arguments that *would* be sent, and sending is somebody else's
decision:

* a developer can wire the connector up, see the payload and run the whole
  offline suite for **0 CHF** and with no key;
* `qualify.py`, driven by `tools/qualify_e2.py`, performs the real
  submission — behind a named human authorisation, a stated budget ceiling and
  the service account guard.

A connector whose first run bills the reader has made a decision that was not
its to make.

---

## 5. Why the measurement is post-hoc

`source_type` is `llm_response`, with `llm_prompt` and `llm_response` both
supplied. The assistant generated once; the measurement reads what it
generated and calls no provider of its own.

The alternative — letting the measurement API generate — would mean the thing
being measured is not the thing the SOC actually ran. For a chain whose whole
purpose is auditability, that is the wrong trade.

---

## 6. Why the test double shares the production parser

`ScriptedProvider` hands recorded `/api/generate` payloads to
`parse_generate_payload`, the same function a live `OllamaProvider` call feeds.

🔴 This is not a style preference. A double that returns a finished answer
object exercises the double; the code that reads a provider's reply then has
no coverage at all. This library has paid for that: an offline suite once went
green over a fixture written in prose while the production path was being
handed JSON — and it was the JSON that was defective.

---

## 7. What would change this decision

| if | then |
|---|---|
| ~~a lab Wazuh manager becomes available~~ | 🟢 **done, 2026-12-30** — a throwaway container produced both a `wazuh-logtest` transcript and a real `alerts.json`; the fixtures were deliberately left unchanged so the frozen protocol stays comparable |
| a spend authorisation is granted | run `qualify.py`, publish the proof, move to E2 |
| Wazuh 5.x alert schema is read | add a declared compatibility, with its own verification — never by assumption |
| a user needs streaming | that is a different connector against the indexer, not a change to this one |

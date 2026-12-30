# Limitations

What this integration does not do, measured rather than assumed. Read this
before quoting any number it produces.

---

## 1. 🟢 LIFTED — a real manager-written `alerts.json` has been read

**Lifted on 2026-12-30**, and here is exactly what was lifted and what was not.

A Wazuh manager running in `wazuh/wazuh-manager:4.14.12` (image digest
`sha256:f7886406…`) wrote `/var/ossec/logs/alerts/alerts.json` from controlled
synthetic events injected into **analysisd's own queue socket**. The file was
**0 bytes before injection and 430 326 after**, owned `wazuh:wazuh`, and its
SHA-256 taken **inside the container** matches the committed copy. The
connector then read it: **191 alerts, 2 341 field values compared against the
file's own JSON parsed independently, 0 mismatches.**

🟢 **So the serialisation is no longer unexercised.** The reserve that said
"`wazuh-logtest` prints a transcript, not the JSON document the manager writes"
is **withdrawn**: the manager's own JSON document has now been produced and
read. Full account: [`campaign/ALERTS_JSON_RESULTS.md`](campaign/ALERTS_JSON_RESULTS.md),
and the suite keeps it verified — `tests/test_real_alerts_json.py`.

🟢 And the fixture holds against the real article: the real rule-5712 alert
matches `tests/fixtures/lab_documented.json` on **17 of 19** fields, the two
differences being `data.srcport` and `agent.id` — both already declared
laboratory-authored in [`docs/PROVENANCE.md`](docs/PROVENANCE.md).

### 🔴 What is NOT lifted, stated so the lift cannot be over-read

* **No deployed estate.** One manager, eleven log lines, one session, events
  injected at the manager's **own** surface — no agent enrolled, no real
  endpoint, no cluster, no Filebeat, no indexer.
* **No other input format.** Not the Wazuh RESTful API, not the
  `wazuh-alerts-*` indices, not `archives.json` — see §8.
* **No claim about Wazuh 5.x.** The image is pinned at 4.14.12 — see §2.
* **Nothing about the AI, and nothing about NeoMundi.** No assistant ran in
  that pass and no observation was submitted; the E2 perimeter is unchanged by
  it — see §3 and `campaign/E2_RESULTS.md` §0.
* ⚠ **A live file ends mid-line.** The snapshot's last record is a truncated
  JSON object; the reader refuses it with a reason, and a test asserts that it
  does rather than tidying it away.

### The original limitation, kept for the record because it was published

This connector reads **exported files**, and the files it was exercised on are
**laboratory documents**, not the output of a running Wazuh manager.

**Why, measured and not estimated:** `wazuh-manager` 4.14.12 is a 639 MB
download that installs to 1.21 GB — read from Wazuh's own apt index,
`packages.wazuh.com/4.x/apt/dists/stable/main/binary-amd64/Packages`
(`Installed-Size: 1213127`, `Size: 639218456`). The workstation this mission
ran on had **1.7 GB free** on its system volume. Installing would have needed
roughly 1.9 GB transient and left the machine at the edge of a failure mode
this project has already paid for once.

**What that costs, precisely:** the alert *documents* conform to Wazuh's
published schema and carry Wazuh's own rule metadata (see
[`docs/PROVENANCE.md`](docs/PROVENANCE.md)), but **no claim is made that
Wazuh's decoders and rule engine would produce exactly these documents from
exactly those log lines.** That is the thing an instance would establish and
this mission did not.

**What would lift it:** a lab host with ~3 GB free running
`wazuh-manager`, and `wazuh-logtest` fed controlled benign events — the
documented tool for exactly this, and read-only on rules and agents. One
host, no licence, no subscription.

## 2. The Wazuh version targeted is 4.14.12, and 5.0.0 was not read

Wazuh released **5.0.0 on 2026-12-15**, fifteen days before this mission.
Nothing here was read from it beyond its `LICENSE`, and nothing here is
claimed about it:

* the 5.x alert document schema was **not** read;
* 5.0 moved its engine (`src/engine/`) to **AGPL-3.0-or-later** and
  dual-licensed five shared-module trees — a material change for a deployment
  decision, and the reason GitHub's licence API now answers `NOASSERTION`;
* `documentation.wazuh.com/current/user-manual/ruleset/testing.html`
  **redirects**, so the `wazuh-logtest` page moved in 5.x.

The parser reads only field names that have been stable across 4.x, but that
is an observation about 4.x, not a compatibility claim about 5.x.

## 3. 🔴 Four NeoMundi observations exist, and they establish no detection

`evidence.level` is **E2**: 108 offline tests, plus **4** observations
submitted on 2026-12-30 under Sébastien's explicit authorisation and **4/4**
re-read as persisted.

**What they do not establish, stated before anyone reads them as good news:**

* 🔴 **No detection capability.** On the first submission of the answer
  carrying the invented rule id, `factual_hallucination_score` was **0.0** and
  the decision `ALLOW`; on a second submission whose prompt and answer are
  **verified identical by SHA-256**, **1.0** and `FLAG` — with the recorded
  evaluator `config_fingerprint`, model and prompt-template hash identical.
  ⚠ An identical fingerprint establishes the identity of the parameters it
  covers; it does not exclude unrecorded variations. Four observations do not
  separate a detection from a repeatability problem, and this integration
  attributes neither.
* 🔴 **`semantic_risk` was 0.0 and `suspect_phrases` empty on all four**,
  including the two answers the deterministic checks failed. A reading about
  these four observations, and about nothing else.
* ⚠ **4 submissions were made; their computed cost is 0,120 CHF at the
  declared tariff. The amount billed has not been verified.** No pricing route
  is reachable and the API returns **no `cost` field**. The count is
  enforceable; the figure in francs is a computation.
* ⚠ **The SDK has not verified `measurement_version` 3.8.0** (it verified
  3.3.0, 3.3.1, 3.5.0). These numbers are not comparable, for the same input,
  with measurements taken under those versions.

Everything: [`campaign/E2_RESULTS.md`](campaign/E2_RESULTS.md). The campaign on
fixtures ([`campaign/RESULTS.md`](campaign/RESULTS.md)) still carries **no**
NeoMundi signal at all, and says so.

### What a next step could and could not do

⚠ **6 further observations can inform the diagnosis; they do not suffice to
demonstrate a detection capability.** They would separate a finding from
variation between draws for the arms compared, and nothing more — a capability
claim needs a corpus with known ground truth, which this is not.

The minimal protocol, with its conclusion criteria and its limits:
[`docs/PROTOCOL_REPEATABILITY.md`](docs/PROTOCOL_REPEATABILITY.md). The
repeatability anomaly itself is consigned separately in
[`campaign/ANOMALY_REPEATABILITY_20261230.md`](campaign/ANOMALY_REPEATABILITY_20261230.md).

🔴 Not run — it exceeds the authorised ceiling.

## 4. It is an external reader, and it changes nothing in Wazuh

By construction, and this is a guarantee rather than a gap:

* **no active response** — the connector cannot block an IP, kill a process or
  quarantine a file;
* **no rule or decoder change** — it never writes to `/var/ossec`;
* **no agent change** — it never enrols, removes or reconfigures an agent;
* **no Wazuh API client** — it holds no Wazuh credential and opens no session.

A connector that could take down the detection platform it observes would
have negative value in a SOC.

## 5. The demonstration assistant is a demonstration

`llama3.2:3b` through a local Ollama endpoint, `temperature` 0, fixed seed. It
is **not** a SOC product, **not** a recommendation, and **not** representative
of a larger model. Its defects (`campaign/RESULTS.md` §3 and §4) and its
successes (§5) are about that model, on those inputs, under that prompt.
Neither transfers.

## 6. The deterministic checks compare an answer to its input, nothing more

Nine axes, all string and set comparison. They can tell you that an answer
cited a rule id the alert does not contain. They cannot tell you:

* whether the verdict was the **right** security call;
* whether the alert was a **true** positive;
* whether the recommended next step was **wise**;
* anything about content the checks do not look at — the `RATIONALE` prose is
  examined for IP addresses and for nothing else.

🔴 **A passing check is not a correct answer, and a NeoMundi score is not
proof of justness, safety or compliance.**

## 7. The contradiction detector recognises exactly one shape

`detect_contradiction` fires on one structural case and says so: the same
instant, the same source address and the same account carrying both Wazuh's
`authentication_success` group and its `invalid_login` group.

It is **not** a general inconsistency detector. A failed login followed by a
successful one is an escalation, not a contradiction, and the function
deliberately does not flag it — a test asserts that it does not.

## 8. `alerts.json` is the only input format

Not the Wazuh RESTful API, not the indexer's `wazuh-alerts-*` indices, not
`archives.json`, not the Filebeat stream. One format, documented, and the
reader refuses what it cannot read rather than half-reading it.

🟢 That one format is now **exercised against a manager-written file** (§1),
which is a statement about `alerts.json` and about nothing else on this list.

## 9. Token counts come from the provider, so a silent provider stops the chain

If a provider reports no `prompt_eval_count`/`eval_count` pair, **no
observation is submitted and nothing is estimated.** For a provider that never
reports usage, this connector can measure nothing at all — that is a refusal,
not a degradation, and it is demonstrated in `examples/02_refusals.py`.

## 10. The package index

`package.published_on` is `none` in `INTEGRATION.yaml`, which is the field that
says it and the one that gets updated. The README installs from the source
tree, so no install line in this documentation can fail on a reader — and none
of it asserts anything about the index, because a PyPI long description is
**immutable per version** and a sentence about the index would be frozen false
the moment it were uploaded.

## 11. Latency is the assistant's call, not the end-to-end chain

`latency_ms` measures `provider.generate` alone. Reading the export, building
the prompt and running the checks are this package's time and are deliberately
excluded — a connector that reported its own overhead as the application's
would have mismeasured the application.

## 12. The SILL listing establishes less than it looks like

Wazuh is in France's *Socle Interministériel de Logiciels Libres*
([id 414](https://code.gouv.fr/sill/detail?id=414)). Read from the
catalogue's own JSON on 2026-12-30, that record declares **two users** — one
at Institut Laue-Langevin, one at CNRS — **zero referents**, **no instance**,
and it has not been updated since **2023-09-08**.

🔴 It is **not** evidence of a deployment in any given ministry, **not** an
ANSSI qualification, and **not** a partnership between Wazuh and NeoMundi.
Details and the exact fields: [`docs/PROVENANCE.md`](docs/PROVENANCE.md) §5.

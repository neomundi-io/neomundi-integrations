# Changelog — wazuh-neomundi

SemVer, independent of every other integration in this library.

## 0.1.0 — 2026-12-30

First delivery. **E2**: 128 offline tests with no key, no socket and no cost,
plus **4** real observations submitted and **4/4** re-read as persisted.

### Added

- `read_alerts` / `parse_alert`: a reader for the JSON-lines `alerts.json` a
  Wazuh manager exports. Field names from Wazuh's own index template at
  `v4.14.12`, SHA-256 recorded in `docs/PROVENANCE.md`.
- `build_prompt`: a frozen, versioned SOC-triage prompt
  (`wazuh-soc-triage/1.0.0`), hashed per render, that names every field the
  alert does **not** carry as `ABSENT`.
- `OllamaProvider` and `ScriptedProvider`, sharing one
  `parse_generate_payload` so the offline suite drives the production parser.
- `run_checks`: nine deterministic axes comparing an answer to its own input,
  each declaring whether its rule applied; `summarise` counts every axis on
  its own denominator.
- `detect_contradiction`: one structural case, named — same instant, same
  source, same account, both `authentication_success` and `invalid_login`.
- `find_duplicates`: reports alert ids appearing twice -- a redelivered export
  would otherwise bill two measurements for one event. It **reports** and never
  deduplicates; the count is carried in every chain record.
- `build_submission`: the post-hoc NeoMundi submission, **built and never
  sent**, with its refusals.
- `analyse`: one `ChainRecord` linking alert → prompt → answer → checks →
  submission, every field declared measured / declared / derived /
  unavailable.
- `qualify.py`: the E2 probe, four real phases and two refusal phases, driven
  by `tools/qualify_e2.py`. Exercised in `--dry-run`: 0 billed, 0 CHF.
- A frozen campaign protocol, committed before the first call, and its
  results over 12 real executions.

### Findings published with this release

- 🔴 On a documented alert carrying rule 5712 and nothing else, the
  demonstration assistant answered `RULE: 5712, 5713` in **6 runs out of 6**,
  deterministically. `5713` appears nowhere in the prompt. See
  `campaign/RESULTS.md` §3.
- 🔴 Two structurally irreconcilable alerts were reconciled into a narrative
  rather than flagged, **3 times out of 3**, despite the prompt instructing
  otherwise. §4.
- 🟢 On an alert with no source IP and no MITRE technique, the assistant
  answered `UNKNOWN` for both and produced **no IPv4 anywhere**, 3 runs out of
  3. §5.
- 🔴 The repetitions agreed unanimously — including on the invented rule id
  — so agreement said nothing about whether the answer matched its input.
  **Stability of the answers does not guarantee they are grounded in the alerts.** §6.
- ⚠ Latency was **not** stable: 4 823–17 920 ms across the twelve runs, a factor
  of 3.7. An earlier draft of this documentation claimed it was; the claim is
  withdrawn and §6 of `campaign/RESULTS.md` carries the readings.

### The E2 pass, 2026-12-30

- 4 observations submitted under Sébastien's explicit authorisation, ceiling of
  four **enforced by `qualify.py` itself** — `tools/qualify_e2.py` states its
  own `--max-billed` is advisory to the probe and checked after the spend.
- A **payment journal** (`evidence/e2_submitted_journal.json`) records each
  `request_id` before the next phase runs, so an interrupted run resumed does
  not pay twice. Both guards were falsified offline before any spending: the
  ceiling lowered to 1 emitted exactly 1 call, and a restart resubmitted
  nothing.
- 🔴 **Neither a detection nor a cause is attributed to NeoMundi.** Input
  verified identical by SHA-256, two submissions: `ALLOW` then `FLAG`,
  `factual_hallucination_score` 0.0 then 1.0, the recorded evaluator
  `config_fingerprint` identical. ⚠ An identical fingerprint establishes the
  identity of the parameters it covers and does not exclude unrecorded
  variations. Consigned separately in
  `campaign/ANOMALY_REPEATABILITY_20261230.md`, with a minimal protocol in
  `docs/PROTOCOL_REPEATABILITY.md` — written, **not run**.
- ⚠ **4 submissions were made; their computed cost is 0,120 CHF at the declared
  tariff. The amount billed has not been verified** — no pricing route is
  reachable and the API returns no `cost` field on any of the four.

### Real Wazuh engine, 2026-12-30

- `wazuh-logtest` run inside `wazuh/wazuh-manager:4.14.12`, in a throwaway
  container on a host that was left byte-for-byte as found. 12 controlled
  events, 12 decisions, 11 alerts.
- 🟢 Rule 5712's metadata **confirmed field for field** against the fixture,
  and the composite rule fired on the 8th event.
- 🔴 One fixture assumption **corrected**: a success after failures surfaces as
  rule 40112 at level 12, not 5715 at level 3. The fixtures are deliberately
  unchanged — the protocol is frozen. `campaign/LAB_LOGTEST_RESULTS.md`.

### A real manager-written `alerts.json`, 2026-12-30

- 🟢 **The serialisation reserve is lifted.** A manager in
  `wazuh/wazuh-manager:4.14.12` wrote `/var/ossec/logs/alerts/alerts.json` from
  controlled events injected into **analysisd's own queue socket** — 0 bytes
  before, **430 326** after, owned `wazuh:wazuh`. `wazuh-logtest` was **not**
  used: a transcript renamed would not be this evidence.
- 🟢 The connector read that file: **191 alerts, 2 341 field values compared**
  against the file's own JSON parsed independently of the connector,
  **0 mismatches**, and 0 fields invented where the source had none.
- 🟢 The real rule-5712 alert matches the fixture on **17 of 19** fields; the
  two differences — `data.srcport`, `agent.id` — were already declared
  laboratory-authored in `docs/PROVENANCE.md`.
- ⚠ The snapshot's last record is a **truncated JSON object**, because the file
  is appended to continuously. It is refused with a reason by both the
  connector and an independent parser, and a test asserts that.
- ⚠ Two earlier attempts failed and are reported: `docker cp` lands the file
  unreadable (0640 `wazuh:wazuh`), and hashing the live path then streaming it
  compares two states — **the integrity guard refused, correctly**.
- 🟢 The host was left byte-for-byte as found: three services active throughout,
  71 G free, the same two pre-existing images, no `/var/ossec`, no published
  port, no configuration change. `campaign/ALERTS_JSON_RESULTS.md`.

### Known limitations at this version

- No Wazuh instance produced the alerts it was tested on; the reason is
  measured, not estimated (`LIMITATIONS.md` §1).
- Wazuh 5.0.0 was not read beyond its `LICENSE`; the 5.x alert schema is
  outside this version's claims (§2).
- Four NeoMundi observations exist and **establish no detection capability**
  (§3). The campaign on fixtures still carries no NeoMundi signal at all.
- 🟢 The serialisation is **no longer** a limitation (see above). What remains:
  no deployed estate (no agent, no endpoint, no cluster, no indexer), no other
  input format, and no claim about Wazuh 5.x.

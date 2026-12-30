# A real `alerts.json`, written by the manager — 2026-12-30

Classification: **PUBLIC**. Laboratory events throughout.

🔴 **This is the pass that closes the serialisation reserve**, and a fourth one,
consigned apart like the others:

| pass | what it exercised | NeoMundi measurements |
|---|---|---|
| [`RESULTS.md`](RESULTS.md) | 12 assistant executions on fixtures | none |
| [`E2_RESULTS.md`](E2_RESULTS.md) | 4 executions, submitted and read back | 4 |
| [`LAB_LOGTEST_RESULTS.md`](LAB_LOGTEST_RESULTS.md) | Wazuh's rule engine, via `wazuh-logtest` | none, none relevant |
| **this one** | **the manager writing `alerts.json`, and the connector reading it** | **none, none relevant** |

Artefacts: the manager's file [`alerts_json_real_20261230.json`](alerts_json_real_20261230.json) ·
its provenance record [`alerts_json_lab_20261230.json`](alerts_json_lab_20261230.json) ·
the field comparison [`alerts_json_verification.json`](alerts_json_verification.json).
Replay: [`lab_alerts_json.sh`](lab_alerts_json.sh) + [`verify_alerts_json.py`](verify_alerts_json.py).

---

## 1. 🔴 It is the manager's file, not a transcript renamed

`wazuh-logtest` prints a transcript and never writes `alerts.json`. This pass
does not use it. Instead, controlled synthetic events were written to
**analysisd's own datagram queue** — `/var/ossec/queue/sockets/queue`, framing
`1:<location>:<message>`, the same socket logcollector and agentd write to —
and the file the manager then wrote was read from its canonical path.

Four facts make that checkable rather than asserted:

| | |
|---|---|
| `jsonout_output` | **verified present and `yes`** in `/var/ossec/etc/ossec.conf` before injecting; without it the manager writes `alerts.log` and no JSON at all, and the run refuses |
| the file **before** injection | `-rw-r----- 2 wazuh wazuh **0** Dec 30 16:16 /var/ossec/logs/alerts/alerts.json` — empty, so its later content cannot be something that shipped in the image |
| the file **after** injection | `-rw-r----- 2 wazuh wazuh **430326** Dec 30 16:16 …` |
| owner and path | `wazuh:wazuh`, `/var/ossec/logs/alerts/alerts.json` — written by the manager's own process, not by any tool of ours |

### ⚠ The file is LIVE, and the first two attempts proved it

`alerts.json` is appended to continuously. The first retrieval hashed the live
path and then streamed it, which compares two different states — **the
integrity guard refused, correctly**, with `276c…` against `e59f…`. The method
now snapshots inside the container first, so the hashed bytes and the
transferred bytes are the same object:

| | |
|---|---|
| SHA-256 inside the container, of the snapshot | `276c4faea24c22de3ba3e154357f1cbc11a5746a223f188d2938506fa48ca4cc` |
| SHA-256 after transfer | **identical** |
| transfer | streamed through a privileged `cat`; `docker cp` preserves the 0640 `wazuh:wazuh` mode and lands unreadable, which is how the *first* attempt failed |

🔴 Because the snapshot can cut the last record in half, **line 192 is a
truncated JSON object**. It is reported, not hidden — and both the connector
and an independent parser refuse it with the same reason.

---

## 2. What the manager produced

**11 events injected, 11 accepted by the queue.** 192 lines, **191 parseable
documents**, 1 truncated.

| `location` | documents | what it is |
|---|---|---|
| `/lab/auth.log` | **10** | the alerts from the injected events |
| `sca` | 181 | the manager's **own** Security Configuration Assessment at startup |

⚠ The 181 SCA alerts are the manager's, not ours. They are kept because
trimming a file to the part that flatters the test is precisely what "a
transcript renamed" would be. The connector read all 191.

### The 10 alerts from the injected events

| rule | level | source | description |
|---|---|---|---|
| `5710` ×7, then ×1, then ×1 | 5 | 203.0.113.42 (×8), 198.51.100.9 (×1) | sshd: Attempt to login using a non-existent user |
| **`5712`** | **10** | 203.0.113.42 | **sshd: brute force trying to get access to the system. Non existent user.** |

The composite rule fired on the **8th** event, as its declared `frequency: 8`
requires. The `CRON` line produced no alert — a level-0 decision, consistent
with the `wazuh-logtest` pass.

---

## 3. 🟢 The connector read it: 2 341 field values, 0 mismatches

`verify_alerts_json.py` reads the file with `wazuh_neomundi.read_alerts`, then
compares **every extracted field** against the same file's own JSON — parsed
**independently of the connector**, with `json.loads` and plain dictionary
access. A reader compared against itself would agree with itself.

| | |
|---|---|
| alerts read by the connector | **191** |
| documents found by the independent parse | **191** |
| field values compared | **2 341** |
| **mismatches** | **0** |
| records refused | **1** — line 192, `not valid JSON: Unterminated string starting at`, refused identically by both |
| fields invented where the source had none | **0** — an absent source field read as `None` every time |

Nineteen attributes were compared per alert: rule id, level, description,
groups, MITRE ids, firedtimes, timestamp, alert id, agent id/name/ip, manager
name, location, decoder name, `full_log`, and `data.{srcip,srcuser,dstuser,srcport}`.

⚠ The real alerts also carry `previous_output`, which this reader does not
extract. It is preserved verbatim in `WazuhAlert.raw`, as the module documents.

---

## 4. 🟢 And the fixture holds up against the real article

The real rule-5712 alert, compared to `tests/fixtures/lab_documented.json`
field by field — **17 of 19 identical**, and both differences are values
`docs/PROVENANCE.md` already declared as laboratory-authored:

| field | real | fixture | |
|---|---|---|---|
| `rule.id`, `level`, `description`, `groups`, `frequency`, `firedtimes` | — | — | 🟢 identical |
| `rule.mitre.{id,tactic,technique}` | — | — | 🟢 identical |
| `rule.{pci_dss,gdpr,hipaa,nist_800_53,tsc}` | — | — | 🟢 identical |
| `data.srcip`, `data.srcuser`, `decoder.name` | — | — | 🟢 identical |
| `data.srcport` | `52251` | `52244` | ⚠ laboratory-authored: the injected lines carry incrementing ports, and 5712 fires on the 8th |
| `agent.id` | `000` | `001` | ⚠ laboratory-authored: events injected at the manager surface as agent `000` |

**Every Wazuh-derived field matches. The only differences are the two the
provenance document declared as ours.**

---

## 5. The host, left as it was found

Run on `neomundi-ci-shared-01`, which carries a GitHub Actions runner, the
Discord bot and the Data Analyst timer — **all three active throughout**, and
two CI jobs were running when the lab started.

🔴 **Isolation is not an authorisation, and this pass did not rely on it for
permission.** It ran under Sébastien's explicit authorisation of 2026-12-30,
and the runner-group restriction was verified **not engaged** — read from the
GitHub API, not from a document: group `neomundi-ovh-shared` has
`allows_public_repositories: false` and **eleven private repositories**
attached, and `neomundi-integrations` is **not** among them. Nothing was
attached to the runner, no workflow executed, and no content from a public
repository ran on the host.

| | before | after |
|---|---|---|
| `neomundi-discord`, `neomundi-analyst.timer`, the org runner | active, active, active | **active, active, active** |
| free disk | 71 G | **71 G** |
| docker images | `postgres:16-alpine`, `moby/buildkit:buildx-stable-1` | **the same two, unchanged** |
| containers | 0 | **0** |
| `/var/ossec` on the host | absent | **absent** |

No host port published (`docker run` with no `-p` at all), no systemd unit, no
host configuration change. The container and **the image** were removed by a
trap that fires on failure too — which it did, twice, before the method worked.
Peak consumption during the run was ~4,5 G, fully returned.

---

## 6. What this pass still does not establish

* **Nothing about the AI.** No assistant ran and no NeoMundi observation was
  submitted. The E2 perimeter is unchanged by this pass — see
  [`E2_RESULTS.md`](E2_RESULTS.md) §0.
* **Nothing about a deployed estate.** One manager, eleven log lines, one
  session, events injected at the manager's own surface — no agent enrolled, no
  real endpoint, no cluster, no Filebeat, no indexer.
* **Nothing about the Wazuh API or the `wazuh-alerts-*` indices.** One format,
  `alerts.json`, which is the one this connector reads.
* **Nothing about timing.** The composite rule's `timeframe: 120` was satisfied
  by injecting quickly; real clock spacing was not tested.
* **Nothing about Wazuh 5.x.** The pinned image is 4.14.12.

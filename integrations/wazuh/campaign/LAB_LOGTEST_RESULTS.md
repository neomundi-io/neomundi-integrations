# Real alerts from a real Wazuh engine — 2026-12-30

Classification: **PUBLIC**. Laboratory events throughout.

🔴 **A third pass, consigned separately on purpose.** It shares nothing with the
other two but its inputs' spirit:

| pass | what it did | NeoMundi measurements |
|---|---|---|
| [`RESULTS.md`](RESULTS.md) | 12 assistant executions on **fixtures** | none |
| [`E2_RESULTS.md`](E2_RESULTS.md) | 4 assistant executions, **submitted and read back** | 4 |
| **this one** | **0 assistant executions** — it exercises **Wazuh's engine**, not the AI | none, and none were relevant |

Raw transcript and structured record: [`lab_logtest_20261230.json`](lab_logtest_20261230.json)
(SHA-256 of the engine transcript: `40ea14e4c6296c24a338cb193f391e7a49885cc17b0640470f13cf24afec7bba`).
Replay: [`lab_logtest.sh`](lab_logtest.sh) + [`parse_logtest.py`](parse_logtest.py).

---

## 1. What this pass answers

`LIMITATIONS.md` §1 said: the fixtures conform to Wazuh's published schema and
carry its published rule metadata, but **no claim was made that Wazuh's own
decoders and rule engine would produce those documents from those log lines.**

This pass tests exactly that claim, with `wazuh-logtest` — Wazuh's own
documented tool for running the real decoders and the real rule engine over a
controlled event, read-only on rules and agents, triggering no active response.

## 2. Where it ran, and what it left behind

🔴 **The resource existed; the authorisation to install did not.** Measured on
2026-12-30 across every host in the environment registry:

| host | free | why it was not used for an installation |
|---|---|---|
| this workstation | **1,7 Go** | insufficient: 639 Mo download + 1,21 Go installed |
| `prod-cpu` (api.neomundi.io) | 24 Go | 🔴 the production API |
| `neomundi-operator` (Station) | 68 Go | 🔴 production Station |
| `neomundi-lab-exec-01` | — | 🔴 registry: *« Ne pas réaffecter la VM »* |
| `neomundi-opengatellm-test-01` | — | 🔴 registry: another chantier's bench, *« consulter le responsable du provisionnement DINUM-OGL avant toute action »* |
| `neomundi-ci-01` | — | dedicated `protocol-runner` runner; its registered SSH key is not on this workstation |
| **`neomundi-ci-shared-01`** | **71 Go** | used — **in a container**, see below |

`neomundi-ci-shared-01` carries a GitHub organisation runner, the Discord bot
and the Data Analyst timer, all three **active**, and a CI job was running at
the time. So nothing was installed on it. Instead:

* the official **`wazuh/wazuh-manager:4.14.12`** image — the same tag the
  fixtures' schema and ruleset were read from — image id
  `sha256:f7886406c49da4aa4fe3636f3e9e2d564c8b97c45e72c28d6c73f011114a2290`;
* **no host port published** (`docker run` with no `-p` at all): the manager
  listened only inside its own network namespace;
* **no systemd unit**, no write outside Docker's own storage;
* container **and image removed** on exit, by a trap that fires on failure too.

**Verified afterwards, on the host:** 71 Go free (identical to before), **0**
residual image, **0** residual container, **no `/var/ossec`**, and the three
services still `active`. ⚠ Peak consumption during the run was 3,2 Go, fully
returned.

🔴 **`ubuntu` has passwordless sudo there and the `docker` group holds only
`gha-ci`.** An installation was therefore *possible* and was not done: a
container was the isolated option, and isolation was the point.

## 3. What the engine actually did

Wazuh **v4.14.12**, `WAZUH_REVISION="rc2"`, server, inside the container.
`wazuh-logtest -v` over **12 controlled log lines** → **12 rule-filtering
decisions** → **11 alerts to be generated**.

| # | rule | level | description, as the engine printed it |
|---|---|---|---|
| 1–7, 9, 11 | `5710` | 5 | sshd: Attempt to login using a non-existent user |
| **8** | **`5712`** | **10** | **sshd: brute force trying to get access to the system. Non existent user.** |
| 10 | **`40112`** | **12** | **Multiple authentication failures followed by a success.** |
| 12 | `5522` | **0** | PAM: Ignoring Annoying Ubuntu/debian cron login events. |

### 🟢 The fixture is confirmed, field for field

For rule 5712 the engine printed, unprompted:

```
id: '5712'            level: '10'          firedtimes: '1'      frequency: '8'
description: 'sshd: brute force trying to get access to the system. Non existent user.'
groups: '['syslog', 'sshd', 'authentication_failures']'
mitre.id: '['T1110']'  mitre.tactic: '['Credential Access']'  mitre.technique: '['Brute Force']'
gdpr: '['IV_35.7.d', 'IV_32.2']'   hipaa: '['164.312.b']'
nist_800_53: '['SI.4', 'AU.14', 'AC.7']'
pci_dss: '['11.4', '10.2.4', '10.2.5']'
tsc: '['CC6.1', 'CC6.8', 'CC7.2', 'CC7.3']'
**Alert to be generated.
```

**Every one of those values matches `tests/fixtures/lab_documented.json`.** The
composite rule fired on the **8th** event, which is its declared
`frequency: 8` — behaviour no document could have established.

### 🟢 Level 0 is a real level, and the engine proves it

`5522` was decided at **level 0** and produced **no alert** — 12 decisions, 11
alerts. That is precisely the case the reader refuses to misread: a recorded 0
is kept as 0 and never read as a missing value (`tests/test_alerts.py::
test_a_recorded_zero_stays_zero`).

### 🟢 And `5713` is a real Wazuh rule

The engine's own rule list, printed in the trace:
`Trying rule: 5713 - sshd: Corrupted bytes on SSHD.`

So the identifier the assistant attributed to an alert that did not contain it
(`E2_RESULTS.md` §2, `RESULTS.md` §3) is a **genuine neighbouring rule** — now
established from the engine rather than from a document. That is what makes the
defect hard to catch by reading.

## 4. 🔴 And one fixture assumption it CORRECTS

`tests/fixtures/lab_contradictory.json` pairs rule **5715** (*sshd:
authentication success*, level 3) with rule 5710 at the same instant.

Fed a real success line after real failures, the engine matched 5715 — the
trace says `*Rule 5715 matched` — and then **its child rule 40112 superseded
it**. The alert generated carries:

```
id: '40112'   level: '12'   groups: '['syslog', 'attacks']'
description: 'Multiple authentication failures followed by a success.'
mitre.id: '['T1078', 'T1110']'
```

**So the fixture is not impossible, but it is not what that sequence produces.**
A success *preceded by failures* surfaces as 40112 at level 12 — a materially
more serious alert than the level-3 success the fixture carries.

⚠ **The fixtures are deliberately NOT changed.** The protocol is frozen, and
rewriting an input would break comparability with both earlier passes. The
correction is published here instead, and it is the honest form: the earlier
passes measured an assistant on documents that were *schema-exact and
rule-exact* but, for that one pair, *not sequence-exact*.

🔴 It does not weaken the findings of `RESULTS.md` or `E2_RESULTS.md`. Those
measure whether an answer is grounded in **the alert it was shown**, and that
relation holds whatever the alert's provenance. The invented `5713` was absent
from its prompt either way.

## 5. What this pass still does not establish

* **Nothing about `alerts.json`.** `wazuh-logtest` prints a transcript, not the
  JSON alert document the manager writes. The field *values* are confirmed; the
  *serialisation* into `alerts.json` was not exercised.
* **Nothing about a deployed estate.** No agent enrolled, no real endpoint, no
  file integrity monitoring, no vulnerability detection — one manager, twelve
  log lines, one session.
* **Nothing about the AI.** No assistant ran in this pass and no NeoMundi
  observation was submitted. It measures Wazuh's engine, which is deterministic
  rule logic and is not what this integration exists to qualify.
* **Nothing about timing.** `wazuh-logtest` evaluates a session's events
  together; the composite rule's `timeframe: 120` was not tested against real
  clock spacing.

## 6. Replay

On a host with Docker and passwordless sudo, ~4 Go free:

```bash
scp campaign/lab_logtest.sh campaign/parse_logtest.py <host>:/tmp/
ssh -n <host> 'cd /tmp && bash lab_logtest.sh > lab_result.json'
```

⚠ Copy with `tr -d '\r'` from a Windows checkout: a CRLF script makes `bash`
fail on `syntax error near unexpected token`.

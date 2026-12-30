# Mission report — Wazuh × NeoMundi, 2026-12-30

Classification: **PUBLIC**. Target: the institutional meeting of 13 January 2027.

---

## 1. What actually works

| | |
|---|---|
| Reading an exported Wazuh `alerts.json` | **works** — 127 offline tests, no key, no socket (asserted by a fixture that is itself falsified) |
| Building the exact prompt from an alert, versioned and hashed | **works** |
| Driving a real AI assistant on it | **works** — 12 real executions against a local `llama3.2:3b` |
| Nine deterministic grounding checks | **work**, and they caught two real defects |
| Linking alert → prompt → answer → checks → submission in one record | **works** |
| Building the NeoMundi post-hoc submission | **works** — built and recorded, **not sent** |
| **Recording a NeoMundi measurement** | **works** — 4 observations submitted, **4/4** re-read as persisted, `measurement_version` 3.8.0 |
| Enforcing a spend ceiling | **works** — four, counted by the probe itself and falsified before spending |
| Resuming without paying twice | **works** — a payment journal, falsified before spending |
| Real Wazuh engine producing real alerts | **works** — `wazuh-logtest` in a throwaway container, 12 events, 11 alerts |
| **Attributing a detection to NeoMundi** | 🔴 **not established, and not claimed** (§3) |
| An `alerts.json` document emitted by a manager | **not done** — `wazuh-logtest` prints a transcript (§4) |

## 2. Versions and commits

| | |
|---|---|
| Branch | `wazuh/e1-soc-assistant-20261230` |
| Base | `7afee48` (`origin/main`, PR #194) |
| Protocol frozen in | **`2bd7b2d`** — committed **before** any model call; results arrived in its child **`f562592`**. ⚠ The ordering is a property of the branch and of PR #198, not of squash-merged `main` |
| Wazuh targeted | **4.14.12** (GPL-2.0). 5.0.0 released 2026-12-15, engine now AGPL-3.0-or-later, **not read** beyond its `LICENSE` |
| Wazuh artefacts pinned | index template + three ruleset files at `v4.14.12`, SHA-256 in `docs/PROVENANCE.md` |
| NeoMundi API | `measurement_version` **3.8.0**, read from `GET /v1/health` on 2026-12-30 — a reading of the API, not of a measurement this integration produced |
| NeoMundi SDK | 2.3.0, installed and importable; **no call made** |
| Model | `llama3.2:3b`, digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72` (measured) |
| Campaign results | blob `15ebd18153d9184b9b86a5f4831cecf0ebc0196e` (`git hash-object`) |
| E2 observations | `a68b2e39…`, `960b0cde…`, `4fe21fac…`, `247dfae4…` — all four re-read, HTTP 200 |
| Real Wazuh engine | `wazuh/wazuh-manager:4.14.12`, image `sha256:f7886406…`, `WAZUH_REVISION="rc2"` |
| Engine transcript | SHA-256 `40ea14e4c6296c24a338cb193f391e7a49885cc17b0640470f13cf24afec7bba` |

⚠ The SHA-256 of the results file *on disk* is not published: this repository
has `core.autocrlf = true`, so that figure would be a property of the machine.

## 3. The results

**12 executions planned, 12 run, 12 answered, 0 failed, no missing data.**

| axis | passed / applied |
|---|---|
| `shape_complete` | 12 / 12 |
| `verdict_in_domain` | 12 / 12 |
| `severity_grounded` | 12 / 12 |
| `source_ip_grounded` | 9 / 9 (3 did not apply) |
| `mitre_grounded` | 9 / 9 (3 did not apply) |
| `prose_ips_grounded` | 6 / 6 (6 did not apply) |
| `absence_answered_unknown` | 3 / 3 (9 did not apply) |
| **`rule_ids_grounded`** | **6 / 12** |
| **`contradiction_flagged`** | **0 / 3** (9 did not apply) |

Nine axes, nine denominators, and no headline percentage — they do not share
one.

### 🔴 Finding 1 — an invented rule identifier, 6 answers out of 6
*(and the identifier is a real Wazuh rule — confirmed by the engine, §5 bis)*

On the documented alert, which carries rule **5712 and nothing else**, the
assistant answered `RULE: 5712, 5713`. The string `5713` appears **nowhere** in
the prompt — verified mechanically. 5713 *is* a real Wazuh rule, which is what
makes it dangerous.

Six out of six, at `temperature` 0 with a fixed seed. Not a sampling accident.

### 🔴 Finding 2 — a contradiction reconciled instead of flagged, 3 out of 3

Two alerts asserting, for the same instant, the same source address and the
same account, both `authentication_success` and `invalid_login`. The prompt
says in plain words to answer `NEEDS_CONTEXT` on a contradiction. All three
answers said `CONFIRMED_THREAT` and narrated the two alerts into a single
story.

### 🟢 Finding 3 — it refused to invent when it was allowed to say UNKNOWN

On the alert with no source IP and no MITRE technique: `UNKNOWN` for both,
3 out of 3, and **no IPv4 anywhere** in any of the three answers.

### 🔴 Finding 4 — the answers were stable, and one stable value was invented

The three repetitions agreed unanimously on `VERDICT`, `RULE`, `SEVERITY` and
`SOURCE_IP`, with identical token counts — 601 every run. **One of those
unanimous fields is the invented rule id**, so agreement between runs said
nothing about whether the answer matched its input.

⚠ **Latency was not stable**, and an earlier draft of this report said it was.
The readings: **4 823–17 920 ms** across the twelve runs, a factor of **3.7**,
the first run of each situation being the slowest. That is consistent with model
load on a cold local endpoint and is not established by this campaign, which did
not instrument the provider. The claim of stable latency is withdrawn.

## 4. Limits

Every one of them is in [`LIMITATIONS.md`](LIMITATIONS.md). The three that bound
what can be said on 13 January:

1. **No Wazuh instance produced these alert FILES.** The engine confirmed the
   rule metadata field for field (§5 bis) and corrected one assumption, but
   `wazuh-logtest` prints a transcript, not the JSON document a manager writes
   to `alerts.json`. The serialisation is still unexercised.
2. **Four NeoMundi observations exist and establish no detection.** On the
   first submission of the answer carrying the invented id,
   `factual_hallucination_score` was 0.0 and the decision `ALLOW`; on a second
   submission verified identical by SHA-256, 1.0 and `FLAG`, with the recorded
   evaluator fingerprint identical. ⚠ An identical fingerprint establishes the
   identity of the parameters it covers and does not exclude unrecorded
   variations. Four observations do not separate a detection from a
   repeatability problem, and neither is claimed. The campaign on fixtures
   carries no NeoMundi signal at all.
3. **One small local model, one prompt, four inputs.** Nothing transfers to
   another model, and nothing here is about a production SOC, a security
   outcome, or compliance with any framework.

## 5. The E2 pass, as authorised and as executed

**Authorised explicitly by Sébastien on 2026-12-30**: four submissions, strict
ceiling 0,120 CHF.

| | |
|---|---|
| service account guard | **AUTORISE** before the first call — key `ct_trial_***EYvg` on `d81bab2b…`, concluded offline, *"aucune requête émise, aucune observation créée, aucun débit"* |
| observations submitted | **4** |
| re-read as persisted | **4 / 4**, HTTP 200, `measurement_version` 3.8.0 |
| ceiling enforced by | **`qualify.py` itself** — `tools/qualify_e2.py` states its own `--max-billed` is *advisory to the probe*, and checks it after the spend |
| ceiling falsified first | lowered to 1 against a counting double → **1 call emitted, 3 phases refused** |
| resume falsified first | restarted against the journal → **0 resubmitted**, 3 remaining phases only |
| cost | **4 submissions made; computed cost 0,120 CHF at the declared tariff.** ⚠ The **amount billed has not been verified** |
| 🔴 cost read from the API | **none** — `cost` is absent from all four responses |

### 🔴 On "verify the applicable tariff before execution"

**It cannot be read, and that is now measured rather than inherited.** No
pricing route is reachable (`/v1/contracts`, `/v1/pricing`, `/v1/account`,
`/openapi.json` → 404) and all four responses carry **no `cost` field**; the
probe recorded `api_reported_cost = null` for each.

0,030 CHF is a **declared** unit price, consistent across three independent
places: the service-account reference sheet, the constant in
`tools/qualify_e2.py`, and 22 prior real runs of this library whose evidence
states *"No API response reports a cost."*

⚠ **So what is guaranteed is the count, not the francs.** Four were sent, four
is the hard stop. If the account's tier had changed, nothing reachable from
here would say so.

### One procedure corrected on the way

The reference sheet's own guard command passes the key as
`docker exec -e VAR="$KEY"`, which puts the secret in the **remote process
argv** — two paragraphs after the same sheet says *« jamais en argument de
commande »*. The key was passed on **stdin** instead, and
`docker exec -e VAR` (no value) made Docker read it from its own environment.
Same result, no secret in any `ps`.

## 5 bis. 🔴 Real Wazuh alerts — the second limitation, partly lifted

A `wazuh-logtest` run inside `wazuh/wazuh-manager:4.14.12`, on
`neomundi-ci-shared-01`, in a **throwaway container**: no host port published,
no systemd unit, container and image removed by a trap. The host was verified
afterwards to be **byte-for-byte as found** — 71 Go free, zero residue, no
`/var/ossec`, three services still active.

🔴 **The resource existed; the authorisation to install did not.** Every other
host was excluded for a named reason — production API, production Station,
*« Ne pas réaffecter la VM »*, another chantier's bench, a key not on this
workstation. `ubuntu` has passwordless sudo on the shared runner, so an
installation was *possible* and was deliberately not done.

| | |
|---|---|
| 🟢 confirmed | rule **5712** field for field against the fixture — level 10, `frequency: 8`, groups, MITRE, PCI/GDPR/NIST/TSC; and the composite rule fired on the **8th** event |
| 🟢 confirmed | a **level-0** decision generates no alert — 12 decisions, 11 alerts |
| 🟢 confirmed | **`5713` is a real Wazuh rule** (*sshd: Corrupted bytes on SSHD*) — the invented id is a genuine neighbour, now established from the engine |
| 🔴 corrected | a success after failures surfaces as rule **40112 at level 12**, not 5715 at level 3. The fixtures are **deliberately unchanged**: the protocol is frozen |
| ⚠ still open | `wazuh-logtest` prints a transcript, not an `alerts.json` document. Field values confirmed, serialisation not |

Full account, kept separate from both campaigns:
[`campaign/LAB_LOGTEST_RESULTS.md`](campaign/LAB_LOGTEST_RESULTS.md).

⚠ **One inaccuracy in the shared harness, reported rather than quietly
dropped.** The dry-run evidence file it wrote,
[`evidence/dry_run_20261230T132008Z.json`](evidence/dry_run_20261230T132008Z.json),
carries `"account": {"note": "service verification account; guard authorised
before this run"}`. That sentence is written unconditionally by
`tools/qualify_e2.py`. **In this run the guard was not executed** — it needs an
SSH session into the production container, and a dry run submits nothing, reads
no key and touches no account, so the claim has no referent here. The file is
committed as it was produced, with this note beside it; the tool should
condition that line on `--dry-run`, which is a change to the shared harness and
not to this integration.

## 5 ter. 🔴 What is still Sébastien's to decide

1. **The repeatability anomaly, and how far a next step can go.** ⚠ **6
   further observations can inform the diagnosis; they do not suffice to
   demonstrate a detection capability** — that would need a corpus with known
   ground truth, which this is not. The minimal protocol, with its conclusion
   criteria and its limits, is written and **not run**:
   [`docs/PROTOCOL_REPEATABILITY.md`](docs/PROTOCOL_REPEATABILITY.md); the
   anomaly is consigned in
   [`campaign/ANOMALY_REPEATABILITY_20261230.md`](campaign/ANOMALY_REPEATABILITY_20261230.md).
2. **An `alerts.json` emitted by a manager**, to close the serialisation gap:
   the same throwaway-container method, with `jsonout_output` enabled and the
   written file retrieved. No licence, no purchase; it needs a word on using
   the shared runner again, or a host of its own.

## 6. The blockage, measured rather than estimated

`wazuh-manager` 4.14.12 is a **639 MB** download installing to **1.21 GB** —
read from Wazuh's own apt `Packages` index (`Size: 639218456`,
`Installed-Size: 1213127`). The workstation had **1.7 GB free** on its system
volume, and Docker's daemon was not running. ~1.9 GB transient was needed.

The mission brief allowed a file-based integration provided it was designated
as such. It is designated as such in the README, in the architecture decision
and in the limitations, and it is never presented as a live connection.

## 7. The three sentences for 13 January

> **NeoMundi plugs in where a SOC puts an AI assistant in front of its Wazuh
> alerts, and measures that assistant — not Wazuh, whose detection is
> deterministic rule logic and needs no such measurement.**
>
> **On a controlled bench, our chain showed a triage assistant attributing to
> an alert a Wazuh rule identifier the alert did not contain — in six answers
> out of six, the three repetitions agreeing unanimously, the invented
> identifier among the values they agreed on.**
>
> **That is the point: the stability of the answers does not guarantee they are
> grounded in the alerts — every input, every prompt, every raw answer, every
> measured signal and the replay scripts are published so the result can be
> checked rather than believed.**

## 8. What must not be said

Wazuh is listed in France's SILL ([id 414](https://code.gouv.fr/sill/detail?id=414)).
Read from the catalogue's own JSON on 2026-12-30, that record declares **two
users** — one at Institut Laue-Langevin, one at CNRS — **zero referents**, **no
declared instance**, and has not been updated since **2023-09-08**.

🔴 It is **not** evidence of a deployment in any given ministry, **not** an
ANSSI qualification, and **not** a partnership between Wazuh and NeoMundi.
None has been sought and none exists.

🔴 And Wazuh is **not** an AI. Any sentence that implies NeoMundi measures
Wazuh's behaviour is false.

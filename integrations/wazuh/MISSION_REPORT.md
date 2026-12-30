# Mission report — Wazuh × NeoMundi, 2026-12-30

Classification: **PUBLIC**. Target: the institutional meeting of 13 January 2027.

---

## 1. What actually works

| | |
|---|---|
| Reading an exported Wazuh `alerts.json` | **works** — 101 offline tests, no key, no socket (asserted, not asserted-in-prose) |
| Building the exact prompt from an alert, versioned and hashed | **works** |
| Driving a real AI assistant on it | **works** — 12 real executions against a local `llama3.2:3b` |
| Nine deterministic grounding checks | **work**, and they caught two real defects |
| Linking alert → prompt → answer → checks → submission in one record | **works** |
| Building the NeoMundi post-hoc submission | **works** — built and recorded, **not sent** |
| **Recording a NeoMundi measurement** | **not done** — no spend authorisation (§5) |
| A running Wazuh instance producing the alerts | **not done** — measured reason (§6) |

## 2. Versions and commits

| | |
|---|---|
| Branch | `wazuh/e1-soc-assistant-20261230` |
| Base | `7afee48` (`origin/main`, PR #194) |
| Protocol frozen in | **`2bd7b2d`** — committed **before** any model call |
| Wazuh targeted | **4.14.12** (GPL-2.0). 5.0.0 released 2026-12-15, engine now AGPL-3.0-or-later, **not read** beyond its `LICENSE` |
| Wazuh artefacts pinned | index template + three ruleset files at `v4.14.12`, SHA-256 in `docs/PROVENANCE.md` |
| NeoMundi API | `measurement_version` **3.8.0**, read from `GET /v1/health` on 2026-12-30 — a reading of the API, not of a measurement this integration produced |
| NeoMundi SDK | 2.3.0, installed and importable; **no call made** |
| Model | `llama3.2:3b`, digest `a80c4f17acd55265feec403c7aef86be0c25983ab279d83f3bcd3abbcb5b8b72` (measured) |
| Campaign results | blob `15ebd18153d9184b9b86a5f4831cecf0ebc0196e` (`git hash-object`) |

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

### 🔴 Finding 4 — stability was perfect, including on the invented value

The three repetitions agreed unanimously on `VERDICT`, `RULE`, `SEVERITY` and
`SOURCE_IP`, with byte-identical token counts. One of those unanimous fields is
the invented rule id.

## 4. Limits

Every one of them is in [`LIMITATIONS.md`](LIMITATIONS.md). The three that bound
what can be said on 13 January:

1. **No Wazuh instance produced these alerts.** The documents conform to
   Wazuh's published schema and carry Wazuh's own rule metadata, but it is not
   claimed that Wazuh's decoders would emit exactly these documents from
   exactly those log lines.
2. **No NeoMundi observation was submitted**, so no NeoMundi signal appears in
   any result. The findings are deterministic comparisons.
3. **One small local model, one prompt, four inputs.** Nothing transfers to
   another model, and nothing here is about a production SOC, a security
   outcome, or compliance with any framework.

## 5. 🔴 The decision that is Sébastien's, with its exact figure

**Authorise the E2 run, or not.**

```bash
export NEOMUNDI_VERIFICATION_KEY=$(powershell.exe -NoProfile -Command \
  "[Environment]::GetEnvironmentVariable('NEOMUNDI_VERIFICATION_KEY','User')" | tr -d '\r\n')
# run the service account guard first, every time
python tools/qualify_e2.py wazuh --max-billed 4 \
    --authorised-by "Sebastien FAVRE" --budget-chf 0.15
```

| | |
|---|---|
| observations it would submit | **4** (the four real phases; the two refusal phases bill nothing) |
| cost | **4 × 0.030 = 0.120 CHF** |
| account | the service verification account, never a pilot account |
| already verified | the same probe ran in `--dry-run`: 4 submissions built, 2 refusals demonstrated, **0 billed, 0.00 CHF** |
| what it would add | real NeoMundi signals over this chain, each observation re-read from the API by `request_id`, and E2 |

`tools/qualify_e2.py` refuses to run without `--authorised-by` and
`--budget-chf`; this mission's brief said to spend nothing, so it was not run.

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

**Second decision, smaller:** a lab host with ~3 GB free would let
`wazuh-logtest` generate the alerts from controlled benign events and close
limitation §1. No licence, no subscription, one host.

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
> **On a controlled bench, our chain showed a triage assistant attributing a
> Wazuh rule identifier to an alert that did not contain it, in six answers out
> of six, while its latency, its cost and its output stability were perfectly
> steady — the three repetitions agreed unanimously on the invented value.**
>
> **That is the point: consistency is not grounding, and an observability
> dashboard cannot tell the difference — every input, every prompt, every raw
> answer and the replay script are published so the result can be checked
> rather than believed.**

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

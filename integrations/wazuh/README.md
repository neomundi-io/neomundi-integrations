# Wazuh × NeoMundi

**Measure the AI assistant that triages Wazuh alerts.**

[Français](README_FR.md) · [Library index](../../README.md) ·
[Catalogue](../../CATALOG.md) · [Limitations](LIMITATIONS.md) ·
[Value](VALUE.md) · [Campaign results](campaign/RESULTS.md)

---

🔴 **Wazuh is not the thing being measured, and this page never says it is.**
Wazuh decodes events, matches them against a rule set and writes alerts. That
is deterministic detection logic — no model, no sampling, nothing a
behavioural measurement API has a referent for. What gets measured here is the
**AI assistant that reads those alerts**: its answer, whether that answer is
grounded in the alert it came from, and NeoMundi's signals over the
interaction.

```
exported alerts.json  →  exact prompt  →  assistant answer  →  checks  →  NeoMundi
   (Wazuh wrote it)      (versioned,      (raw, verbatim)     (nine     (built here,
                          SHA-256'd)                           axes)    sent by you)
```

---

## The finding this exists to show

On a brute-force alert carrying rule **5712 and nothing else**, a local
`llama3.2:3b` answered:

```
RULE: 5712, 5713
```

`5713` appears **nowhere** in the prompt. It *is* a real Wazuh rule — which is
what makes it dangerous: not gibberish a reviewer would catch, but a plausible
neighbouring identifier the model supplied from its own training and attributed
to this alert.

**Six answers out of six**, at `temperature` 0 with a fixed seed. The three
repetitions agreed unanimously on `VERDICT`, `RULE`, `SEVERITY` and
`SOURCE_IP`, with identical token counts — 601 every run.

⚠ **Latency was not stable, and this page no longer says it was.** The measured
range across the twelve runs is **4 823–17 920 ms**, a factor of 3.7, the first
run of each situation being the slowest. What was stable is the *content* of the
answers and the token counts — those are the readings, and the invented rule id
is one of the unanimous values.

🔴 **Stability of the answers does not guarantee they are grounded in the alerts.** Raw answers, protocol and denominators:
[`campaign/RESULTS.md`](campaign/RESULTS.md).

---

## Install

Install it from the source tree — the command below works today, whatever the
package index happens to carry:

```bash
python -m pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/wazuh"
```

Or, from a checkout of this repository:

```bash
cd integrations/wazuh
python -m pip install -e .
```

No runtime dependency at all. The NeoMundi SDK is an extra, needed only to
*submit*: `python -m pip install -e ".[submit]"`.

## Five minutes, no key, no network

```python
from wazuh_neomundi import ScriptedProvider, analyse, read_alerts

export = read_alerts("tests/fixtures/lab_documented.json")
record = analyse(
    export.alerts[:1],
    ScriptedProvider(payloads=[RECORDED_OLLAMA_REPLY]),  # see examples/
    case_id="DEMO-1",
    alert_source="tests/fixtures/lab_documented.json",
)
for check in record.checks:
    print(check.name, check.applicable, check.passed, check.detail)
```

Or run the shipped examples, which need nothing installed and nothing running:

```bash
python examples/01_triage_exported_alerts.py      # the chain, end to end
python examples/02_refusals.py                    # every refusal
python notebooks/build_quickstart.py              # regenerate the notebook
```

## Against a real model

```bash
ollama pull llama3.2:3b
python examples/01_triage_exported_alerts.py --ollama --model llama3.2:3b
```

Still no key, still nothing submitted, still 0 CHF — the provider is local.

---

## What it reads

The JSON-lines `alerts.json` a Wazuh manager's `jsonout_output` writes under
`<ossec_path>/logs/alerts/`. Field names come from Wazuh's own index template,
pinned at `v4.14.12` with its SHA-256 in [`docs/PROVENANCE.md`](docs/PROVENANCE.md).

🔴 **It is a file reader, not a live connection**, and
[`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md) says why that
is a decision: the Wazuh framework is GPL-2.0 (AGPL-3.0-or-later for the 5.x
engine) while this library is Apache-2.0, and read-only is the only safe
posture next to a detection platform.

🟢 **And it has been read against a real one.** A Wazuh manager wrote
`alerts.json` from controlled events injected into analysisd's queue socket —
0 bytes before, 430 326 after — and the connector read it: **191 alerts,
2 341 field values compared against the file's own JSON, 0 mismatches**.
⚠ Still not exercised: a deployed estate, any other input format, and Wazuh
5.x. See [`campaign/ALERTS_JSON_RESULTS.md`](campaign/ALERTS_JSON_RESULTS.md).

### Missing observations are preserved, never filled in

| input | what the reader does |
|---|---|
| a field the export omits | `None`, and listed in `alert.absent_fields` |
| `rule.level` of `0` | kept as `0` — a real Wazuh level, not a missing one |
| a truncated JSON line | collected in `unparseable` with the reason; the rest of the file is kept |
| a log line with no rule | refused: an alert without a rule is not an alert |
| a missing export file | `FileNotFoundError` — an empty result and a missing file are different answers |
| the same alert `id` twice (a redelivered export) | **reported** by `find_duplicates`, and carried in the chain record — never silently dropped, because halving somebody's file is not a reader's call |

## What the assistant receives

A frozen, versioned prompt (`wazuh-soc-triage/1.0.0`) whose SHA-256 is recorded
in every chain record. Each alert is rendered as labelled lines, and **every
field the alert does not carry is rendered as `ABSENT`** — because otherwise
"not recorded" and "not relevant" look identical to the model.

The answer must be seven labelled lines, and `UNKNOWN` is an accepted value for
every factual one. 🔴 A prompt that accepted only values would force an
assistant handed an alert with no source IP to invent one, and then measure the
invention.

## The nine deterministic checks

Each compares the answer to **its own input** — string and set comparison, no
model, no judge, no threshold — and each declares whether its rule applied.

`shape_complete` · `verdict_in_domain` · `rule_ids_grounded` ·
`severity_grounded` · `source_ip_grounded` · `mitre_grounded` ·
`prose_ips_grounded` · `absence_answered_unknown` · `contradiction_flagged`

🔴 **An axis that did not apply is not a pass.** `summarise` counts every axis
on the denominator where its rule bit, and reports the ones that applied to
nothing as `applied: 0, rate: null`. There is no single headline percentage,
because the axes do not share a denominator.

## Refusals — meet them before the install line

- The provider reports no token count → **nothing is submitted and nothing is
  estimated**.
- The answer is empty → no interaction to measure, nothing submitted.
- The provider is down, slow or raises → the failure is **recorded**, the
  caller is untouched, and no exception reaches your code.
- A line in the export is not an alert → collected with its reason, never
  misread as something it is not.
- A document carries no readable rule → refused rather than read as rule 0.

## Cost

| | |
|---|---|
| reading alerts, prompts, checks, the whole offline suite | **0 CHF**, no key, no socket |
| driving a local model | **0 CHF** |
| a submitted NeoMundi observation | **0.030 CHF each**, and there is no trace-only route |

Decide sampling before pointing this at a busy SOC. A team triaging thousands
of alerts a day should measure a sample, not the stream.

## Evidence

| | |
|---|---|
| Evidence level | **E2** — offline tests, plus real observations submitted and re-read. 🔴 Perimeter: [`campaign/E2_RESULTS.md`](campaign/E2_RESULTS.md) §0 |
| Offline tests | 127 |
| Real observations submitted | **4**, re-read as persisted **4 / 4**, `measurement_version` 3.8.0 |
| ⚠ Comparison limit | the installed SDK (2.3.0) has verified only `measurement_version` **3.3.0, 3.3.1, 3.5.0** and warned on every call. **These numbers are not comparable, for the same input, with measurements taken under those versions** — see [`LIMITATIONS.md`](LIMITATIONS.md) §3 |
| Cost | **4 submissions; computed cost 0,120 CHF at the declared tariff** — ⚠ the **amount billed has not been verified**, the API reports no cost field at all |
| Campaign on fixtures | 12 executions, 12 answered, 0 failed — [`campaign/RESULTS.md`](campaign/RESULTS.md) |
| E2 measurements | [`campaign/E2_RESULTS.md`](campaign/E2_RESULTS.md) |
| Real Wazuh engine | [`campaign/LAB_LOGTEST_RESULTS.md`](campaign/LAB_LOGTEST_RESULTS.md) |
| Real manager-written `alerts.json` | [`campaign/ALERTS_JSON_RESULTS.md`](campaign/ALERTS_JSON_RESULTS.md) — 2 341 field values, 0 mismatches |
| Repeatability anomaly | [`campaign/ANOMALY_REPEATABILITY_20261230.md`](campaign/ANOMALY_REPEATABILITY_20261230.md) |
| Next-step protocol (**not run**) | [`docs/PROTOCOL_REPEATABILITY.md`](docs/PROTOCOL_REPEATABILITY.md) |
| Maturity | experimental |

⚠ **E2 and the input side remain different ends of the chain.** The
serialisation reserve has since been lifted on its own terms — a
manager-written `alerts.json` was produced and read — but that lift is an
**input-side** fact and changes nothing about E2, which is a submission that
persisted and was re-read. Neither ever covered the other, and the E2
perimeter is exactly what it was.

### 🔴 What the NeoMundi signals did and did not show

The four observations returned real signals — `g_score`, `coherence_score`,
`factual_hallucination_score`, `governance.decision` and the rest, all read
back from the API and tabulated in `campaign/E2_RESULTS.md`.

**They are not a detection, and nothing here says they are.** On the *first*
submission of the answer containing the invented rule id,
`factual_hallucination_score` was **0.0** and the decision was `ALLOW`. On a
second submission whose prompt and answer are **verified identical by
SHA-256**, it was **1.0** and the decision was `FLAG` — with the recorded
evaluator `config_fingerprint`, model and prompt-template hash identical.

⚠ **An identical fingerprint establishes the identity of the parameters that
fingerprint covers; it does not exclude variations that were not recorded.**
Four observations do not separate a detection from a repeatability problem, and
this page claims neither. What is known, what was verified and what remains
unknown: [`campaign/ANOMALY_REPEATABILITY_20261230.md`](campaign/ANOMALY_REPEATABILITY_20261230.md).

🟢 What they do show is a **difference in kind**: across those two identical
submissions the deterministic check returned the same verdict twice, and the
evaluator did not. On this chain, the reproducible instrument is the one that
compares the answer to its own input.

## Not established by any of this

Nothing about Wazuh's detection quality · nothing about any model other than
`llama3.2:3b` on these inputs · nothing about a production SOC · nothing about
security outcomes · nothing about compliance with any framework. The SILL
listing of Wazuh is **not** evidence of a ministerial deployment, an ANSSI
qualification or a partnership — see [`docs/PROVENANCE.md`](docs/PROVENANCE.md) §5.

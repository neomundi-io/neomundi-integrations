<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Palo Alto AI Access Security × NeoMundi — Shadow AI network discovery

**Reads Palo Alto's own Strata Logging Service "AI Conversation Log" (metadata only), classifies destination domains, and qualifies the result against a configurable policy and against Palo Alto's own Sanctioned/Unsanctioned/Tolerated verdict — entirely locally, zero NeoMundi API calls.**

**[What this is](#what-this-is)** · **[What it is not](#what-it-is-not)** · **[Architecture decision](docs/ARCHITECTURE_DECISION.md)** · **[Limitations](LIMITATIONS.md)** · **[Status](#honest-status)**

</div>

---

🔴 **This connector never reads `content` or `content_extracted`, even though both exist in Palo Alto's real schema and carry real prompt/response text.** Reading them would require Palo Alto's own SSL decryption of users' traffic — crossing the same line this catalogue's backlog ([`neomundi-team` issue #20](https://github.com/neomundi-io/neomundi-team/issues/20)) draws for every candidate: no decryption of private conversations. This is a refusal by design, not a technical limit — see [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §1 and the dedicated test proving it (`tests/test_parser.py::test_never_reads_content_fields_even_when_present`).

🟢 **What this connector *does* surface that none of this catalogue's other Shadow AI connectors can**: Palo Alto's own DLP match verdict (`verdict`) and its own app governance classification (`app_classification`: Sanctioned/Unsanctioned/Tolerated) — both derived labels Palo Alto's platform computed, never content. `RiskQualifier` cross-checks these against this connector's own `AccessPolicy`, surfacing where the two disagree.

## What this is

A reader of a downloaded Strata Logging Service "AI Conversation Log" batch file (NDJSON, optionally gzipped). Each line is parsed (`parser.py`) into metadata fields only — timestamps, `user_id` (email), the destination API URL, `conversation_id`, Palo Alto's own `verdict`/`app_classification`/`prompt_intents`/`prompt_topics` — classified against a versioned reference list of known AI-service domains (the same list `squid` and `cloudflare-one` use), and qualified against a caller-supplied allow-list into a `RiskReport`.

## What it is not

- **Not a reader of conversation content.** `content`/`content_extracted` exist in the real schema; this package never parses them, by design — see [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Not a measurement of an AI interaction.** It never calls `neomundi.NeoMundiClient`, at any evidence level — `govern()` requires a real `token_count`, which this schema does not report either (a second, independent reason, not contingent on the content refusal above). See [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §2.
- **Not a Strata Logging Service consumer.** This connector does not fetch batches from Cortex Data Lake itself — it reads a file already exported by the caller's own tooling.
- **Not a verdict on authorization.** A domain absent from the configured `AccessPolicy` is reported `unauthorized`-against-that-policy, meaning "not reviewed", never "a violation" — independent of what Palo Alto's own `app_classification` says, though the two are compared.
- **Not an audit of Microsoft Defender for Cloud Apps or Netskope.** Those remain documented elsewhere in this backlog, not built.

## Install

Evidence level **E1** — see [Honest status](#honest-status).

```bash
pip install palo-alto-ai-access-neomundi
```

For a source installation, use this command instead.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/palo-alto-ai-access"
```

## Quickstart

```python
from palo_alto_ai_access_neomundi import AIdomainClassifier, AccessPolicy, scan_file

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # your real policy

result = scan_file(
    "ai_conversation_log_20261225.ndjson.gz",  # a downloaded Strata Logging Service export
    classifier=classifier,
    policy=policy,
)

for row in result.report.unauthorized:
    flag = " <- disagrees with Palo Alto" if row.disagrees_with_palo_alto else ""
    print(
        f"{row.vendor:12s} {row.domain:20s} {row.event_count:3d} events, "
        f"{row.distinct_users} user(s), {row.dlp_matched_count} DLP match(es){flag}"
    )
```

🟢 **Runs with no key, no network socket opened, on a bundled synthetic
sample batch** — see
[examples/01_scan_sample_log.py](examples/01_scan_sample_log.py), and
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb) for the same walk,
reproducible end to end.

## Refusals

| Situation | What happens |
|---|---|
| A line carries `content`/`content_extracted` | Never read, never surfaced anywhere — not a filter applied to output, a field this module never parses at all |
| A line is not valid JSON, or is missing `time_generated`/`action.value` | Collected in `ScanResult.unparseable`, skipped — never crashes the caller |
| A destination domain matches no entry in the reference list | Not an event, not an error — the reference list is declared best-effort |
| A row cannot be submitted to the NeoMundi measurement API | `govern()` requires a real `token_count` this schema never reports — no submission is ever attempted, at any evidence level |

## What it costs

**Nothing to run this connector itself.** Getting the AI Conversation Log export in the first place requires a Strata Logging Service subscription plus an AI Access Security license (or an equivalent bundle) — not independently verified against Palo Alto's own pricing documentation. No Palo Alto account was created and no fee was paid to build or test this connector — only synthetic, locally-fabricated batch files were used.

## Honest status

| | |
|---|---|
| Offline test suite | 42 tests, green, no key, no network socket opened (asserted directly, see `tests/test_pipeline.py`) |
| Real execution against a live Palo Alto tenant | None yet — would require costing the licensing stack first |
| Evidence level | **E1** |
| Maturity | experimental |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from
anything this connector produces.

## License

Apache-2.0. See [../../LICENSE](../../LICENSE).

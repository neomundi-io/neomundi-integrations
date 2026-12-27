<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Netskope × NeoMundi — Shadow AI network discovery

**Reads Netskope's own general REST API v2 cloud-app visibility events (metadata only), classifies destination domains, and qualifies the result against a configurable policy — entirely locally, zero NeoMundi API calls.**

**[What this is](#what-this-is)** · **[What it is not](#what-it-is-not)** · **[Architecture decision](docs/ARCHITECTURE_DECISION.md)** · **[Limitations](LIMITATIONS.md)** · **[Status](#honest-status)**

</div>

---

🔴 **This connector deliberately targets Netskope's general cloud-app visibility event schema, not Netskope's own AI-specific classification feature.** Netskope also markets a dedicated AI-API Security / SkopeAI surface; its field shape was not independently confirmed against a primary source in this session, so this connector classifies general event traffic against the same `ai_domains.yaml` reference list this catalogue's other connectors already use, rather than build against an unconfirmed schema. See [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §1.

🟢 **What this connector *does* surface that `cloudflare-one` and `palo-alto-ai-access` cannot**: real byte volume (`numbytes`/`client_bytes`/`server_bytes`) — the same genuine advantage `defender-cloud-apps` has, at the per-event level rather than a whole-period aggregate.

## What this is

A reader of one flattened Netskope event export (NDJSON, optionally gzipped) — one JSON object per line, each already unwrapped from Netskope's own paginated API response by the caller's own tooling. Each line is parsed (`parser.py`) into metadata fields only — `timestamp`, `user`, `device`, `app`, `domain`/`url`, `numbytes`/`client_bytes`/`server_bytes`, `appcategory`, `ccl`, `action`, `activity` — classified against the same versioned reference list of known AI-service domains used by `squid`/`cloudflare-one`/`palo-alto-ai-access`/`defender-cloud-apps`, and qualified against a caller-supplied allow-list into a `RiskReport`.

## What it is not

- **Not a reader of Netskope's own AI-specific classification feature.** See the 🔴 note above and [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §1.
- **Not a measurement of an AI interaction.** It never calls `neomundi.NeoMundiClient`, at any evidence level — `govern()` requires a real `token_count`, which this schema does not report. See [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §2.
- **Not a Netskope REST API client.** This connector does not call Netskope's API itself, and does not define or assume its pagination envelope — it reads one already-flattened JSON object per line, produced by the caller's own tooling. See [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Not an interpreter of Netskope's own `ccl` ("Cloud Confidence Level").** Surfaced as a raw pass-through field, never compared against this connector's own policy the way `palo-alto-ai-access`/`defender-cloud-apps` cross-check a governance verdict — see [LIMITATIONS.md](LIMITATIONS.md) #2.
- **Not a verdict on authorization.** A domain absent from the configured `AccessPolicy` is reported `unauthorized`-against-that-policy, meaning "not reviewed", never "a violation".

## Install

Evidence level **E1** — see [Honest status](#honest-status).

```bash
pip install netskope-neomundi
```

For a source installation, use this command instead.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/netskope"
```

## Quickstart

```python
from netskope_neomundi import AIdomainClassifier, AccessPolicy, scan_file

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # your real policy

result = scan_file(
    "netskope_events_20261225.ndjson.gz",  # a flattened export of Netskope's own events API
    classifier=classifier,
    policy=policy,
)

for row in result.report.unauthorized:
    print(
        f"{row.vendor:12s} {row.domain:20s} {row.event_count:3d} events, "
        f"{row.distinct_users} user(s), {row.total_bytes} bytes"
    )
```

🟢 **Runs with no key, no network socket opened, on a bundled synthetic
sample log** — see
[examples/01_scan_sample_log.py](examples/01_scan_sample_log.py), and
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb) for the same walk,
reproducible end to end.

## Refusals

| Situation | What happens |
|---|---|
| A line is not valid JSON, or is missing `timestamp` | Collected in `ScanResult.unparseable`, skipped — never crashes the caller |
| A destination domain matches no entry in the reference list | Not an event, not an error — the reference list is declared best-effort |
| `numbytes`/`client_bytes`/`server_bytes` is absent | `None`, never `0` — this connector never invents a byte count Netskope did not report |
| A vendor cannot be submitted to the NeoMundi measurement API | `govern()` requires a real `token_count` this schema never reports — no submission is ever attempted, at any evidence level |

## What it costs

**Nothing to run this connector itself.** Obtaining the events export in the first place requires a Netskope tenant with the general Events/Alerts REST API v2 enabled — not independently verified against Netskope's own pricing documentation. No Netskope account was created and no fee was paid to build or test this connector — only synthetic, locally-fabricated event files were used.

## Honest status

| | |
|---|---|
| Offline test suite | green, no key, no network socket opened (asserted directly, see `tests/test_pipeline.py`) |
| Real execution against a live Netskope tenant | None yet — would require provisioning a tenant first |
| Evidence level | **E1** |
| Maturity | experimental |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from
anything this connector produces.

## License

Apache-2.0. See [../../LICENSE](../../LICENSE).

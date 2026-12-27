<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Microsoft Defender for Cloud Apps × NeoMundi — Shadow AI discovery

**Reads Microsoft's own Cloud App Discovery aggregated report (metadata only), classifies each discovered app's domains, and qualifies the result against a configurable policy and against Microsoft's own `"Sanctioned"` tag — entirely locally, zero NeoMundi API calls.**

**[What this is](#what-this-is)** · **[What it is not](#what-it-is-not)** · **[Architecture decision](docs/ARCHITECTURE_DECISION.md)** · **[Limitations](LIMITATIONS.md)** · **[Status](#honest-status)**

</div>

---

🔴 **This connector's data is structurally different from this catalogue's other three Shadow AI connectors (`squid`, `cloudflare-one`, `palo-alto-ai-access`).** Those three read a per-event log. Defender for Cloud Apps' `aggregatedAppsDetails` call instead returns **one row per discovered app, pre-aggregated by Microsoft over an entire reporting period** (`P7D`/`P30D`/`P90D`) — there is no per-event timestamp to read, and `user_count` is a **count** of distinct users Microsoft saw, never a set of identities. See [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §1.

🟢 **What this connector *does* surface that none of this catalogue's other Shadow AI connectors can**: real byte volume (`upload_bytes`/`download_bytes`) and a risk score, both computed by Microsoft's own platform — neither `cloudflare-one` nor `palo-alto-ai-access` has a byte-count field anywhere in their real schema (see their own LIMITATIONS.md). `RiskQualifier` surfaces these per vendor, cross-checked against Microsoft's own `"Sanctioned"` tag.

## What this is

A reader of one Microsoft Graph `aggregatedAppsDetails` response (or an equivalent exported JSON file) — Microsoft's own Cloud App Discovery feature, fed from a network-traffic log upload (firewall/proxy export) the caller's own tenant already configured. Each discovered app (`parser.py`) is parsed into metadata fields only — `riskScore`, `transactionCount`, `ipAddressCount`, `userCount`, `lastSeenDateTime`, `domains`, `category`, `tags`, and (when present) `uploadNetworkTrafficInBytes`/`downloadNetworkTrafficInBytes` — classified against the same versioned reference list of known AI-service domains used by `squid`/`cloudflare-one`/`palo-alto-ai-access`, and qualified against a caller-supplied allow-list into a `RiskReport`, grouped by vendor.

## What it is not

- **Not a per-event log.** Every row is Microsoft's own pre-aggregate over a whole reporting window — there is no network-connection-level record to read here, and this connector does not pretend otherwise. See [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Not a source of real user identity.** `userCount` is a count; this package never claims to report who used an app. See [LIMITATIONS.md](LIMITATIONS.md) #2.
- **Not a measurement of an AI interaction.** It never calls `neomundi.NeoMundiClient`, at any evidence level — `govern()` requires a real `token_count`, which this schema does not report anywhere. See [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §2.
- **Not a Microsoft Graph API client.** This connector does not call Microsoft Graph itself — it reads a JSON document the caller's own tooling already fetched.
- **Not a verdict on authorization.** A vendor absent from the configured `AccessPolicy` is reported `unauthorized`-against-that-policy, meaning "not reviewed", never "a violation" — independent of what Microsoft's own `tags` says, though the two are compared.
- **Not a full enumeration of Defender for Cloud Apps' tag values.** Only the literal `"Sanctioned"` tag is confirmed against Microsoft's own reference example in this session — see [LIMITATIONS.md](LIMITATIONS.md) #3.

## Install

Evidence level **E1** — see [Honest status](#honest-status).

```bash
pip install defender-cloud-apps-neomundi
```

For a source installation, use this command instead.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/defender-cloud-apps"
```

## Quickstart

```python
from defender_cloud_apps_neomundi import AIdomainClassifier, AccessPolicy, scan_file

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # your real policy

result = scan_file(
    "aggregated_apps_details_p30d.json",  # a saved Graph API aggregatedAppsDetails response
    classifier=classifier,
    policy=policy,
)

for row in result.report.unauthorized:
    flag = " <- disagrees with Defender" if row.disagrees_with_defender else ""
    print(
        f"{row.vendor:12s} {row.app_count:3d} app(s), {row.transaction_count} transaction(s), "
        f"{row.user_count_sum} user-count(sum), risk {row.max_risk_score}{flag}"
    )
```

🟢 **Runs with no key, no network socket opened, on a bundled synthetic
sample report** — see
[examples/01_scan_sample_report.py](examples/01_scan_sample_report.py), and
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb) for the same walk,
reproducible end to end.

## Refusals

| Situation | What happens |
|---|---|
| A row is missing a required field (`id`, `displayName`, `riskScore`, …) | Collected in `ScanResult.unparseable`, skipped — never crashes the caller |
| No domain of a discovered app matches the reference list | Not an app, not an error — the reference list is declared best-effort |
| `uploadNetworkTrafficInBytes`/`downloadNetworkTrafficInBytes` is absent | `None`, never `0` — this connector never invents a byte count Microsoft did not report |
| A vendor cannot be submitted to the NeoMundi measurement API | `govern()` requires a real `token_count` this schema never reports — no submission is ever attempted, at any evidence level |

## What it costs

**Nothing to run this connector itself.** Obtaining the `aggregatedAppsDetails` export in the first place requires a Microsoft Defender for Cloud Apps license and `CloudApp-Discovery.Read.All` Graph permission — not independently verified against Microsoft's own pricing documentation. No Microsoft tenant was created and no fee was paid to build or test this connector — only synthetic, locally-fabricated report files were used.

## Honest status

| | |
|---|---|
| Offline test suite | green, no key, no network socket opened (asserted directly, see `tests/test_pipeline.py`) |
| Real execution against a live Microsoft tenant | None yet — would require provisioning the licensing stack first |
| Evidence level | **E1** |
| Maturity | experimental |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from
anything this connector produces.

## License

Apache-2.0. See [../../LICENSE](../../LICENSE).

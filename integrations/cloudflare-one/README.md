<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Cloudflare One × NeoMundi — Shadow AI network discovery

**Reads Cloudflare Gateway's own `gateway_http`/`gateway_network` Logpush datasets, classifies destination domains against a versioned list of known AI-service domains, and qualifies the result against a configurable access policy — entirely locally, zero NeoMundi API calls.**

**[What this is](#what-this-is)** · **[What it is not](#what-it-is-not)** · **[Architecture decision](docs/ARCHITECTURE_DECISION.md)** · **[Limitations](LIMITATIONS.md)** · **[Status](#honest-status)**

</div>

---

🟢 **Real per-record user attribution, unlike this catalogue's `squid` connector.** Both Logpush datasets this connector reads carry `Email`/`UserID`/`DeviceID` on every record, via Cloudflare's own WARP + identity-provider enrollment — confirmed by reading Cloudflare's own field-reference documentation directly, not assumed. This is the second connector in [`neomundi-team` issue #20](https://github.com/neomundi-io/neomundi-team/issues/20) ("Shadow AI — 5 pistes d'intégration de sécurité"), built after auditing it as the stronger GTM candidate between the two investigated (Microsoft Defender for Cloud Apps and Cloudflare One) — see [neomundi-technical-architecture#475](https://github.com/neomundi-io/neomundi-technical-architecture/pull/475).

## What this is

A read-only reader of a downloaded Cloudflare Logpush batch file (NDJSON, optionally gzipped) for either the `gateway_http` or `gateway_network` dataset — a Logpush job is configured for exactly one dataset, so the caller names which one, never guessed. Each line is parsed (`parser.py`), its destination domain extracted (`HTTPHost`/`URL` for HTTP records, `SNI`/`ResolvedFQDN` for network records — never a path or content), classified against a versioned reference list of known AI-service domains (`AIdomainClassifier`, the same list used by this catalogue's `squid` connector), and qualified against a caller-supplied allow-list (`RiskQualifier`/`AccessPolicy`) into a `RiskReport`.

## What it is not

- **Not a measurement of an AI interaction.** It never calls
  `neomundi.NeoMundiClient`, at any evidence level — `govern()` requires a
  real `token_count`, which neither Logpush dataset carries, and there is
  no trace-only route. See
  [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) and
  [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Not a Logpush consumer.** This connector does not fetch batches from
  R2/S3/Splunk/etc itself — it reads a file already downloaded by the
  caller's own Logpush delivery setup, same division of responsibility as
  `squid`'s tailer not fetching `access.log` from a remote host.
- **Not a byte-volume signal.** Neither `gateway_http` nor
  `gateway_network`'s documented schema carries a total byte-count field
  for a request/session — see [LIMITATIONS.md](LIMITATIONS.md) #2. This
  is a real finding, not an oversight.
- **Not a verdict on authorization.** A domain absent from the configured
  `AccessPolicy` is reported `unauthorized`-against-that-policy, which
  means "not reviewed", never "a violation".
- **Not an audit of Microsoft Defender for Cloud Apps, Netskope, or Palo
  Alto AI Access Security.** Those remain outside this connector's scope.

## Install

Evidence level **E1** — see [Honest status](#honest-status).

```bash
pip install cloudflare-one-neomundi
```

For a source installation, use this command instead.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/cloudflare-one"
```

## Quickstart

```python
from cloudflare_one_neomundi import AIdomainClassifier, AccessPolicy, scan_file
from cloudflare_one_neomundi.dedup_store import FileDedupStore

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # your real policy

result = scan_file(
    "gateway_http_20261225T0900Z.log.gz",  # a downloaded Logpush batch
    dataset="http",
    classifier=classifier,
    policy=policy,
    dedup_store=FileDedupStore("cloudflare_one_neomundi_dedup.json"),  # survives a restart
)

for row in result.report.unauthorized:
    print(
        f"{row.vendor:24s} {row.domain:35s} {row.event_count:4d} events, "
        f"{row.distinct_users} user(s), {row.distinct_devices} device(s)"
    )
```

🟢 **Runs with no key, no network socket opened, on bundled synthetic
sample batches** — see
[examples/01_scan_sample_logs.py](examples/01_scan_sample_logs.py), and
[notebooks/quickstart.ipynb](notebooks/quickstart.ipynb) for the same walk,
reproducible end to end.

## Refusals

| Situation | What happens |
|---|---|
| A batch file does not exist at the given path | `FileNotFoundError`, raised immediately — no silent empty result |
| A line is not valid JSON, or is missing `Datetime`/`Action`/`HTTPMethod` | Collected in `ScanResult.unparseable`, skipped — never crashes the caller |
| The same `RequestID`/`SessionID` is seen twice (a redelivered batch) | Skipped, counted in `ScanResult.duplicates_skipped` — never double-counted in the risk report |
| A destination domain matches no entry in the reference list | Not an event, not an error — the reference list is declared best-effort |
| Any step would require reading content beyond the destination domain | Not attempted — domain is the ceiling, by design |

## What it costs

**Nothing to run this connector itself** — it never opens a network
socket and never calls the NeoMundi API. **Getting the Logpush batch
files in the first place may not be free**: most Zero Trust Logpush
datasets require a paid Cloudflare Zero Trust plan (confirmed from
Cloudflare's own documentation; the exact tier threshold was not
independently verified — see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)). No
Cloudflare account was created and no fee was paid to build or test this
connector — only synthetic, locally-fabricated batch files were used.

## Honest status

| | |
|---|---|
| Offline test suite | 55 tests, green, no key, no network socket opened (asserted directly, see `tests/test_pipeline.py`) |
| Real execution against a live Cloudflare One account | None yet — would require costing the Zero Trust plan tier first, per `neomundi-team#20`'s "chiffrer avant toute qualification payante" rule |
| Evidence level | **E1** |
| Maturity | experimental |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from
anything this connector produces.

## License

Apache-2.0. See [../../LICENSE](../../LICENSE).

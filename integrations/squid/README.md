<div align="center">

[![English](https://img.shields.io/badge/EN-English-2563eb?style=flat-square)](README.md) · [![Français](https://img.shields.io/badge/FR-Fran%C3%A7ais-6b7280?style=flat-square)](README_FR.md)

# Squid × NeoMundi — Shadow AI network discovery

**Reads Squid's own `access.log`, classifies destination domains against a versioned list of known AI-service domains, and qualifies the result against a configurable access policy — entirely locally, zero NeoMundi API calls.**

**[What this is](#what-this-is)** · **[What it is not](#what-it-is-not)** · **[Architecture decision](docs/ARCHITECTURE_DECISION.md)** · **[Limitations](LIMITATIONS.md)** · **[Status](#honest-status)**

</div>

---

🔴 **This connector never sees content.** Squid, run without `ssl_bump`
(never assumed enabled here — see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md)), only ever
exposes the destination *domain* of an HTTPS connection, never a path,
header or body. Everything this package produces is a network-level
**discovery and risk-qualification** signal, never a claim about what was
said to an AI vendor. This is step 2 of
[`neomundi-team` issue #20](https://github.com/neomundi-io/neomundi-team/issues/20)
("Shadow AI — 5 pistes d'intégration de sécurité"): Squid, audited and
built; the other four candidates remain "à étudier" and are not built
here.

## What this is

A read-only, external tailer over Squid's `access.log`
(`AccessLogTailer`), parsing its native logformat (ten fields: timestamp,
elapsed time, client address, result/status, bytes, method, URL,
identity, hierarchy, content-type — see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §2 for the
exact citation), extracting the destination domain only
(`parser.extract_domain`), classifying it against a versioned reference
list of known AI-service domains (`AIdomainClassifier`, backed by
[`src/squid_neomundi/data/ai_domains.yaml`](src/squid_neomundi/data/ai_domains.yaml)),
and qualifying the result against a caller-supplied allow-list
(`RiskQualifier` / `AccessPolicy`) into a `RiskReport` split into
`authorized` / `unauthorized` vendor summaries.

## What it is not

- **Not a measurement of an AI interaction.** It never calls
  `neomundi.NeoMundiClient`, at any evidence level — `govern()` requires a
  real `token_count`, which Squid's access log structurally never
  carries, and there is no trace-only route. See
  [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §3 and
  [LIMITATIONS.md](LIMITATIONS.md) #1.
- **Not a modification of Squid.** No Squid configuration or code is
  touched; this is an external, read-only reader of one log file.
- **Not a content inspector.** No TLS interception, no `ssl_bump`, no
  decryption of any kind — see the non-negotiable in issue #20.
- **Not a verdict on authorization.** A domain absent from the configured
  `AccessPolicy` is reported `unauthorized`-against-that-policy, which
  means "not reviewed", never "a violation" — see
  [LIMITATIONS.md](LIMITATIONS.md) #3.
- **Not an audit of Microsoft Defender for Cloud Apps, Cloudflare One,
  Netskope, or Palo Alto AI Access Security.** Those remain "à étudier"
  per issue #20; nothing here builds or claims anything about them.

## Install

Evidence level **E1** — see [Honest status](#honest-status).

```bash
pip install squid-neomundi
```

For a source installation, use this command instead.

```bash
pip install "git+https://github.com/neomundi-io/neomundi-integrations.git@main#subdirectory=integrations/squid"
```

## Quickstart

```python
from squid_neomundi import AIdomainClassifier, AccessPolicy, scan_once
from squid_neomundi.cursor_store import FileCursorStore

classifier = AIdomainClassifier.from_default_list()
policy = AccessPolicy(allowed_domains=frozenset({"api.openai.com"}))  # your real policy

result = scan_once(
    "/var/log/squid/access.log",
    classifier=classifier,
    policy=policy,
    cursor_store=FileCursorStore("squid_neomundi_cursor.json"),  # survives a restart
)

for row in result.report.unauthorized:
    print(
        f"{row.vendor:24s} {row.domain:35s} {row.event_count:4d} events, "
        f"{row.distinct_clients} client(s), first seen {row.first_seen}"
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
| `access.log` does not exist at the given path | `FileNotFoundError`, raised immediately — no silent empty result |
| A log line does not match Squid's native format | Collected in `TailResult.unparseable`, skipped — never crashes the caller, never misreads it as something it is not |
| The log file was rotated (identity changed, or now shorter than the stored cursor) | Detected (`TailResult.rotation_detected`); tailing restarts from the top of the new file rather than replaying a stale offset into unrelated bytes |
| A destination domain matches no entry in the reference list | Not an event, not an error — the reference list is declared best-effort, see [LIMITATIONS.md](LIMITATIONS.md) #2 |
| Any step would require decrypting TLS content to classify more precisely (e.g. by path) | Not attempted — domain is the ceiling, by design, never worked around |

## What it costs

**Nothing.** This connector never opens a network socket and never calls
the NeoMundi API — see
[docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §3. There
is no sampling policy to configure because there is no billed call to
sample.

## Honest status

| | |
|---|---|
| Offline test suite | 54 tests, green, no key, no network socket opened (asserted directly, see `tests/test_pipeline.py`) |
| Real execution against a live Squid instance | None yet — not reachable through this design, see [docs/ARCHITECTURE_DECISION.md](docs/ARCHITECTURE_DECISION.md) §3 |
| Evidence level | **E1** |
| Maturity | experimental |

Read [LIMITATIONS.md](LIMITATIONS.md) before drawing a conclusion from
anything this connector produces.

## License

Apache-2.0. See [../../LICENSE](../../LICENSE).

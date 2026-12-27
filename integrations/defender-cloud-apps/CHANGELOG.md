# Changelog

Published [defender-cloud-apps-neomundi 0.1.0](https://pypi.org/project/defender-cloud-apps-neomundi/0.1.0/) on 2026-12-27.

All notable changes to this package are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions
follow SemVer, independent of every other integration in this catalogue.

## 0.1.1

Correct the PyPI installation instructions. The package is available with `pip install defender-cloud-apps-neomundi`. No runtime changes.

## [0.1.0] — 2026-12-25

### Added

- First release. `defender_cloud_apps_neomundi`: a reader of Microsoft
  Defender for Cloud Apps' own Cloud App Discovery aggregated report
  (`aggregatedAppsDetails`), metadata fields only, classifying each
  discovered app's domains against the same versioned reference list
  `squid`/`cloudflare-one`/`palo-alto-ai-access` use (ported, not
  imported), qualified against a configurable `AccessPolicy` allow-list
  and cross-checked against Microsoft's own `"Sanctioned"` tag.
- Evidence level **E1**: 54 offline tests, no key, no cost, no network
  socket opened at any point (asserted by a dedicated test).
- 🔴 **Structurally different data shape from the rest of this
  catalogue's Shadow AI backlog**: Microsoft's own API returns one row
  per discovered app, pre-aggregated over a whole reporting period —
  there is no per-event log to read here at all, and `user_count` is a
  count, never a set of identities. See LIMITATIONS.md #1-2.
- 🟢 **A genuine new capability in this catalogue**: real byte volume
  (`upload_bytes_total`/`download_bytes_total`) per vendor — neither
  `cloudflare-one` nor `palo-alto-ai-access` has a byte-count field
  anywhere in their real schema.
- `VendorSummary.disagrees_with_defender`: cross-checks this
  connector's own policy against Microsoft's own `"Sanctioned"` tag,
  one-directionally by construction — see LIMITATIONS.md #3 for why.
- Still **no** call to `neomundi.NeoMundiClient` anywhere in this
  package: `govern()` requires a real `token_count`, which this schema
  does not report, and which this schema's aggregate-only shape has no
  concept of to begin with.

# Changelog

Published [netskope-neomundi 0.1.0](https://pypi.org/project/netskope-neomundi/0.1.0/) on 2026-12-27.

All notable changes to this package are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions
follow SemVer, independent of every other integration in this catalogue.

## 0.1.1

Correct the PyPI installation instructions. The package is available with `pip install netskope-neomundi`. No runtime changes.

## [0.1.0] — 2026-12-25

### Added

- First release. `netskope_neomundi`: a reader of one flattened
  Netskope general REST API v2 event export (NDJSON, optionally
  gzipped), metadata fields only, classifying destination domains
  against the same versioned reference list
  `squid`/`cloudflare-one`/`palo-alto-ai-access`/`defender-cloud-apps`
  use (ported, not imported), qualified against a configurable
  `AccessPolicy` allow-list.
- Evidence level **E1**: 39 offline tests, green, no key, no cost, no
  network socket opened at any point (asserted by a dedicated test).
- 🔴 **Deliberately targets Netskope's general event schema, never its
  own AI-specific classification feature** — that feature's field
  shape was not independently confirmed against a primary source in
  this session. See LIMITATIONS.md #3.
- 🟢 **A genuine new capability in this catalogue**: real per-event
  byte volume (`numbytes`/`client_bytes`/`server_bytes`), summed into
  `VendorSummary.total_bytes` — `defender-cloud-apps` has byte volume
  too, but only as a whole-reporting-period aggregate; this connector
  ties it to individual events, users and devices.
- Still **no** call to `neomundi.NeoMundiClient` anywhere in this
  package: `govern()` requires a real `token_count`, which this schema
  does not report.

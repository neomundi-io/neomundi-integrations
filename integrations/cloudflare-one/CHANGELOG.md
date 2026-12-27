# Changelog

Published [cloudflare-one-neomundi 0.1.0](https://pypi.org/project/cloudflare-one-neomundi/0.1.0/) on 2026-12-27.

All notable changes to this package are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions
follow SemVer, independent of every other integration in this catalogue
(see `../../CONTRIBUTING.md` → Versioning and release).

## 0.1.1

Correct the PyPI installation instructions. The package is available with `pip install cloudflare-one-neomundi`. No runtime changes.

## [0.1.0] — 2026-12-25

### Added

- First release. `cloudflare_one_neomundi`: a read-only, external reader
  of Cloudflare Gateway's `gateway_http` and `gateway_network` Logpush
  datasets, classifying destination domains against the same versioned
  reference list the catalogue's `squid` connector uses (ported, not
  imported), qualified against a configurable `AccessPolicy` allow-list.
- Evidence level **E1**: 55 offline tests, no key, no cost, no network
  socket opened at any point (asserted by a dedicated test).
- Real per-record user attribution surfaced (`Email`/`UserID`/`DeviceID`)
  — the structural advantage this connector has over `squid`, confirmed
  by reading Cloudflare's own field-reference pages directly
  (`gateway_http`, `gateway_network`), not assumed.
- A genuine, cited finding from that same reading: **neither dataset's
  documented schema carries a total byte-count field** for a
  request/session — unlike Squid's own `access.log`. See
  `docs/ARCHITECTURE_DECISION.md` and `LIMITATIONS.md`.
- `FileDedupStore`: a bounded, persisted set of recently-seen
  `RequestID`/`SessionID` values, defending against Logpush's
  documented-by-third-parties (not independently confirmed against
  Cloudflare's own docs) "at-least-once" redelivery.
- Deliberately **no** call to `neomundi.NeoMundiClient` anywhere in this
  package, and no dependency on the `neomundi` SDK — same structural
  reason as `squid`: `govern()` requires a real `token_count`, and
  neither Logpush dataset carries one.

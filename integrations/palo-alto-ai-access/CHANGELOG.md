# Changelog

Published [palo-alto-ai-access-neomundi 0.1.0](https://pypi.org/project/palo-alto-ai-access-neomundi/0.1.0/) on 2026-12-27.

All notable changes to this package are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions
follow SemVer, independent of every other integration in this catalogue.

## 0.1.1

Correct the PyPI installation instructions. The package is available with `pip install palo-alto-ai-access-neomundi`. No runtime changes.

## [0.1.0] — 2026-12-25

### Added

- First release. `palo_alto_ai_access_neomundi`: a reader of Palo Alto's
  own Strata Logging Service "AI Conversation Log", metadata fields
  only, classifying destination domains against the same versioned
  reference list `squid` and `cloudflare-one` use (ported, not
  imported), qualified against a configurable `AccessPolicy` allow-list
  and cross-checked against Palo Alto's own `app_classification` verdict.
- Evidence level **E1**: 42 offline tests, no key, no cost, no network
  socket opened at any point (asserted by a dedicated test).
- 🔴 **Deliberately never reads `content`/`content_extracted`** — both
  exist in Palo Alto's real schema and carry real conversational text,
  reachable only via Palo Alto's own SSL decryption. Refused on
  principle, matching the Shadow AI backlog's own non-negotiable — not a
  technical limitation, proven by a dedicated test that feeds realistic
  content and asserts it never surfaces anywhere in the output.
- `VendorSummary.disagrees_with_palo_alto`: a genuine new capability in
  this catalogue, cross-checking this connector's own policy against
  Palo Alto's own Sanctioned/Unsanctioned/Tolerated verdict.
- Still **no** call to `neomundi.NeoMundiClient` anywhere in this
  package: a second, independent reason beyond the content refusal —
  `govern()` requires a real `token_count`, which this schema does not
  report either.

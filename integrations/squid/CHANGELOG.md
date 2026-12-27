# Changelog

Published [squid-neomundi 0.1.0](https://pypi.org/project/squid-neomundi/0.1.0/) on 2026-12-27.

All notable changes to this package are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions
follow SemVer, independent of every other integration in this catalogue
(see `../../CONTRIBUTING.md` → Versioning and release).

## 0.1.1

Correct the PyPI installation instructions. The package is available with `pip install squid-neomundi`. No runtime changes.

## [0.1.0] — 2026-12-25

### Added

- First release. `squid_neomundi`: a read-only, external, post-hoc tailer
  over Squid's `access.log`, classifying destination domains against a
  versioned reference list of known AI-service domains
  (`src/squid_neomundi/data/ai_domains.yaml`), qualified against a
  configurable `AccessPolicy` allow-list.
- Evidence level **E1**: 54 offline tests, no key, no cost, no network
  socket opened at any point (asserted by a dedicated test, see
  `tests/test_pipeline.py`).
- `AccessLogTailer` / `FileCursorStore`: an inode-aware, rotation-safe
  cursor, adapted from the `UsageTablePoller` / `FileCursorStore` pattern
  already used by this catalogue's `opengatellm` connector — see
  `docs/ARCHITECTURE_DECISION.md` §4 for what changed and why.
- Deliberately **no** call to `neomundi.NeoMundiClient` anywhere in this
  package, and no dependency on the `neomundi` SDK: `govern()` requires a
  real `token_count`, and Squid's access log structurally never carries
  one. See `docs/ARCHITECTURE_DECISION.md` §3 and `LIMITATIONS.md` §1-2.

### Fixed

- **A real bug, found by running the suite, not by review.** The first
  cut of `AccessLogTailer.read_new_lines()` iterated the log file with
  `for raw_line in handle:` while also calling `handle.tell()` inside the
  loop to advance the persisted cursor. Python's text-mode buffered
  reader disables `tell()` once that iteration protocol has read ahead,
  so every call past the first line raised `OSError: telling position
  disabled by next() call` — caught immediately by
  `tests/test_tailer.py` and `tests/test_pipeline.py` (9 of the then
  45 tests failed). Fixed by reading with `handle.readline()` in an
  explicit loop instead, which keeps the file position exactly at the
  end of the line just consumed.

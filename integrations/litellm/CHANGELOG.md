# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## Unreleased

## 0.1.1 — released 2026-11-30

### Fixed

- 🔴 **`test_latency_is_the_host_call_not_the_measurement` was flaky, and only
  on Windows -- a declared platform.** It compared LiteLLM's reported
  `latency_ms` against a wall time taken with `time.monotonic()`, whose
  resolution on Windows is **15.625 ms** (`time.get_clock_info`). A call that
  finished inside one tick measured `wall_ms == 0.0` against a true
  `latency_ms == 2.05`, and the assertion failed on a correct result. It
  passed when the test ran **alone**, because the first import crossed a tick:
  the failure was order-dependent, which is the worst kind. The test now takes
  its wall time with `time.perf_counter()` (resolution 1e-07 s), the same clock
  family as the measurement it bounds. The bound itself is unchanged, and no
  production code changed. Verified by three consecutive full-suite runs.

- 🔴 **The published 0.1.0 page on PyPI underclaims this integration.** It
  states evidence level **E1**, maturity **experimental** and **zero**
  observations submitted, while the library's generated registry computes
  **e2** from **4** real observations, all four re-read as persisted on
  2026-11-26. The source in this repository has said `e2` and `beta` since
  that qualification; only the index was left behind, and **PyPI metadata for
  a released version is immutable**. This release exists so the index serves
  what the evidence supports. No code changed, and no measurement changed.
- ⚠ The direction matters: this was an **under**claim. The package was never
  presented as better than it is — it was presented as **weaker**, which costs
  catalogue eligibility rather than trust.


### Documentation

- `LIMITATIONS.md` §10: how `Outcome.status` and `Outcome.token_source` line
  up with LiteLLM's own `UsageObservation` (`known` / `estimated` /
  `unknown`), why the integration cannot map onto it at runtime, and the
  state upstream has no word for (*present but unprovable*). No code change.

## 0.1.0 — released 2026-11-26

First release. Measures chat completions routed by LiteLLM with NeoMundi.
Evidence level E1: offline only.

### Added

- `NeoMundiLogger`, a LiteLLM `CustomLogger` with sync and async success
  and failure hooks, driving `NeoMundiClient.govern`.
- Token-count **provenance check**: a count is submitted only if it can be
  derived from integers the provider published in its raw payload (or its
  stream chunks). LiteLLM's zero and tokenizer estimates are refused.
- Latency from LiteLLM's `start_time` / `end_time`; a missing or negative
  delta is refused, never assumed.
- `submit=False`: every check, no key, no socket.
- `sample_rate`, deterministic in `litellm_call_id`, settable at runtime as
  the kill switch.
- At most one submission per `litellm_call_id`, whichever hooks fire.
- Async submission in a worker thread, so a proxy's event loop is never
  blocked on the network.
- `send_declared_cost` (off by default) for LiteLLM's price-table cost.
- `Outcome` with ten explicit statuses. No decision is silent, and no
  exception reaches the host.

### Known

- Async streams are refused: the provider's payload is not reachable from
  a logger on litellm 1.111.0. LIMITATIONS.md §2.
- Reassigning `litellm.callbacks` does not detach a logger. §4.

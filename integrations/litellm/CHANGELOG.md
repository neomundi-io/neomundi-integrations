# Changelog

All notable changes to this project are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- **OVHcloud AI Endpoints recipe**, no new public API: README section and
  `tests/test_ovhcloud_recipe.py` (8 offline tests) for LiteLLM's native
  `ovhcloud/` route and the `openai/` route pointed at OVHcloud. **E1
  only** — no OVHcloud call was made. ⚠ The native route refuses sync
  streams; LIMITATIONS §11 says why and what to use instead.
- `value.compatibilities` in `INTEGRATION.yaml`: OVHcloud AI Endpoints is
  now individually visible in the generated catalogue, with its own
  benefit, evidence level and status, rather than only inside this
  README. No code change. Commercial visibility mission, 2026-12-08.

## 0.2.0 — reviewed; upload pending

La lecture du modele SERVI : `MODEL_SERVED`, `MODEL_ASKED`,
`served_model()` et `Outcome.model_source`. Surface publique nouvelle.

⚠ **Ce titre deviendra `released <AAAA-MM-JJ>`** quand l'artefact sera
sur PyPI, et pas avant : la porte exige une etiquette, une confirmation
tapee et une approbation humaine, dont la date est inconnue d'ici.

### Changed

- 🔴 **`Outcome.model_name` is now the model that SERVED the call**, not the
  one that was asked for, whenever LiteLLM carries the provider's own name —
  which, measured, is every mode. It is read at
  `kwargs["litellm_params"]["metadata"]["hidden_params"]["provider_response_model"]`.
  Against a gateway, an alias or a fallback that answers with a different
  model than the one requested, the measurement was previously attributed to
  the **requested** model; it is now attributed to the one that answered.
  **A score produced before this change, on such a route, names the wrong
  model.** Measured 2026-12-03 on `litellm` 1.112.1.

### Added

- **`Outcome.model_source`**: `"served"`, `"asked"`, or `None` when there is
  no name at all. 🔴 A name is never guessed — a provider that publishes none
  leaves the asked name in place, labelled `"asked"`, and so does a failed
  call, which has no provider response to read.
- **`served_model(kwargs)`**, exported alongside `verified_token_count`: the
  reading itself, callable on the arguments LiteLLM hands any `CustomLogger`.
- 14 acceptance tests (`tests/test_served_model.py`), written before the
  patch and all failing on it. 🔴 **One of them exists because of a trap**:
  `response_obj.model` is the served name on `completion()` and the **asked**
  name on a stream, since LiteLLM rebuilds a streamed response with the
  requested model. A reading of that field would have passed a non-streamed
  test and been silently wrong on every stream. The test asserts the two
  fields disagreeing, and the right one winning.

### Documentation

- `LIMITATIONS.md` §8 rewritten in the same commit, with the sentence it
  replaces **quoted and withdrawn**, the four-mode measurement table, and
  what it still does not establish — starting with the fact that the
  submitted measurement carries **one** model name, so the served name
  replaces the asked one rather than joining it.
- `evidence.offline_tests` in `INTEGRATION.yaml` said **47** while the suite
  held **48** before this change. Corrected to the real count, and the index
  regenerated from it.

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

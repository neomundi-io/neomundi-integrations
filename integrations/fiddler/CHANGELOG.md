# Changelog — `fiddler-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-28

First release. Not published to PyPI.

### Added

- `FiddlerSpanReader` — reads spans back out of a Fiddler application over
  `POST /v3/spans/query`: bounded page size and offset, a span-type filter
  built to the published depth and rule limits, a paging walk that stops on a
  short page, and Fiddler's own documented meaning for each HTTP status it
  returns.
- `FiddlerSpan` — a typed view over the served `Span` schema, including the
  `semantic_mapping` lookup that resolves canonical concept names to whichever
  attribute key a framework used, with the verbatim `gen_ai.*` key as fallback.
- `extract()` — one span in, one measurable interaction or one named refusal
  out. Six refusals: not an `llm` span, the host's call failed, no stored
  prompt, no stored completion, no token count, a token count that will not
  parse.
- `FiddlerMeasurementPipeline` — read, measure, report. An explicit outcome for
  every span; `submit=False` reads and bills nothing; `sample_rate` applied
  deterministically on the Fiddler trace id, with the same SHA-256 rule
  `otel-neomundi` uses.
- `FiddlerScoreWriter` — writes the NeoMundi answer back onto the same span
  over `POST /v3/scores/bulk`, `source: code`, one numeric score per signal the
  server declared measured plus a categorical summary. `dry_run=True` builds
  every row and sends none.
- Three examples, each asserting its own expected pattern, and a quickstart
  notebook executed end to end with outputs committed.
- 129 offline tests: no key, no cost, and no socket outside `127.0.0.1` in the
  examples.

### Decided

- 🔴 **A token count read from a stored Fiddler span attribute is submitted**,
  with `metadata.token_source` naming its provenance on every record — a
  departure from `otel-neomundi`, which refuses one. The reasoning, the two
  rejected options and the arbitration flag are in
  [`docs/ARCHITECTURE_DECISION.md`](docs/ARCHITECTURE_DECISION.md).
- No dependency on `fiddler-client`: two documented endpoints, an HTTP client
  and a JSON body. The cost of that choice is in `LIMITATIONS.md` §9.
- No `id` on a written score, so Fiddler's own deterministic UUID v5 upsert
  applies and a repeated write does not duplicate rows.

### Verified

- 🟢 **2026-12-28, clean environment.** A fresh shallow clone of the delivery
  branch, a new `venv`, and `pip install -e integrations/fiddler` pulling
  `neomundi` 2.3.1 and `httpx` 0.29.0 — different releases from the authoring
  machine's. All three examples exit 0, **129/129 tests pass**, and
  `examples/01_five_minutes_no_key.py` prints the block documented in the README
  character for character.
- ⚠ That is reproduction from the **source tree**, not from a published
  artefact. `developer_journey` therefore stays `declared` rather than `proven`:
  the package is not on PyPI, so nothing *can* have been exercised from a
  published artefact, and claiming otherwise would overstate it.

### Known limitations

- 🔴 **Evidence level E1. No real Fiddler tenant was ever reached**, because
  Fiddler publishes no self-serve sign-up — every plan's call to action is
  "Request demo" or "Contact sales" (`fiddler.ai/pricing`, read 2026-12-28).
  Consigned as a blockage in `LIMITATIONS.md` §1, with the exact key and
  minimum permission that would close it in
  [`docs/INTEGRATION_GUIDE.md`](docs/INTEGRATION_GUIDE.md).
- Only `llm` spans are measurable: 3 of 11 in the multi-agent example.
- Fiddler serves every span attribute as a string, so a token count that does
  not parse as a positive base-10 integer is refused rather than repaired.

# Changelog — `azure-content-safety-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-27

First version. Not published to PyPI.

### Evidence at E1

Offline tests only, green, **no key, no socket, no cost, and the Azure SDK not
installed**. 🔴 **No call has ever been made to Content Safety**: that needs an
Azure subscription and a Cognitive Services resource. ⚠ The service is free at
our scale — F0 gives 5 000 text records a month with no overage possible — so
what is missing is an account, not a budget. `LIMITATIONS.md` §1.

🟢 The connector is **E2-capable by design**: Content Safety analyses text, so
there is something measurable.

### Added

- `ContentSafetyRecorder` — reads one analysed interaction and turns it into at
  most one NeoMundi observation. `submit=False` by default.
- `read_analysis()` — a pure reader, structural, accepting **both** the REST
  camelCase and the SDK snake_case spellings.
- `AnalysisResult` / `CategoryResult` / `BlocklistHit` / `Outcome`.
- Five named refusals, each with its own test.
- `docs/NATIVE_CAPABILITIES.md` — the contract, established from the vendor's
  own model classes and the REST reference for API `2024-09-01`.
- Three fixtures **serialised by `azure-ai-contentsafety` 1.0.0 itself**.

### 🔴 The two behaviours this package exists for

**1. A severity is an integer whose meaning the response does not carry.**
Under `FourSeverityLevels` the scale is 0/2/4/6; under `EightSeverityLevels` it
is 0 to 7. The response has **no `outputType` field**, so a stored `severity: 4`
is *medium* on one scale and something else on the other.

- the scale travels in **every** payload, declared or not;
- `is_interpretable` is `False` without it, and no band is named;
- a value impossible on the declared scale (a `3` under four levels) is also
  reported as not interpretable;
- 🔴 and **no band table is invented** for the eight-level scale, because
  Microsoft publishes none.

**2. `haltOnBlocklistHit` stops the harm analysis, and no field says so.** A
severity of 0 can mean "analysed and clean" or "never analysed".

- `zeros_are_trustworthy` is `False` on any blocklist hit unless the caller
  explicitly declared `halt_on_blocklist_hit=False`;
- an explicit warning joins the payload;
- ⚠ this is a **precaution, not a detection**: Azure gives no field to detect
  it (`LIMITATIONS.md` §3).

### 🔴 The blocklist term never leaves the process

`blocklist_item_text` is the matched term — an organisation's own policy
content, often the sensitive string itself. It is read locally and **never
submitted**, at any setting. Only names and item ids travel.

### Established from the SDK and the REST reference

- The whole response is **two fields**: `categoriesAnalysis` and
  `blocklistsMatch`. No request id, no timestamp, no echo of the input, no
  output type.
- No token count, no latency, no cost.
- ⚠ Google Cloud Model Armor, the closest comparable service, publishes
  `EXECUTION_SKIPPED` and `invocation_result: PARTIAL` for exactly the case
  Azure leaves silent.
- 🔴 **Not established**: whether `categoriesAnalysis` returns zeros or an empty
  list after a halt. The documentation does not say and no call was made. The
  reader handles both.

### Verified

- Contract from `azure-ai-contentsafety` **1.0.0** (MIT), API `2024-09-01`.
- 🔴 `azure-ai-contentsafety` is **not** a dependency of this package.

### Known limitations at this version

- No real call (`LIMITATIONS.md` §1).
- The declared scale is taken from the caller and cannot be verified (§4).
- Images, Prompt Shields, groundedness and blocklist management are out of
  scope (§8).
- `include_content` is `False` by default: this is production traffic (§9).

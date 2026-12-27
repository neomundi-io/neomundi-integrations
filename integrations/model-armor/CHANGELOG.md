# Changelog — `model-armor-neomundi`

All notable changes to this package. SemVer, independent of every other
integration in this library.

## [0.1.0] — 2026-12-27

First version. Not published to PyPI.

### Evidence at E1

Offline tests only, green, **no key, no socket, no cost, and the Google Cloud
SDK not installed**. 🔴 **No call has ever been made to Model Armor**: that needs
a Google Cloud project with billing enabled, which does not exist here. The
service itself is free at our scale (2 M tokens/month), so what is missing is an
account, not a budget — `LIMITATIONS.md` §1.

🟢 This connector is **E2-capable by design**: `sanitizeModelResponse` screens a
real model generation, so there is text to measure. That separates it from the
five Shadow AI log readers, which never see text at all.

### Added

- `ModelArmorRecorder` — reads one sanitized interaction and turns it into at
  most one NeoMundi observation. `submit=False` by default.
- `read_sanitization_result()` — a pure reader, structural, accepting **both**
  the REST camelCase and the SDK snake_case spellings, and unwrapping
  `sanitizationResult` when present.
- `ScanVerdict` / `FilterOutcome` / `Outcome` — read models that keep *did it
  run* and *did it match* in separate fields.
- Six named refusals, each with its own test.
- `docs/NATIVE_CAPABILITIES.md` — the contract, established by introspecting the
  vendor's published protos rather than by reading prose.
- Three fixtures **serialised by `google-cloud-modelarmor` 0.7.5 itself**.

### 🔴 The behaviour this package exists for

**A `PARTIAL` invocation still carries a top-level `filter_match_state`.** A
real response can read `NO_MATCH_FOUND` while the prompt-injection filter never
executed. Reading only that field — the obvious thing to read — records "clean"
for an input nobody fully examined.

So:

- `ScanVerdict.flagged` returns **`None`, never `False`**, when the scan was
  incomplete. The raw field is still carried; the interpretation is withheld.
- `FilterOutcome.matched` returns `None` for a filter that did not run.
- **Every** payload carries `armor_scan_complete` and `armor_filters_skipped`,
  so a record read a year later still says whether the scan covered the input.
- An incomplete scan adds an explicit `warning` line to `prepared`.

### Established from the protos, and worth knowing before using this API

- 🟢 Model Armor distinguishes "found nothing" from "did not look", in its own
  schema — `EXECUTION_SKIPPED`, `InvocationResult.PARTIAL`. Azure AI Content
  Safety, the closest comparable service, has **no equivalent field**.
- 🔴 The response carries **no token count, no latency, no cost, no request id,
  no timestamp, no echo of the scanned text and no template version**. A stored
  verdict is not self-describing.
- ⚠ Six filter families exist: RAI, SDP, prompt-injection & jailbreak, malicious
  URI, CSAM, virus scan.

### Verified

- Contract from `google-cloud-modelarmor` **0.7.5** (Apache-2.0), API `v1`.
- 🔴 `google-cloud-modelarmor` is **not** a dependency of this package.

### Known limitations at this version

- No real call, so the **frequency** of `PARTIAL` in production is unknown
  (`LIMITATIONS.md` §1).
- Verdicts are transported, never validated (§3).
- SDP findings, multimodal and streaming are out of scope (§7).
- `include_content` is `False` by default: this is production traffic (§8).

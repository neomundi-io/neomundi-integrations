# Limitations — `bionemo-neomundi`

Written before anyone asks. If a sentence here contradicts a claim elsewhere in
this directory, this file is right and the other is a defect.

---

## 1. 🔴 E1, and E2 is not reachable through this design

The evidence level is **E1**: offline tests over the real published registries.
**No observation has been submitted to the NeoMundi API**, and that is
deliberate.

Two independent reasons, either sufficient:

1. **There is nothing textual to measure.** A NeoMundi observation measures the
   behaviour of a generation. A resource registry holds tags, URLs, checksums
   and descriptions.
2. 🔴 **The applicability was measured and refuted**, not assumed. The
   REINVENT 4 study of 2026-12-26 established that NeoMundi's behavioural
   signals do not separate real molecules (median coherence 0.4343) from
   character-shuffled nonsense (0.4270). Changing connector does not change
   that.

⚠ Submitting observations with no `llm_response` would produce records whose
`measurement.status` is `not_attempted` — enough to make the conformance check
print "E2", and worth nothing.

**What would change this:** a different question, not a different
implementation.

## 2. ⚠ Only `bionemo-core` was examined

The six registries read here are the ones `bionemo-core` 2.4.5 ships. Other
`bionemo-*` packages exist and may publish further registries; **they were not
read**, and nothing here describes them.

So "31 resources" is a count of what one package declares, not of what BioNeMo
publishes in total.

## 3. ⚠ Presence is not correctness

`integrity_is_verifiable` is `True` when a `sha256` field is present and
non-empty. 🔴 **No file was ever downloaded, and no checksum was ever
verified.** A resource whose checksum is wrong, stale, or belongs to a
different file reads as verifiable here.

The same applies to `ngc`: an NGC coordinate being present is not the same as
it resolving. Nothing was fetched.

## 4. ⚠ `is_reachable_outside_nvidia` reads one field

It is `True` when `ngc` is non-empty. That follows BioNeMo's own schema comment
— *"If None, the resource is not available on NGC"* — and it is a reading of a
declaration, not a reachability test.

🔴 A resource with an NGC coordinate that has been withdrawn, renamed or
restricted reads as reachable. Confirming otherwise would need an NGC account
and real requests, which this connector does not make.

## 5. ⚠ The version is the one installed here, not the one that published

`installed_bionemo_version()` reads `bionemo-core` from the current
environment, and `audit_registries(..., bionemo_version=...)` takes whatever
the caller passes. **No registry file records a version**, so neither can be
checked against the files being read.

## 6. 🔴 `owner` is never read, and the fixtures are modified

The schema declares `owner: pydantic.NameEmail` — a real person's name and
email. This connector records only `owner_present`, and the registries in
`tests/fixtures/` have all 31 `owner` fields **replaced** with
`Redacted Owner <owner@redacted.invalid>`.

⚠ So the fixtures are **not** byte-identical to what NVIDIA ships. Everything
else — tags, NGC coordinates, `pbss` URLs, checksums, descriptions — is
unchanged, and `tests/fixtures/README.md` says exactly what was altered and how
to obtain the originals.

## 7. 🔴 Nothing scientific follows from any of this

This package reads a manifest. It downloads no model, runs no inference,
designs no molecule and evaluates nothing biological.

**NeoMundi claims no biological, chemical, therapeutic or clinical validation**
of anything BioNeMo produces, and a resource this connector calls
"well-provenanced" may be scientifically useless, superseded, or inappropriate
for any given purpose.

## 8. Out of scope at this version

- **Model download and inference.** Needs NGC credentials and tens of
  gigabytes; neither is in scope and neither is attempted.
- **Checksum verification.** See §3.
- **NGC catalogue queries.** See §4.
- **Model cards.** The registry is not a model card; licence terms, training
  data and intended use are elsewhere and are not read.
- **Other `bionemo-*` packages.** See §2.

## 9. Windows

Pure Python plus PyYAML; the suite passes on Windows. BioNeMo itself was never
installed on any platform for this work — the registries were read out of the
PyPI wheel, which is a zip file.

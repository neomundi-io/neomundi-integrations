# Limitations — `chemprop-neomundi`

Written before anyone asks. If a sentence here contradicts a claim elsewhere in
this directory, this file is right and the other is a defect.

---

## 1. 🔴 E1, and E2 is not reachable through this design

The evidence level is **E1**: offline tests over a real run's artefacts. **No
observation has been submitted to the NeoMundi API**, and that is deliberate.

Two independent reasons, either sufficient:

1. **There is nothing textual to measure.** A NeoMundi observation measures the
   behaviour of a generation. `config.toml`, `splits.json` and `metrics.csv`
   contain configuration, indices and numbers.
2. 🔴 **The applicability was measured and refuted**, not assumed. The REINVENT 4
   study of 2026-12-26 established that coherence does not separate real
   molecules (median 0.4343) from character-shuffled nonsense (0.4270), and that
   moderation flagged **16 of 47 nonsense strings against 0 of 47 real
   molecules**. NeoMundi's behavioural signals do not apply to molecular output,
   and changing connector does not change that.

⚠ Submitting observations with no `llm_response` would produce records whose
`measurement.status` is `not_attempted` — enough to make the conformance check
print "E2", and worth nothing. The library's own rule is that evidence is
computed, not displayed.

**What would change this:** a different question, not a different implementation.

## 2. ⚠ The data fingerprint is best-effort, by construction

`config.toml` names the data by a **relative path**. So the SHA-256 can only be
computed when the file is still reachable beside the run — looked for at
`<run>/<path>`, `<run>/../<path>` and `<path>`.

When it is not found, `sha256` is `None` and `unreachable_because` says so. 🔴 It
is never estimated, and a run whose data has moved is reported as unpinned even
if a file of the same name exists elsewhere on the machine.

## 3. ⚠ The version is the one installed here, not the one that ran

`chemprop_version_installed` is read from the `chemprop` package **in the
current environment**. That is the only place it can come from — no artefact
records it — and it is **not necessarily the version that produced the run**.

🔴 A run read on a machine with a different Chemprop installed will report that
machine's version. The field is named `_installed` for exactly this reason, and
`version_absent_from_artefacts` stays in `gaps` whatever it contains.

## 4. ⚠ `is_reproducible` is a statement about the artefacts, not the science

It is `True` only when the data is pinned, a seed is declared, and a version
appears in the artefacts. That is a check on **what was written down**.

It says nothing about whether the model is any good, whether the split was
sensible, whether the data was appropriate, or whether the result means
anything. 🔴 **A run this connector calls reproducible may still be
scientifically worthless**, and one it calls irreproducible may be excellent.

## 5. ⚠ The TOML repair is a repair

`config.toml` is not valid TOML — Chemprop writes `task-type = regression`
unquoted. The reader quotes bare right-hand sides and parses again.

That is the minimum intervention that keeps the file readable, and it is still
an intervention. A value whose repaired form parses differently from what
Chemprop meant would be read wrongly and silently. Anything still unparseable
after the repair yields an empty config rather than a partial guess.

## 6. Out of scope at this version

- **Predicted values.** Read for row count and column names only (§ scope).
- **`best.pt` contents.** Inspected once during the audit to establish that it
  carries no version; not read by the connector, since loading it needs torch.
- **`predict`, `fingerprint`, `hpopt` modes.** Only `train` artefacts are read.
- **Multi-replicate runs.** `splits.json` is a list and all entries are read,
  but only a single-replicate run has been exercised.
- **The environment.** No torch version, no CUDA, no platform is captured —
  Chemprop records none of it and this connector invents none.

## 7. The run behind the fixtures

🔴 **12 trivial molecules, invented property values, 5 epochs, CPU.** It
establishes the artefact format and nothing else. No scientific, chemical or
biological claim follows from it, and NeoMundi makes none.

## 8. Windows

The connector is pure Python and the suite passes on Windows. **Chemprop itself
was never run there** — it was installed and executed on Linux (Ubuntu, OVH).
81 transitive packages including torch and rdkit is not a claim anyone should
take on trust for another platform.

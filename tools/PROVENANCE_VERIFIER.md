# `verify_provenance.py` — checking a dossier's provenance claims

**2026-12-30 · Classification: `INTERNE`.**

A connector dossier keeps the artifacts of one observation. This tool answers,
rule by rule, one question: **does a provenance claim hold against the bytes
that are actually there?**

```bash
python tools/verify_provenance.py <dossier>
python tools/verify_provenance.py <dossier> --json /tmp/report.json
```

Standard library only. No network, no writes except `--json`.

| exit | meaning |
|---:|---|
| `0` | no contradiction **within the scope read** |
| `1` | at least one contradiction |
| `3` | the dossier could not be read at all — a refusal to judge, not a pass |

---

## 1. What it is *not*

🔴 **It never emits a global "provenance is correct" verdict**, and the
synthesis says so in those words. A dossier whose essential parts were not
verified must not read as verified.

Three things are structurally out of its scope, and the machine report lists
them on every run rather than carrying a frozen sentence that goes stale:

- **authenticity** — no signature is verified here. That is
  [`neomundi-evidence-gateway/verifier/verify.py`](https://github.com/neomundi-io/neomundi-evidence-gateway),
  which does it against published JWKS with `cryptography`. A second
  implementation of a signature check proves nothing, so none was written.
  Integrity here is SHA-256 over bytes: a **coherent rewrite** that also
  recomputes the manifest is not caught by the dossier alone — the external
  anchor is the public commit that carries it.
- **completeness** — nothing establishes that the dossier holds every artifact
  of the observation.
- **correctness of the measurement** — every rule reads provenance, never
  whether a measured value is right.

---

## 2. Five states, and they never collapse into two

| state | what it asserts |
|---|---|
| `SATISFIED` | the claim holds, **within the scope this rule reads** |
| `CONTRADICTION` | two recorded facts disagree. A finding |
| `MISSING_INPUT` | the rule needs something the dossier does not carry |
| `INDETERMINABLE` | the inputs are present and the rule cannot decide |
| `NOT_APPLICABLE` | the dossier declares nothing this rule binds on |

⚠ `NOT_APPLICABLE` and `MISSING_INPUT` are deliberately distinct. *"There is no
seed in this dossier"* and *"this dossier claims a seed and does not show it"*
are not the same statement, and a verifier that merges them lets the second
hide behind the first.

---

## 3. The manifest says WHERE to look; the artifacts say WHAT is true

A dossier carries `provenance_manifest.json`, schema
`neomundi.provenance.manifest/1`. Every positional claim is a pointer —
`file.json#/a/b/0` — into an artifact of the dossier. **Where a pointer
resolves, the rule reads the artifact and ignores any value the manifest
asserts.** A manifest that only asserts is not evidence; it is a table of
contents.

A real host log with JSON appended is not valid JSON. The artifact entry may
declare `"json_from_first_brace": true` — the tolerance is **declared, never
guessed**, so a genuinely truncated file still fails to parse.

### Blocks

| block | rules that read it |
|---|---|
| `artifacts` | `PROV-INTEGRITY-01` |
| `declared_versions` | `PROV-VERSION-01` |
| `parameters` | `PROV-PARAM-01` |
| `quantities` | `PROV-COUNT-01` |
| `stage_transitions` | `PROV-STAGE-01` |
| `runs`, `records` | `PROV-RUNREF-01`, `PROV-DUP-01` |
| `rescorings` | `PROV-RESCORE-01` |
| `comparisons` | `PROV-EMPTY-01` |
| `paired_comparisons` | `PROV-EFFECT-01` |

An absent block makes its rule `NOT_APPLICABLE`. That is the honest reading:
the tool has nothing to bind on, and says so instead of passing.

---

## 4. The rules

| id | version | what it catches |
|---|---|---|
| `PROV-INTEGRITY-01` | 1.0.0 | a declared artifact whose bytes no longer hash to the recorded digest |
| `PROV-VERSION-01` | 1.0.0 | a declared version against a manifest of what is actually served |
| `PROV-PARAM-01` | 1.0.0 | a parameter asked for and a parameter recorded that diverge |
| `PROV-COUNT-01` | 1.0.0 | an estimate presented as a provider count |
| `PROV-STAGE-01` | 1.0.0 | a value lost or changed between two stages **without the downstream saying so** |
| `PROV-RUNREF-01` | 1.0.0 | a result attached to a run the dossier does not declare |
| `PROV-DUP-01` | 1.0.0 | one interaction identity carried by two records |
| `PROV-RESCORE-01` | 1.1.0 | a rescoring that drops the initial result, reuses its version identifier, or records a **source digest nobody can reproduce** |
| `PROV-EMPTY-01` | 1.0.0 | a success over zero comparisons — one that could not have failed |
| `PROV-EFFECT-01` | 1.0.0 | a parameter declared applied whose effect is not observable on a declared **pair** |

### Two readings worth stating in full

🔴 **`PROV-EFFECT-01` cannot decide on a single artifact, and does not try.**
It binds only on a `paired_comparisons` entry: two runs differing in exactly
one declared parameter. Identical outputs then mean the parameter had no
observable effect **in that pair's scope** — never that it is broken. A pair
whose two sides carry the *same* value is `NOT_APPLICABLE`: **a seed is never
inferred from matching output.**

🔴 **`PROV-VERSION-01` leaves a lone digest `INDETERMINABLE`.** An isolated
fingerprint does not recover a version. Filling that gap with the declared
string would be a guess wearing a verdict's clothes.

---

## 5. Where the dossiers are

| dossier | what it exercises |
|---|---|
| `tools/provenance_fixtures/confirmation/molecular02_20261227` | the REINVENT launch receipt, unmodified. Two contradictions, both **published findings** |
| `integrations/n8n/evidence/demo_entreprise_20261208` | token-count provenance across three branches. Zero contradictions |
| `integrations/finrobot/evidence` | the rescoring lineage of the two 2026-12-29 arms |

`tools/test_verify_provenance.py` holds the bounded corpus. It separates:

- a **development** set — synthetic dossiers written alongside the rules, each
  rule with a faulty case *and* a legitimate witness;
- a **confirmation** set — the three real dossiers above, whose expected
  contradiction counts are recorded in the test so a change in the artifacts
  surfaces as a failure rather than as a quietly different report.

🔴 The source-digest reading of `PROV-RESCORE-01@1.1.0` was written **from**
the FinRobot mismatch. FinRobot is therefore *development* material for that
reading, and the manifest there says so. Its discriminating witnesses are
synthetic.

🔴 **No detection rate is claimed.** `test_no_witness_case_reports_a_contradiction`
and `test_every_faulty_case_is_caught_by_the_rule_it_targets` measure false
signals and missed defects **over this corpus and nothing else**. A corpus of
this size supports no claim about defects outside it.

---

## 6. Adding a rule

1. Write it as `rule_<name>(d, r)`. The **first word of its docstring is its
   id**, and the `ver` local is its version. Both land in the machine report.
2. Add it to `RULES`.
3. Add to `DEVELOPMENT` **both** a faulty case and a legitimate witness.
   `test_the_corpus_measures_its_own_coverage` derives the two sets from that
   table and fails if either is missing — a rule shown only on a fault has
   never been shown to discriminate.
4. Bump the rule's version when its *reading* changes, never when prose moves.
   Two different readings must not share one version identifier; that is the
   defect `PROV-RESCORE-01` itself reports.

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

## 1. 🔴 The discipline, and the three times it was broken

**A declaration in the manifest must never become a verification of the
artifact.** Three rules broke that and were corrected on 2026-12-30. Each defect
was reproduced on `f1d88ff7cc50a46b81794fc9c549db6085426ff3` by changing the
**manifest only**, with every artifact byte-identical.

| rule | what was changed | `f1d88ff` said | now |
|---|---|---|---|
| `PROV-COUNT-01` | `value_from` → a field that does not exist | `SATISFIED`, *"provider count read from …"* | `MISSING_INPUT`, naming **which** of the four failures |
| `PROV-STAGE-01` | `drop_reason` = `REASON_NOT_IN_ANY_ARTIFACT` | `SATISFIED`, *"the downstream declares …"* | `CONTRADICTION`: declared reason ≠ recorded status |
| `PROV-EFFECT-01` | `outputs_identical: false` | `SATISFIED`, *"the outputs differ"* | `CONTRADICTION` unchanged — the flag is **no longer read at all** |

**Replay it yourself** — this is the protocol, and it is deliberately not in CI
because it needs the repository's git history:

```bash
git show f1d88ff:tools/verify_provenance.py > /tmp/verify_provenance_v1.py
python tools/replay_counter_proofs.py /tmp/verify_provenance_v1.py
```

Measured on 2026-12-30: **ten counter-proofs flip**, nine of them from a false
`SATISFIED`.

### The guard that stops the class from coming back

`test_no_artifact_conclusion_without_something_actually_read` walks **every**
dossier of the corpus and refuses any `SATISFIED` or `CONTRADICTION` that claims
`basis: artifact` without naming a pointer it resolved. Two rules read the
filesystem rather than a pointer — `PROV-INTEGRITY-01` hashes declared bytes,
`PROV-RESCORE-01` checks the source is retained — and they are named in the
test. 🔴 The three rules the defects lived in get **no exception**.

---

## 2. What it is *not*

🔴 **It never emits a global "provenance is correct" verdict**, and the
synthesis says so in those words.

Three things are structurally out of scope, and the machine report lists them on
every run rather than carrying a frozen sentence that goes stale:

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

## 3. Five states, and three bases

| state | what it asserts |
|---|---|
| `SATISFIED` | the claim holds, **within the scope this rule reads** |
| `CONTRADICTION` | two facts are genuinely incompatible. A finding |
| `MISSING_INPUT` | the rule needs something the dossier does not carry |
| `INDETERMINABLE` | the inputs are present and the rule cannot decide |
| `NOT_APPLICABLE` | the dossier declares nothing this rule binds on |

⚠ `NOT_APPLICABLE` and `MISSING_INPUT` are distinct on purpose. *"There is no
seed in this dossier"* and *"this dossier claims a seed and does not show it"*
are not the same statement.

Every finding also carries a **`basis`**, which is what keeps a declaration from
reading as a verification:

| basis | meaning |
|---|---|
| `artifact` | the conclusion rests on values read out of the artifacts |
| `manifest_internal` | 🔴 the conclusion is about the **manifest's internal consistency only** — useful, and never evidence about the host |
| `mixed` | part read, part declared; the detail says which |

🔴 **Every `manifest_internal` verdict is repeated in `not_established`.** On the
n8n dossier, eleven conclusions rest on the manifest alone: `PROV-RUNREF-01` and
`PROV-DUP-01` read identities the execution record does not carry. They are
worth having and they are not facts about the host.

### A failing pointer is four failures, not one

`the artifact is not in the dossier` · `the artifact does not parse as JSON` ·
`the artifact parses and does not carry that path` · `no pointer was declared`.
They call for different repairs, so they are reported apart. And a field present
and explicitly `null` is a **recorded value**, never an absence.

---

## 4. The manifest says WHERE; the artifacts say WHAT

A dossier carries `provenance_manifest.json`, schema
`neomundi.provenance.manifest/1`. Every positional claim is a pointer —
`file.json#/a/b/0`. **Where a pointer resolves, the rule reads the artifact and
ignores any value the manifest asserts.**

A real host log with JSON appended is not valid JSON. An artifact entry may
declare `"json_from_first_brace": true` — the tolerance is **declared, never
guessed**, so a genuinely truncated file still fails to parse.

### Blocks, and the pointers each rule needs

| block | rule | pointers that ground it |
|---|---|---|
| `artifacts` | `PROV-INTEGRITY-01` | — (hashes the bytes on disk) |
| `declared_versions` | `PROV-VERSION-01` | `declared_from`, and `content_manifest.serves_from` when the index is retained |
| `parameters` | `PROV-PARAM-01` | `requested_from`, `recorded_from` |
| `quantities` | `PROV-COUNT-01` | **`value_from`** |
| `stage_transitions` | `PROV-STAGE-01` | `upstream_from`, `downstream_from`, **`downstream_status_from`** |
| `runs`, `records` | `PROV-RUNREF-01`, `PROV-DUP-01` | `run_ref_from` (optional; without it the finding is `manifest_internal`) |
| `rescorings` | `PROV-RESCORE-01` | `initial_version_from`, `new_version_from`, `source_digest_from` |
| `comparisons` | `PROV-EMPTY-01` | `fields_compared_from`, `outcome_from` |
| `paired_comparisons` | `PROV-EFFECT-01` | per side: `requested_from`, `recorded_from`, **`output_digest_from`** |

An absent block makes its rule `NOT_APPLICABLE` — the tool has nothing to bind
on, and says so instead of passing.

---

## 5. The rules

| id | version | what it catches |
|---|---|---|
| `PROV-INTEGRITY-01` | 1.1.0 | a declared artifact whose bytes no longer hash to the recorded digest |
| `PROV-VERSION-01` | 1.1.0 | a declared version against what is actually served |
| `PROV-PARAM-01` | 1.1.0 | a parameter asked for and a parameter recorded that diverge |
| `PROV-COUNT-01` | **2.0.0** | an estimate presented as a provider count, decided on the **field the pointer reaches** |
| `PROV-STAGE-01` | **2.0.0** | a value lost or changed between two stages **without the downstream recording it** |
| `PROV-RUNREF-01` | 1.1.0 | a result attached to a run the dossier does not declare |
| `PROV-DUP-01` | 1.1.0 | one declared interaction identity carried by two records |
| `PROV-RESCORE-01` | 1.2.0 | a rescoring that drops the initial result, reuses its version identifier, or records an unreproducible **source digest** |
| `PROV-EMPTY-01` | 1.1.0 | a success over zero comparisons — one that could not have failed |
| `PROV-EFFECT-01` | **2.0.0** | a parameter recorded as applied whose effect is not observable on a declared **pair** |

### The field-provenance reference, and why it is explicit

`PROV-COUNT-01` must decide whether a number is a provider count or the host's
own estimate. 🔴 **Version 1 asked the manifest — the thing under test.** The
decision now comes from the field the pointer reaches, matched against a table
whose every line names its authority, and which the machine report **publishes
alongside the verdict**:

| field | kind | authority |
|---|---|---|
| `tokenUsage` | provider count | n8n: the counts the provider returned |
| `tokenUsageEstimate` | host estimate | n8n: n8n's own estimate, the provider returned none |
| `usage` | provider count | OpenAI-compatible: the `usage` object of the response body |
| `eval_count`, `prompt_eval_count` | provider count | Ollama native |

A field that is not in the table yields `INDETERMINABLE`. ⚠ Matching is on whole
path **segments**, never on substrings: `usage_estimate` is not `usage`, and a
substring rule would call the first a provider count.

### Two readings worth stating in full

🔴 **`PROV-EFFECT-01` separates four things.** The **requested** parameter (equal
on both sides → `NOT_APPLICABLE`, and the seed case pins that **a seed is never
inferred from matching output**); the **recorded** parameter (absent, null, or
different from the request → `INDETERMINABLE`); the parameter **declared
applied**, which is the host having exported the requested value as its own
configuration — *not* a manifest flag; and the **observable effect**, from the
output digests the artifacts record. Identical outputs do not prove the
parameter was not applied, and different outputs do not prove it is the cause.
Both sentences are in the findings, not only here.

🔴 **`PROV-VERSION-01` leaves a lone digest `INDETERMINABLE`.** An isolated
fingerprint does not recover a version. Filling that gap with the declared
string would be a guess wearing a verdict's clothes.

---

## 6. Where the dossiers are

| dossier | what it exercises | contradictions |
|---|---|---:|
| `tools/provenance_fixtures/confirmation/molecular02_20261227` | the REINVENT launch receipt, unmodified. Two **published** findings | 2 |
| `integrations/n8n/evidence/demo_entreprise_20261208` | token-count provenance across three branches, values read (`60`, `32`, `2`) | 0 |
| `integrations/finrobot/evidence` | the rescoring lineage of the two 2026-12-29 arms | 2 |

`tools/test_verify_provenance.py` holds the bounded corpus, in three parts:

- **`COUNTER_PROOFS`** — one case per reproduced defect, each lying in the
  manifest alone and leaving the artifacts byte-identical;
- **`DEVELOPMENT`** — synthetic dossiers, each rule with a faulty case *and* a
  legitimate witness;
- **`CONFIRMATION`** — the three real dossiers, expected contradiction counts
  recorded so a change in the artifacts surfaces as a failure.

🔴 Two readings are **excluded from the confirmation corpus** and say so: the
source-digest reading of `PROV-RESCORE-01` was written from the FinRobot
mismatch, and the three version-2 rules were written from the three defects.
Those cases are *development* material for those readings.

🔴 **No detection rate is claimed.** `test_no_witness_case_reports_a_contradiction`
and `test_every_faulty_case_is_caught_by_the_rule_it_targets` measure false
signals and missed defects **over this corpus and nothing else**.

---

## 7. Adding a rule

1. Write it as `rule_<name>(d, r)`. The **first word of its docstring is its
   id**, and the `ver` local is its version. Both land in the machine report.
2. Resolve every claim with `d.read(...)`, and set `basis` honestly. A rule that
   concludes from the manifest alone must say `MANIFEST_INTERNAL`.
3. Add it to `RULES`.
4. Add to `DEVELOPMENT` **both** a faulty case and a legitimate witness, with
   their expected `(state, basis)` pairs. `test_the_corpus_measures_its_own_coverage`
   derives the two sets from that table and fails if either is missing.
5. Bump the rule's version when its **reading** changes, never when prose moves.
   Two different readings must not share one version identifier — that is the
   defect `PROV-RESCORE-01` itself reports.

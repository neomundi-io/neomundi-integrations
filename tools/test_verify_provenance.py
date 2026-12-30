"""The bounded corpus for `verify_provenance.py`, and what it measures.

## Two corpora, and they are not interchangeable

| corpus | what it is | what it may be cited for |
|---|---|---|
| **development** | the synthetic dossiers of `DEVELOPMENT`, written alongside the rules | that a rule fires on a fault, and does NOT fire on its witness |
| **confirmation** | the real retained artifacts of `CONFIRMATION`, committed in this repository | that a rule holds on data it was not shaped around |

🔴 Two readings are excluded from the confirmation corpus and say so: the
source-digest reading of `PROV-RESCORE-01` was written **from** the FinRobot
mismatch, and the three version-2 rules were written **from** the three defects
reproduced on `f1d88ff`. Those cases are *development* material for those
readings; their discriminating witnesses are synthetic and live in
`DEVELOPMENT`.

## The counter-proofs of the three reproduced defects

`COUNTER_PROOFS` carries, per defect, a case that **fails on `f1d88ff` and
passes now**. Each one changes the MANIFEST ONLY and leaves every artifact
byte-identical -- that is the whole point: a lying manifest must not be able to
move a finding.

## What the counts say, and what they do not

🔴 **No detection rate is claimed.** `test_no_witness_case_reports_a_contradiction`
and `test_every_faulty_case_is_caught_by_the_rule_it_targets` measure false
signals and missed defects **over this corpus and nothing else**.

🔴 Every deliberately faulty dossier below is **constructed**, and identified as
constructed. None of them is reported as a defect found at a third party.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[0]


def _load():
    """Import `verify_provenance.py`, which is a script and not an installed module.

    Same convention as `test_check_release.py`: loading by path keeps the test
    independent of whatever `sys.path` happens to hold.
    """
    spec = importlib.util.spec_from_file_location(
        "verify_provenance_under_test", HERE / "verify_provenance.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


vp = _load()

CONTRA = vp.CONTRADICTION
OK = vp.SATISFIED
MISSING = vp.MISSING_INPUT
INDET = vp.INDETERMINABLE
NA = vp.NOT_APPLICABLE

ART = vp.ARTIFACT
MAN = vp.MANIFEST_INTERNAL
MIX = vp.MIXED


# --------------------------------------------------------------------------
# Building a dossier from a table entry
# --------------------------------------------------------------------------


def _write(root: Path, name: str, payload: object) -> None:
    (root / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _digest(root: Path, name: str) -> str:
    return hashlib.sha256((root / name).read_bytes()).hexdigest()


def _substitute(node: object, root: Path) -> object:
    """Replace `{"$sha256": "a.json"}` by the real digest of that file.

    A test that hard-codes a digest it also computed proves nothing about
    hashing; a test that hard-codes a WRONG digest is the fault case. Both are
    written explicitly here, and this placeholder exists so the witness case
    uses the bytes actually on disk.
    """
    if isinstance(node, dict):
        if set(node) == {"$sha256"}:
            return _digest(root, str(node["$sha256"]))
        return {k: _substitute(v, root) for k, v in node.items()}
    if isinstance(node, list):
        return [_substitute(v, root) for v in node]
    return node


def build(root: Path, manifest: dict, files: dict | None = None) -> Path:
    root.mkdir(parents=True)
    for filename, payload in (files or {}).items():
        if isinstance(payload, str):
            (root / filename).write_text(payload, encoding="utf-8")
        else:
            _write(root, filename, payload)
    for filename, payload in (files or {}).items():
        if not isinstance(payload, str):
            _write(root, filename, _substitute(payload, root))
    _write(root, vp.MANIFEST_NAME, {"schema": vp.MANIFEST_SCHEMA, **_substitute(manifest, root)})
    return root


def outcomes(root: Path, rule: str) -> list[tuple[str, str]]:
    """The (state, basis) pairs a rule produced, in order."""
    return [(f["state"], f["basis"]) for f in vp.run(root).findings if f["rule"] == rule]


def details(root: Path, rule: str) -> list[str]:
    return [f["detail"] for f in vp.run(root).findings if f["rule"] == rule]


# --------------------------------------------------------------------------
# Artifact fragments reused across cases
# --------------------------------------------------------------------------

#: An OpenAI-compatible response body: `usage` is a provider field.
UP_PROVIDER = {"usage": {"total_tokens": 60}}
#: n8n's own estimate, under the key n8n uses when the provider returned none.
UP_ESTIMATE = {"tokenUsageEstimate": {"totalTokens": 32}}
#: A field no reference line knows.
UP_UNKNOWN = {"tokens": 7}


# --------------------------------------------------------------------------
# COUNTER-PROOFS of the three defects reproduced on f1d88ff
# --------------------------------------------------------------------------

#: (defect, name, rule, expected (state, basis) pairs, manifest, files, note)
#: Every entry leaves the artifacts untouched and lies in the manifest alone.
COUNTER_PROOFS: list[tuple[str, str, str, list[tuple[str, str]], dict, dict, str]] = [
    # ---- A : PROV-COUNT-01 never resolved value_from ----------------------
    (
        "A",
        "count-pointer-path-absent",
        "PROV-COUNT-01",
        [(MISSING, ART)],
        {
            "artifacts": [{"path": "up.json", "sha256": {"$sha256": "up.json"}}],
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "provider_count",
                    "evidence_field": "usage.total_tokens",
                    "value_from": "up.json#/THIS_FIELD_DOES_NOT_EXIST",
                }
            ],
        },
        {"up.json": UP_PROVIDER},
        "f1d88ff said SATISFIED and claimed to have read a provider count. The "
        "artifact is untouched; only the pointer lies.",
    ),
    (
        "A",
        "count-artifact-absent",
        "PROV-COUNT-01",
        [(MISSING, ART)],
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "provider_count",
                    "value_from": "gone.json#/usage/total_tokens",
                }
            ]
        },
        {},
        "the artifact named by the pointer is not in the dossier at all",
    ),
    (
        "A",
        "count-no-pointer-at-all",
        "PROV-COUNT-01",
        [(MISSING, MAN)],
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "provider_count",
                    "evidence_field": "usage.total_tokens",
                }
            ]
        },
        {},
        "f1d88ff concluded from field_kind alone. With no pointer there is "
        "nothing to read, and the manifest's own classification is not evidence.",
    ),
    (
        "A",
        "count-manifest-contradicts-the-reference",
        "PROV-COUNT-01",
        [(CONTRA, ART)],
        {
            "artifacts": [{"path": "up.json", "sha256": {"$sha256": "up.json"}}],
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "provider_count",
                    "value_from": "up.json#/tokenUsageEstimate/totalTokens",
                }
            ],
        },
        {"up.json": UP_ESTIMATE},
        "CONSTRUCTED: the manifest calls a host-estimate field a provider count. "
        "The reference line decides, not the manifest.",
    ),
    # ---- B : PROV-STAGE-01 believed drop_reason ---------------------------
    (
        "B",
        "stage-reason-in-no-artifact",
        "PROV-STAGE-01",
        [(CONTRA, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "tokenUsageEstimate.totalTokens",
                    "upstream_from": "up.json#/tokenUsageEstimate/totalTokens",
                    "downstream_from": "down.json#/tokenCount",
                    "downstream_status_from": "down.json#/status",
                    "downstream_declares_drop": True,
                    "drop_reason": "REASON_NOT_IN_ANY_ARTIFACT",
                }
            ]
        },
        {"up.json": UP_ESTIMATE, "down.json": {"status": "not_submitted_no_token_count"}},
        "f1d88ff said SATISFIED and asserted the downstream declared this reason. "
        "`downstream_declares_drop` is kept because that is the shape f1d88ff read; "
        "v2 ignores it and resolves the recorded status instead. The artifacts are "
        "untouched; only drop_reason lies.",
    ),
    (
        "B",
        "stage-downstream-piece-absent",
        "PROV-STAGE-01",
        [(MISSING, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "n",
                    "upstream_from": "up.json#/tokenUsageEstimate/totalTokens",
                    "downstream_from": "gone.json#/tokenCount",
                    "downstream_status_from": "gone.json#/status",
                    "downstream_declares_drop": True,
                    "drop_reason": "not_submitted_unverified_token_count",
                }
            ]
        },
        {"up.json": UP_ESTIMATE},
        "a missing downstream artifact must NOT be reported as a silent loss",
    ),
    (
        "B",
        "stage-no-status-pointer",
        "PROV-STAGE-01",
        [(MISSING, MAN)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "n",
                    "upstream_from": "up.json#/tokenUsageEstimate/totalTokens",
                    "downstream_from": "down.json#/tokenCount",
                    "downstream_declares_drop": True,
                    "drop_reason": "not_submitted_unverified_token_count",
                }
            ]
        },
        {"up.json": UP_ESTIMATE, "down.json": {"status": "not_submitted_unverified_token_count"}},
        "f1d88ff accepted `downstream_declares_drop: true` as a verification. "
        "The reason happens to be right HERE, and the rule still refuses: it was "
        "given no pointer, so it verified nothing.",
    ),
    # ---- C : PROV-EFFECT-01 took the manifest's word ----------------------
    (
        "C",
        "effect-manifest-claims-outputs-differ",
        "PROV-EFFECT-01",
        [(CONTRA, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "outputs_identical": False,
                    "declares_effect": True,
                    "a": {
                        "run": "A",
                        "value": 0.5,
                        "requested_from": "r.json#/runs/0/requested_temperature",
                        "recorded_from": "r.json#/runs/0/saved_temperature",
                        "output_digest_from": ["r.json#/runs/0/csv_sha256"],
                    },
                    "b": {
                        "run": "B",
                        "value": 2.0,
                        "requested_from": "r.json#/runs/1/requested_temperature",
                        "recorded_from": "r.json#/runs/1/saved_temperature",
                        "output_digest_from": ["r.json#/runs/1/csv_sha256"],
                    },
                }
            ]
        },
        {
            "r.json": {
                "runs": [
                    {
                        "requested_temperature": 0.5,
                        "saved_temperature": 0.5,
                        "csv_sha256": "a" * 64,
                    },
                    {
                        "requested_temperature": 2.0,
                        "saved_temperature": 2.0,
                        "csv_sha256": "a" * 64,
                    },
                ]
            }
        },
        "f1d88ff flipped to SATISFIED on `outputs_identical: false` with the "
        "artifact byte-identical. The digests in the artifact are equal, and they "
        "are what decides now. `declares_effect: false` is likewise ignored.",
    ),
    (
        "C",
        "effect-recorded-parameter-null",
        "PROV-EFFECT-01",
        [(INDET, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "seed",
                    "outputs_identical": True,
                    "declares_effect": False,
                    "a": {
                        "run": "A",
                        "value": 1,
                        "requested_from": "r.json#/runs/0/requested_seed",
                        "recorded_from": "r.json#/runs/0/saved_seed",
                        "output_digest_from": ["r.json#/runs/0/csv_sha256"],
                    },
                    "b": {
                        "run": "C",
                        "value": 2,
                        "requested_from": "r.json#/runs/1/requested_seed",
                        "recorded_from": "r.json#/runs/1/saved_seed",
                        "output_digest_from": ["r.json#/runs/1/csv_sha256"],
                    },
                }
            ]
        },
        {
            "r.json": {
                "runs": [
                    {"requested_seed": 1, "saved_seed": 1, "csv_sha256": "a" * 64},
                    {"requested_seed": 2, "saved_seed": None, "csv_sha256": "a" * 64},
                ]
            }
        },
        "the host did not export the value it was given: whether it was in force "
        "is not establishable, so the pair decides nothing",
    ),
    (
        "C",
        "effect-requested-differs-from-recorded",
        "PROV-EFFECT-01",
        [(INDET, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "outputs_identical": True,
                    "declares_effect": False,
                    "a": {
                        "run": "A",
                        "value": 0.5,
                        "requested_from": "r.json#/runs/0/requested_temperature",
                        "recorded_from": "r.json#/runs/0/saved_temperature",
                        "output_digest_from": ["r.json#/runs/0/csv_sha256"],
                    },
                    "b": {
                        "run": "B",
                        "value": 2.0,
                        "requested_from": "r.json#/runs/1/requested_temperature",
                        "recorded_from": "r.json#/runs/1/saved_temperature",
                        "output_digest_from": ["r.json#/runs/1/csv_sha256"],
                    },
                }
            ]
        },
        {
            "r.json": {
                "runs": [
                    {
                        "requested_temperature": 0.5,
                        "saved_temperature": 0.7,
                        "csv_sha256": "a" * 64,
                    },
                    {
                        "requested_temperature": 2.0,
                        "saved_temperature": 2.0,
                        "csv_sha256": "a" * 64,
                    },
                ]
            }
        },
        "the parameter actually in force is not established on one side",
    ),
]


@pytest.mark.parametrize(
    "defect,name,rule,expected,manifest,files,note",
    COUNTER_PROOFS,
    ids=[f"{c[0]}-{c[1]}" for c in COUNTER_PROOFS],
)
def test_counter_proof(tmp_path, defect, name, rule, expected, manifest, files, note):
    root = build(tmp_path / name, manifest, files)
    assert outcomes(root, rule) == expected, f"defect {defect}: {note}"


def test_the_counter_proofs_cover_all_three_defects():
    """Each reproduced defect must have at least one counter-proof."""
    covered = {entry[0] for entry in COUNTER_PROOFS}
    assert covered == {"A", "B", "C"}, (
        f"defects without a counter-proof: {{'A','B','C'}} - {covered}"
    )


# --------------------------------------------------------------------------
# DEVELOPMENT corpus -- every rule, a fault and a witness, plus the states the
# rule must refuse to collapse
# --------------------------------------------------------------------------

#: (case name, rule, expected (state, basis) pairs, manifest, files, note)
DEVELOPMENT: list[tuple[str, str, list[tuple[str, str]], dict, dict, str]] = [
    # ---- PROV-INTEGRITY-01 ------------------------------------------------
    (
        "integrity-altered",
        "PROV-INTEGRITY-01",
        [(CONTRA, ART)],
        {"artifacts": [{"path": "a.json", "sha256": "0" * 64}]},
        {"a.json": {"value": 1}},
        "CONSTRUCTED: the recorded digest is not the digest of the bytes",
    ),
    (
        "integrity-witness",
        "PROV-INTEGRITY-01",
        [(OK, ART)],
        {"artifacts": [{"path": "a.json", "sha256": {"$sha256": "a.json"}}]},
        {"a.json": {"value": 1}},
        "the same shape, digest taken from the bytes on disk",
    ),
    (
        "integrity-absent",
        "PROV-INTEGRITY-01",
        [(MISSING, ART)],
        {"artifacts": [{"path": "gone.json", "sha256": "0" * 64}]},
        {},
        "a declared artifact that is not there is MISSING_INPUT, not a contradiction",
    ),
    (
        "integrity-no-digest",
        "PROV-INTEGRITY-01",
        [(MISSING, ART)],
        {"artifacts": [{"path": "a.json"}]},
        {"a.json": {"value": 1}},
        "an artifact listed without a digest establishes nothing about its bytes",
    ),
    # ---- PROV-VERSION-01 --------------------------------------------------
    (
        "version-drift",
        "PROV-VERSION-01",
        [(CONTRA, MIX)],
        {
            "declared_versions": [
                {
                    "subject": "connector",
                    "declared_from": "catalog.json#/version",
                    "content_manifest": {"source": "npm index", "serves": "0.1.1"},
                }
            ]
        },
        {"catalog.json": {"version": "0.1.0"}},
        "CONSTRUCTED on the shape of the real n8n catalogue/npm drift. 🔴 `mixed`: "
        "the declaration is READ, the index is DECLARED -- no artifact here can "
        "settle what npm serves",
    ),
    (
        "version-aligned",
        "PROV-VERSION-01",
        [(OK, MIX)],
        {
            "declared_versions": [
                {
                    "subject": "connector",
                    "declared_from": "catalog.json#/version",
                    "content_manifest": {"source": "npm index", "serves": "0.1.1"},
                }
            ]
        },
        {"catalog.json": {"version": "0.1.1"}},
        "the witness: the declaration and the index agree",
    ),
    (
        "version-both-sides-read",
        "PROV-VERSION-01",
        [(CONTRA, ART)],
        {
            "declared_versions": [
                {
                    "subject": "connector",
                    "declared_from": "catalog.json#/version",
                    "content_manifest": {
                        "source": "a retained index snapshot",
                        "serves_from": "index.json#/dist-tags/latest",
                    },
                }
            ]
        },
        {"catalog.json": {"version": "0.1.1"}, "index.json": {"dist-tags": {"latest": "0.2.1"}}},
        "when the dossier RETAINS the index, both sides are read and the basis is "
        "`artifact` -- the honest upgrade of the case above",
    ),
    (
        "version-digest-only",
        "PROV-VERSION-01",
        [(INDET, MIX)],
        {
            "declared_versions": [
                {
                    "subject": "connector",
                    "declared": "0.1.0",
                    "content_manifest": {"source": "a tarball digest", "serves": None},
                }
            ]
        },
        {},
        "🔴 an isolated fingerprint does not recover a version: not a guess, not a pass",
    ),
    (
        "version-pointer-broken",
        "PROV-VERSION-01",
        [(MISSING, ART)],
        {
            "declared_versions": [
                {
                    "subject": "connector",
                    "declared_from": "catalog.json#/nowhere",
                    "content_manifest": {"source": "npm index", "serves": "0.1.1"},
                }
            ]
        },
        {"catalog.json": {"version": "0.1.1"}},
        "the manifest's own assertion is never substituted for an unresolved pointer",
    ),
    # ---- PROV-PARAM-01 ----------------------------------------------------
    (
        "param-divergent",
        "PROV-PARAM-01",
        [(CONTRA, ART)],
        {
            "parameters": [
                {
                    "run": "C",
                    "name": "seed",
                    "requested_from": "receipt.json#/requested_seed",
                    "recorded_from": "resolved.json#/seed",
                }
            ]
        },
        {"receipt.json": {"requested_seed": 123}, "resolved.json": {"seed": None}},
        "CONSTRUCTED on the shape of MOLECULAR-02 run C",
    ),
    (
        "param-aligned",
        "PROV-PARAM-01",
        [(OK, ART)],
        {
            "parameters": [
                {
                    "run": "A",
                    "name": "seed",
                    "requested_from": "receipt.json#/requested_seed",
                    "recorded_from": "resolved.json#/seed",
                }
            ]
        },
        {"receipt.json": {"requested_seed": 123}, "resolved.json": {"seed": 123}},
        "the witness: supplied in the file, exported from the file",
    ),
    (
        "param-zero-is-a-value",
        "PROV-PARAM-01",
        [(OK, ART)],
        {
            "parameters": [
                {
                    "run": "A",
                    "name": "seed",
                    "requested_from": "receipt.json#/requested_seed",
                    "recorded_from": "resolved.json#/seed",
                }
            ]
        },
        {"receipt.json": {"requested_seed": 0}, "resolved.json": {"seed": 0}},
        "a legitimate difference from null: 0 is a recorded value and compares as one",
    ),
    (
        "param-null-recorded-is-not-an-absent-field",
        "PROV-PARAM-01",
        [(CONTRA, ART), (MISSING, ART)],
        {
            "parameters": [
                {
                    "run": "null-recorded",
                    "name": "seed",
                    "requested_from": "receipt.json#/requested_seed",
                    "recorded_from": "resolved.json#/seed",
                },
                {
                    "run": "field-absent",
                    "name": "seed",
                    "requested_from": "receipt.json#/requested_seed",
                    "recorded_from": "resolved.json#/no_such_field",
                },
            ]
        },
        {"receipt.json": {"requested_seed": 123}, "resolved.json": {"seed": None}},
        "🔴 THE distinction: an explicit null is a RECORDED value and contradicts "
        "the request; an absent field is MISSING_INPUT. Same artifact, two states",
    ),
    (
        "param-pointer-broken",
        "PROV-PARAM-01",
        [(MISSING, ART)],
        {
            "parameters": [
                {
                    "run": "A",
                    "name": "seed",
                    "requested_from": "receipt.json#/requested_seed",
                    "recorded_from": "resolved.json#/nowhere",
                }
            ]
        },
        {"receipt.json": {"requested_seed": 123}, "resolved.json": {"seed": 123}},
        "an unresolvable record is not an absent parameter",
    ),
    # ---- PROV-COUNT-01 ----------------------------------------------------
    (
        "count-estimate-claimed-as-provider",
        "PROV-COUNT-01",
        [(CONTRA, ART)],
        {
            "artifacts": [{"path": "up.json", "sha256": {"$sha256": "up.json"}}],
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "host_estimate",
                    "value_from": "up.json#/tokenUsageEstimate/totalTokens",
                }
            ],
        },
        {"up.json": UP_ESTIMATE},
        "CONSTRUCTED: the host's own estimate presented as the provider's count",
    ),
    (
        "count-provider-and-estimate",
        "PROV-COUNT-01",
        [(OK, ART), (OK, ART)],
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "provider_count",
                    "value_from": "p.json#/usage/total_tokens",
                },
                {
                    "id": "t2",
                    "claimed_source": "host_estimate",
                    "field_kind": "host_estimate",
                    "value_from": "e.json#/tokenUsageEstimate/totalTokens",
                },
            ]
        },
        {"p.json": UP_PROVIDER, "e.json": UP_ESTIMATE},
        "two witnesses: each quantity claimed as what its field actually is, and each value read",
    ),
    (
        "count-field-unknown-to-the-reference",
        "PROV-COUNT-01",
        [(INDET, ART)],
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "value_from": "u.json#/tokens",
                }
            ]
        },
        {"u.json": UP_UNKNOWN},
        "🔴 the value IS read; what cannot be established is where it came from. "
        "Never guessed from the shape of the field name",
    ),
    (
        "count-no-claim",
        "PROV-COUNT-01",
        [(MISSING, MAN)],
        {"quantities": [{"id": "t1", "value_from": "p.json#/usage/total_tokens"}]},
        {"p.json": UP_PROVIDER},
        "a quantity with no declared source has no claim to check",
    ),
    (
        "count-provider-claimed-as-estimate",
        "PROV-COUNT-01",
        [(CONTRA, ART)],
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "host_estimate",
                    "value_from": "p.json#/usage/total_tokens",
                }
            ]
        },
        {"p.json": UP_PROVIDER},
        "CONSTRUCTED, the other direction: under-claiming is a false provenance too",
    ),
    # ---- PROV-STAGE-01 ----------------------------------------------------
    (
        "stage-silent-loss",
        "PROV-STAGE-01",
        [(CONTRA, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "total_tokens",
                    "upstream_from": "up.json#/usage/total_tokens",
                    "downstream_from": "down.json#/tokenCount",
                    "downstream_status_from": "down.json#/status",
                }
            ]
        },
        {"up.json": UP_PROVIDER, "down.json": {"other": 1}},
        "CONSTRUCTED on the shape of the n8n sub-node loss, with the declaration removed",
    ),
    (
        "stage-declared-loss",
        "PROV-STAGE-01",
        [(OK, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "tokenUsageEstimate.totalTokens",
                    "upstream_from": "up.json#/tokenUsageEstimate/totalTokens",
                    "downstream_from": "down.json#/tokenCount",
                    "downstream_status_from": "down.json#/status",
                    "drop_reason": "not_submitted_unverified_token_count",
                }
            ]
        },
        {
            "up.json": UP_ESTIMATE,
            "down.json": {"status": "not_submitted_unverified_token_count"},
        },
        "the witness: the same loss, and the downstream RECORDS the reason the "
        "manifest declares. A declared loss is not a defect",
    ),
    (
        "stage-declared-loss-null-downstream",
        "PROV-STAGE-01",
        [(OK, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "n",
                    "upstream_from": "up.json#/tokenUsageEstimate/totalTokens",
                    "downstream_from": "down.json#/tokenCount",
                    "downstream_status_from": "down.json#/status",
                    "drop_reason": "not_submitted_unverified_token_count",
                }
            ]
        },
        {
            "up.json": UP_ESTIMATE,
            "down.json": {"tokenCount": None, "status": "not_submitted_unverified_token_count"},
        },
        "an explicit null downstream is a recorded absence, and the status is still read",
    ),
    (
        "stage-value-changed",
        "PROV-STAGE-01",
        [(CONTRA, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "total_tokens",
                    "upstream_from": "up.json#/n",
                    "downstream_from": "down.json#/n",
                }
            ]
        },
        {"up.json": {"n": 60}, "down.json": {"n": 600}},
        "CONSTRUCTED: the 60 -> 600 falsification the n8n dossier describes",
    ),
    (
        "stage-unchanged",
        "PROV-STAGE-01",
        [(OK, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "total_tokens",
                    "upstream_from": "up.json#/n",
                    "downstream_from": "down.json#/n",
                }
            ]
        },
        {"up.json": {"n": 60}, "down.json": {"n": 60}},
        "the witness: the value crosses unchanged",
    ),
    (
        "stage-downstream-records-no-status",
        "PROV-STAGE-01",
        [(CONTRA, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "n",
                    "upstream_from": "up.json#/tokenUsageEstimate/totalTokens",
                    "downstream_from": "down.json#/tokenCount",
                    "downstream_status_from": "down.json#/status",
                    "downstream_declares_drop": True,
                    "drop_reason": "not_submitted_unverified_token_count",
                }
            ]
        },
        {"up.json": UP_ESTIMATE, "down.json": {"other": 1}},
        "the value is gone AND the downstream records no status at that path: a "
        "genuine silent loss. NOT a counter-proof of defect B -- f1d88ff also said "
        "CONTRADICTION here, for a different reason",
    ),
    (
        "stage-upstream-unresolvable",
        "PROV-STAGE-01",
        [(MISSING, ART)],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "n",
                    "upstream_from": "up.json#/nowhere",
                    "downstream_from": "down.json#/n",
                }
            ]
        },
        {"up.json": {"n": 60}, "down.json": {"n": 60}},
        "nothing can be said about a transition whose upstream is not readable",
    ),
    # ---- PROV-RUNREF-01 ---------------------------------------------------
    (
        "runref-unknown",
        "PROV-RUNREF-01",
        [(CONTRA, MAN)],
        {"runs": [{"id": "A"}], "records": [{"id": "r1", "interaction_id": "i1", "run_ref": "B"}]},
        {},
        "CONSTRUCTED: a result attached to a run this dossier never declares. "
        "🔴 `manifest_internal`: both sides are declarations",
    ),
    (
        "runref-known",
        "PROV-RUNREF-01",
        [(OK, MAN)],
        {"runs": [{"id": "A"}], "records": [{"id": "r1", "interaction_id": "i1", "run_ref": "A"}]},
        {},
        "the witness: the same record, attached to a declared run",
    ),
    (
        "runref-read-from-artifact",
        "PROV-RUNREF-01",
        [(CONTRA, MIX)],
        {
            "runs": [{"id": "A"}],
            "records": [{"id": "r1", "interaction_id": "i1", "run_ref_from": "rec.json#/run"}],
        },
        {"rec.json": {"run": "B"}},
        "when the artifact carries the reference, it is read and the basis rises to `mixed`",
    ),
    (
        "runref-absent",
        "PROV-RUNREF-01",
        [(MISSING, MAN)],
        {"runs": [{"id": "A"}], "records": [{"id": "r1", "interaction_id": "i1"}]},
        {},
        "a record that names no run cannot be attached, right or wrong",
    ),
    # ---- PROV-DUP-01 ------------------------------------------------------
    (
        "dup-same-interaction",
        "PROV-DUP-01",
        [(CONTRA, MAN)],
        {
            "runs": [{"id": "A"}],
            "records": [
                {"id": "r1", "interaction_id": "i1", "run_ref": "A"},
                {"id": "r2", "interaction_id": "i1", "run_ref": "A"},
            ],
        },
        {},
        "CONSTRUCTED: one declared interaction identity under two records",
    ),
    (
        "dup-distinct",
        "PROV-DUP-01",
        [(OK, MAN)],
        {
            "runs": [{"id": "A"}],
            "records": [
                {"id": "r1", "interaction_id": "i1", "run_ref": "A"},
                {"id": "r2", "interaction_id": "i2", "run_ref": "A"},
            ],
        },
        {},
        "the witness: two records, two identities",
    ),
    (
        "dup-unnamed",
        "PROV-DUP-01",
        [(MISSING, MAN)],
        {"runs": [{"id": "A"}], "records": [{"id": "r1", "run_ref": "A"}]},
        {},
        "🔴 duplication cannot be ruled out for a record nothing identified",
    ),
    # ---- PROV-RESCORE-01 --------------------------------------------------
    (
        "rescore-source-gone",
        "PROV-RESCORE-01",
        [(CONTRA, ART)],
        {
            "rescorings": [
                {
                    "artifact": "new.json",
                    "initial_artifact": "old.json",
                    "initial_version": "5.0.0",
                    "new_version": "6.0.0",
                }
            ]
        },
        {"new.json": {"scoring_version": "6.0.0"}},
        "CONSTRUCTED: the rescored result is kept and the earlier one is not",
    ),
    (
        "rescore-one-version-two-results",
        "PROV-RESCORE-01",
        [(CONTRA, MAN), (MISSING, ART)],
        {
            "rescorings": [
                {
                    "artifact": "new.json",
                    "initial_artifact": "old.json",
                    "initial_version": "6.0.0",
                    "new_version": "6.0.0",
                }
            ]
        },
        {"new.json": {"x": 1}, "old.json": {"x": 0}},
        "CONSTRUCTED: reusing a version identifier for a different semantics. "
        "The lineage half is `manifest_internal` -- the versions are declared here",
    ),
    (
        "rescore-versions-read-from-artifacts",
        "PROV-RESCORE-01",
        [(CONTRA, ART), (MISSING, ART)],
        {
            "rescorings": [
                {
                    "artifact": "new.json",
                    "initial_artifact": "old.json",
                    "initial_version_from": "old.json#/scoring_version",
                    "new_version_from": "new.json#/scoring_version",
                }
            ]
        },
        {"new.json": {"scoring_version": "6.0.0"}, "old.json": {"scoring_version": "6.0.0"}},
        "the same fault, now read from the artifacts: basis rises to `artifact`",
    ),
    (
        "rescore-digest-unreproducible",
        "PROV-RESCORE-01",
        [(OK, MAN), (CONTRA, ART)],
        {
            "rescorings": [
                {
                    "artifact": "new.json",
                    "initial_artifact": "old.json",
                    "initial_version": "5.0.0",
                    "new_version": "6.0.0",
                    "source_digest_from": "new.json#/source_sha256",
                }
            ]
        },
        {
            "old.json": {"scoring_version": "5.0.0"},
            "new.json": {"scoring_version": "6.0.0", "source_sha256": "1" * 64},
        },
        "CONSTRUCTED witness for the source-digest reading. The lineage is green "
        "and the LINK is broken, and the two are reported separately",
    ),
    (
        "rescore-witness",
        "PROV-RESCORE-01",
        [(OK, ART), (OK, ART)],
        {
            "rescorings": [
                {
                    "artifact": "new.json",
                    "initial_artifact": "old.json",
                    "initial_version_from": "old.json#/scoring_version",
                    "new_version_from": "new.json#/scoring_version",
                    "source_digest_from": "new.json#/source_sha256",
                }
            ]
        },
        {
            "old.json": {"scoring_version": "5.0.0"},
            "new.json": {"scoring_version": "6.0.0", "source_sha256": {"$sha256": "old.json"}},
        },
        "the witness: both versions READ and the source digest reproducible",
    ),
    (
        "rescore-no-digest",
        "PROV-RESCORE-01",
        [(OK, MAN), (MISSING, ART)],
        {
            "rescorings": [
                {
                    "artifact": "new.json",
                    "initial_artifact": "old.json",
                    "initial_version": "5.0.0",
                    "new_version": "6.0.0",
                }
            ]
        },
        {"old.json": {"a": 1}, "new.json": {"b": 2}},
        "a lineage with no source digest: declared on versions, undecided on the link",
    ),
    # ---- PROV-EMPTY-01 ----------------------------------------------------
    (
        "empty-success",
        "PROV-EMPTY-01",
        [(CONTRA, MAN)],
        {"comparisons": [{"id": "c1", "fields_compared": 0, "outcome": "no_discrepancy"}]},
        {},
        "CONSTRUCTED: 'no discrepancy' over zero comparisons",
    ),
    (
        "empty-honest",
        "PROV-EMPTY-01",
        [(OK, MAN)],
        {"comparisons": [{"id": "c1", "fields_compared": 0, "outcome": "nothing_compared"}]},
        {},
        "the witness: zero comparisons, and the outcome says exactly that",
    ),
    (
        "empty-real-comparison",
        "PROV-EMPTY-01",
        [(OK, MAN)],
        {"comparisons": [{"id": "c1", "fields_compared": 6, "outcome": "no_discrepancy"}]},
        {},
        "the second witness: the six fields of the chatbot reconciliation",
    ),
    (
        "empty-counts-read-from-artifact",
        "PROV-EMPTY-01",
        [(CONTRA, ART)],
        {
            "comparisons": [
                {
                    "id": "c1",
                    "fields_compared_from": "report.json#/fields_compared",
                    "outcome_from": "report.json#/outcome",
                }
            ]
        },
        {"report.json": {"fields_compared": 0, "outcome": "no_discrepancy"}},
        "the same fault, read out of the comparison's own record",
    ),
    (
        "empty-boolean-is-not-a-count",
        "PROV-EMPTY-01",
        [(MISSING, MAN)],
        {"comparisons": [{"id": "c1", "fields_compared": True, "outcome": "no_discrepancy"}]},
        {},
        "True is not 1 here: a boolean cannot say how much was compared",
    ),
    # ---- PROV-EFFECT-01 ---------------------------------------------------
    (
        "effect-no-pair",
        "PROV-EFFECT-01",
        [(NA, ART)],
        {"artifacts": []},
        {},
        "🔴 a parameter's effect is not decidable on a single artifact",
    ),
    (
        "effect-declared-but-absent",
        "PROV-EFFECT-01",
        [(CONTRA, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {
                        "run": "A",
                        "requested_from": "r.json#/a/req",
                        "recorded_from": "r.json#/a/rec",
                        "output_digest_from": ["r.json#/a/csv"],
                    },
                    "b": {
                        "run": "B",
                        "requested_from": "r.json#/b/req",
                        "recorded_from": "r.json#/b/rec",
                        "output_digest_from": ["r.json#/b/csv"],
                    },
                }
            ]
        },
        {
            "r.json": {
                "a": {"req": 0.5, "rec": 0.5, "csv": "a" * 64},
                "b": {"req": 2.0, "rec": 2.0, "csv": "a" * 64},
            }
        },
        "CONSTRUCTED on the shape of MOLECULAR-02 run B, every input read",
    ),
    (
        "effect-outputs-differ",
        "PROV-EFFECT-01",
        [(OK, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {
                        "run": "A",
                        "requested_from": "r.json#/a/req",
                        "recorded_from": "r.json#/a/rec",
                        "output_digest_from": ["r.json#/a/csv"],
                    },
                    "b": {
                        "run": "B",
                        "requested_from": "r.json#/b/req",
                        "recorded_from": "r.json#/b/rec",
                        "output_digest_from": ["r.json#/b/csv"],
                    },
                }
            ]
        },
        {
            "r.json": {
                "a": {"req": 0.5, "rec": 0.5, "csv": "a" * 64},
                "b": {"req": 2.0, "rec": 2.0, "csv": "b" * 64},
            }
        },
        "the witness: the parameter differs and so do the recorded digests",
    ),
    (
        "effect-pair-varies-nothing",
        "PROV-EFFECT-01",
        [(NA, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "seed",
                    "a": {
                        "run": "A",
                        "requested_from": "r.json#/a/req",
                        "recorded_from": "r.json#/a/rec",
                        "output_digest_from": ["r.json#/a/csv"],
                    },
                    "b": {
                        "run": "C",
                        "requested_from": "r.json#/b/req",
                        "recorded_from": "r.json#/b/rec",
                        "output_digest_from": ["r.json#/b/csv"],
                    },
                }
            ]
        },
        {
            "r.json": {
                "a": {"req": 123, "rec": 123, "csv": "a" * 64},
                "b": {"req": 123, "rec": None, "csv": "a" * 64},
            }
        },
        "🔴 the seed case, read from the artifact: both sides REQUEST 123, so the "
        "pair varies nothing. Identical output must never be read as recovering a seed",
    ),
    (
        "effect-digest-pointer-broken",
        "PROV-EFFECT-01",
        [(MISSING, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {
                        "run": "A",
                        "requested_from": "r.json#/a/req",
                        "recorded_from": "r.json#/a/rec",
                        "output_digest_from": ["r.json#/a/nowhere"],
                    },
                    "b": {
                        "run": "B",
                        "requested_from": "r.json#/b/req",
                        "recorded_from": "r.json#/b/rec",
                        "output_digest_from": ["r.json#/b/csv"],
                    },
                }
            ]
        },
        {
            "r.json": {
                "a": {"req": 0.5, "rec": 0.5, "csv": "a" * 64},
                "b": {"req": 2.0, "rec": 2.0, "csv": "a" * 64},
            }
        },
        "whether the outputs differ cannot be read, so nothing is concluded",
    ),
    (
        "effect-no-digests-declared",
        "PROV-EFFECT-01",
        [(MISSING, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "outputs_identical": True,
                    "a": {
                        "run": "A",
                        "requested_from": "r.json#/a/req",
                        "recorded_from": "r.json#/a/rec",
                    },
                    "b": {
                        "run": "B",
                        "requested_from": "r.json#/b/req",
                        "recorded_from": "r.json#/b/rec",
                    },
                }
            ]
        },
        {"r.json": {"a": {"req": 0.5, "rec": 0.5}, "b": {"req": 2.0, "rec": 2.0}}},
        "🔴 `outputs_identical` is present and is NOT used: with no digests to read, "
        "the rule refuses rather than believing it",
    ),
    (
        "effect-requested-unresolvable",
        "PROV-EFFECT-01",
        [(MISSING, ART)],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {"run": "A", "requested_from": "r.json#/a/nowhere"},
                    "b": {"run": "B", "requested_from": "r.json#/b/req"},
                }
            ]
        },
        {"r.json": {"a": {"req": 0.5}, "b": {"req": 2.0}}},
        "one side without a readable request is not a pair varying one parameter",
    ),
]


@pytest.mark.parametrize(
    "name,rule,expected,manifest,files,note",
    DEVELOPMENT,
    ids=[case[0] for case in DEVELOPMENT],
)
def test_development_case(tmp_path, name, rule, expected, manifest, files, note):
    root = build(tmp_path / name, manifest, files)
    assert outcomes(root, rule) == expected, note


# --------------------------------------------------------------------------
# The dossier itself must be readable before anything is judged
# --------------------------------------------------------------------------


def test_a_missing_manifest_is_refused_not_passed(tmp_path):
    (tmp_path / "empty").mkdir()
    with pytest.raises(vp.DossierError):
        vp.run(tmp_path / "empty")
    assert vp.main([str(tmp_path / "empty")]) == 3


def test_a_foreign_schema_is_refused(tmp_path):
    root = tmp_path / "foreign"
    root.mkdir()
    _write(root, vp.MANIFEST_NAME, {"schema": "someone.elses.manifest/9"})
    with pytest.raises(vp.DossierError) as excinfo:
        vp.run(root)
    assert "someone.elses.manifest/9" in str(excinfo.value)


def test_an_unparseable_manifest_is_refused(tmp_path):
    root = tmp_path / "broken"
    root.mkdir()
    (root / vp.MANIFEST_NAME).write_text("{not json", encoding="utf-8")
    with pytest.raises(vp.DossierError):
        vp.run(root)


def test_the_declared_json_tolerance_is_never_guessed(tmp_path):
    """A log with JSON appended parses only when the dossier declares the quirk."""
    root = tmp_path / "quirk"
    root.mkdir()
    (root / "log.json").write_text("startup noise\n" + json.dumps({"n": 7}), encoding="utf-8")
    manifest = {
        "schema": vp.MANIFEST_SCHEMA,
        "artifacts": [{"path": "log.json", "sha256": _digest(root, "log.json")}],
        "parameters": [
            {
                "run": "A",
                "name": "n",
                "requested_from": "log.json#/n",
                "recorded_from": "log.json#/n",
            }
        ],
    }
    _write(root, vp.MANIFEST_NAME, manifest)
    assert outcomes(root, "PROV-PARAM-01") == [(MISSING, ART)]
    assert "does not parse as JSON" in details(root, "PROV-PARAM-01")[0]

    manifest["artifacts"][0]["json_from_first_brace"] = True
    _write(root, vp.MANIFEST_NAME, manifest)
    assert outcomes(root, "PROV-PARAM-01") == [(OK, ART)]


def test_the_four_pointer_failures_are_named_apart(tmp_path):
    """🔴 Four distinct repairs, four distinct sentences."""
    root = build(
        tmp_path / "four",
        {
            "parameters": [
                {
                    "run": "1",
                    "name": "p",
                    "requested_from": "a.json#/x",
                    "recorded_from": "gone.json#/x",
                },
                {
                    "run": "2",
                    "name": "p",
                    "requested_from": "a.json#/x",
                    "recorded_from": "a.json#/nope",
                },
                {
                    "run": "3",
                    "name": "p",
                    "requested_from": "a.json#/x",
                    "recorded_from": "not-a-pointer",
                },
                {"run": "4", "name": "p", "requested_from": "a.json#/x"},
            ]
        },
        {"a.json": {"x": 1}},
    )
    said = details(root, "PROV-PARAM-01")
    assert vp.FILE_ABSENT in said[0]
    assert vp.PATH_ABSENT in said[1]
    assert vp.MALFORMED in said[2]
    assert vp.NO_POINTER in said[3]
    assert len({vp.FILE_ABSENT, vp.PATH_ABSENT, vp.MALFORMED, vp.NO_POINTER}) == 4


# --------------------------------------------------------------------------
# The structural guard against the whole defect class
# --------------------------------------------------------------------------


def _every_corpus_dossier(tmp_path):
    for index, (name, _, _, manifest, files, _note) in enumerate(DEVELOPMENT):
        yield build(tmp_path / f"dev-{index}-{name}", manifest, files)
    for index, (_, name, _, _, manifest, files, _note) in enumerate(COUNTER_PROOFS):
        yield build(tmp_path / f"cp-{index}-{name}", manifest, files)
    for relative, _, _ in CONFIRMATION:
        yield ROOT / relative


def test_no_artifact_conclusion_without_something_actually_read(tmp_path):
    """🔴 The invariant the three defects all violated.

    A finding that claims `basis: artifact` and concludes SATISFIED or
    CONTRADICTION must name at least one pointer it resolved.

    ⚠ Two rules conclude from the FILESYSTEM rather than from a pointer, and
    they are named here rather than waved through: `PROV-INTEGRITY-01` hashes
    the bytes of a declared artifact, and `PROV-RESCORE-01` checks whether the
    rescored source is retained at all. Both must still name the file in
    `evidence`. 🔴 The three rules the defects lived in -- `PROV-COUNT-01`,
    `PROV-STAGE-01`, `PROV-EFFECT-01` -- get no exception: a pointer is the
    only thing that grounds them.
    """
    READS_THE_FILESYSTEM = {"PROV-INTEGRITY-01", "PROV-RESCORE-01"}
    offenders = []
    for root in _every_corpus_dossier(tmp_path):
        for finding in vp.run(root).findings:
            if finding["basis"] != ART or finding["state"] not in (OK, CONTRA):
                continue
            if finding["read_from"]:
                continue
            if finding["rule"] in READS_THE_FILESYSTEM:
                assert finding["evidence"], finding
                continue
            offenders.append((root.name, finding["rule"], finding["subject"]))
    assert offenders == [], f"artifact-basis conclusions with nothing read: {offenders}"


def test_a_manifest_only_conclusion_is_always_named_as_such(tmp_path):
    """Every `manifest_internal` verdict is repeated in `not_established`."""
    for root in _every_corpus_dossier(tmp_path):
        report = vp.run(root)
        listed = vp.not_established(report)
        for finding in report.findings:
            if finding["basis"] == MAN and finding["state"] in (OK, CONTRA):
                assert any(
                    finding["rule"] in line and "MANIFEST'S INTERNAL CONSISTENCY" in line
                    for line in listed
                ), f"{root.name}: {finding['rule']} on {finding['subject']} is not named"


# --------------------------------------------------------------------------
# The report's own honesty
# --------------------------------------------------------------------------


def test_an_empty_dossier_is_all_not_applicable_and_never_a_verdict(tmp_path):
    root = build(tmp_path / "nothing", {})
    report = vp.run(root)
    assert report.count(CONTRA) == 0
    assert report.count(OK) == 0
    assert report.count(NA) == len(vp.RULES)
    text = vp.synthesis(report, root)
    assert "not a verdict of correct provenance" in text
    assert "provenance is correct" not in text.lower()


def test_every_rule_publishes_an_id_and_a_version(tmp_path):
    root = build(tmp_path / "ids", {})
    report = vp.run(root)
    assert {f["rule"] for f in report.findings} == {vp.rule_id(rule) for rule in vp.RULES}
    assert all(f["rule_version"] for f in report.findings)
    payload = vp.build_payload(report, root)
    assert len(payload["rules_executed"]) == len(vp.RULES)
    assert payload["schema"].endswith("/2")


def test_the_report_publishes_the_field_provenance_reference(tmp_path):
    """🔴 The table that decides a count's origin must travel with the verdict."""
    root = build(tmp_path / "reference", {})
    published = vp.build_payload(vp.run(root), root)["field_provenance_reference"]
    assert published["tokenUsageEstimate"]["kind"] == "host_estimate"
    assert published["usage"]["kind"] == "provider_count"
    assert all(entry["authority"] for entry in published.values())


def test_the_reference_never_matches_on_a_substring():
    """`usage_estimate` is not `usage`, and a substring rule would say it is."""
    kind, _ = vp.classify_pointer("f.json#/body/usage_estimate/total")
    assert kind is None
    kind, _ = vp.classify_pointer("f.json#/body/usage/total_tokens")
    assert kind == "provider_count"


def test_not_established_names_every_undecided_finding(tmp_path):
    root = build(
        tmp_path / "not-established",
        {
            "quantities": [
                {"id": "t1", "claimed_source": "provider_published", "value_from": "u.json#/tokens"}
            ]
        },
        {"u.json": UP_UNKNOWN},
    )
    listed = vp.not_established(vp.run(root))
    assert any("PROV-COUNT-01 on t1" in line and "indeterminable" in line for line in listed)
    assert any(line.startswith("authenticity:") for line in listed)
    assert any(line.startswith("completeness:") for line in listed)


def test_the_synthesis_prints_on_a_narrow_console(tmp_path, capsys):
    """A verifier that dies while printing its findings is worse than a plain word."""
    root = build(
        tmp_path / "console",
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {
                        "run": "A",
                        "requested_from": "r.json#/a/req",
                        "recorded_from": "r.json#/a/rec",
                        "output_digest_from": ["r.json#/a/csv"],
                    },
                    "b": {
                        "run": "B",
                        "requested_from": "r.json#/b/req",
                        "recorded_from": "r.json#/b/rec",
                        "output_digest_from": ["r.json#/b/csv"],
                    },
                }
            ]
        },
        {
            "r.json": {
                "a": {"req": 0.5, "rec": 0.5, "csv": "a" * 64},
                "b": {"req": 2.0, "rec": 2.0, "csv": "a" * 64},
            }
        },
    )
    text = vp.synthesis(vp.run(root), root)
    text.encode("cp1252")  # the console that killed an earlier build
    assert vp.main([str(root)]) == 1
    assert "CONTRADICTION" in capsys.readouterr().out


# --------------------------------------------------------------------------
# CONFIRMATION corpus -- real retained artifacts of this repository
# --------------------------------------------------------------------------

#: The expectation is recorded here so a change in the artifacts shows up as a
#: test failure rather than as a quietly different report.
CONFIRMATION: list[tuple[str, int, str]] = [
    (
        "tools/provenance_fixtures/confirmation/molecular02_20261227",
        2,
        "run C's seed, and temperature with no observable effect on the A~B pair -- both "
        "PUBLISHED findings (reinvent4/docs/SEED_PROVENANCE.md, REINVENT4 issue #379), "
        "re-detected here on the UNMODIFIED receipt",
    ),
    (
        "integrations/n8n/evidence/demo_entreprise_20261208",
        0,
        "the token-count provenance holds across all three branches, including the "
        "native-field refusal and the sub-node loss",
    ),
    (
        "integrations/finrobot/evidence",
        2,
        "both rescored arms record a source digest that the stored bytes do not reproduce",
    ),
]


@pytest.mark.parametrize(
    "relative,expected,why", CONFIRMATION, ids=[c[0].split("/")[-1] for c in CONFIRMATION]
)
def test_the_real_dossiers_report_what_is_recorded_here(relative, expected, why):
    root = ROOT / relative
    assert root.is_dir(), f"{relative} is not in this checkout"
    found = [f for f in vp.run(root).findings if f["state"] == CONTRA]
    assert len(found) == expected, f"{relative}: expected {expected} ({why}), got {found}"


def test_the_n8n_counts_are_read_from_the_execution_record():
    """🔴 The values, not the manifest's labels: 60 provider, 32 estimate, 2 native."""
    report = vp.run(ROOT / "integrations/n8n/evidence/demo_entreprise_20261208")
    counts = [f for f in report.findings if f["rule"] == "PROV-COUNT-01"]
    assert [f["state"] for f in counts] == [OK, OK, OK]
    assert all(f["basis"] == ART and f["read_from"] for f in counts)
    joined = " ".join(f["detail"] for f in counts)
    assert "value 60 read from a provider field" in joined
    assert "value 32 read from a host-estimate field" in joined
    assert "value 2 read from a provider field" in joined


def test_the_n8n_drop_reasons_are_read_from_the_artifacts():
    """Each declared loss is confronted with the status the downstream records."""
    report = vp.run(ROOT / "integrations/n8n/evidence/demo_entreprise_20261208")
    stages = [f for f in report.findings if f["rule"] == "PROV-STAGE-01"]
    assert [f["state"] for f in stages] == [OK, OK, OK, OK]
    assert all(f["basis"] == ART for f in stages)
    declared = [f for f in stages if "RECORDS that absence" in f["detail"]]
    assert len(declared) == 3
    assert all(len(f["read_from"]) >= 3 for f in declared)


def test_the_n8n_dossier_keeps_its_indeterminable_reading():
    """🔴 A tarball digest is not a version, and the tool must not fill the gap."""
    report = vp.run(ROOT / "integrations/n8n/evidence/demo_entreprise_20261208")
    version = [f for f in report.findings if f["rule"] == "PROV-VERSION-01"]
    assert [(f["state"], f["basis"]) for f in version] == [(INDET, MIX)]


def test_the_finrobot_version_lineage_is_read_and_the_link_is_not_reproducible():
    """Both halves of PROV-RESCORE-01 report separately, on the same artifacts."""
    report = vp.run(ROOT / "integrations/finrobot/evidence")
    rescore = [f for f in report.findings if f["rule"] == "PROV-RESCORE-01"]
    lineage = [f for f in rescore if "#source-digest" not in f["subject"]]
    links = [f for f in rescore if "#source-digest" in f["subject"]]
    assert [(f["state"], f["basis"]) for f in lineage] == [(OK, ART), (OK, ART)]
    assert [(f["state"], f["basis"]) for f in links] == [(CONTRA, ART), (CONTRA, ART)]


def test_the_molecular_seed_pair_is_not_read_as_recovering_a_seed():
    """The real receipt carries A~C at the same REQUESTED seed. It binds on nothing."""
    report = vp.run(ROOT / "tools/provenance_fixtures/confirmation/molecular02_20261227")
    seed_pair = [f for f in report.findings if f["subject"].startswith("seed:")]
    assert [(f["state"], f["basis"]) for f in seed_pair] == [(NA, ART)]
    assert "both sides REQUEST seed = 123" in seed_pair[0]["detail"]


def test_the_molecular_effect_finding_reads_the_recorded_digests():
    report = vp.run(ROOT / "tools/provenance_fixtures/confirmation/molecular02_20261227")
    effect = [f for f in report.findings if f["subject"].startswith("temperature:")]
    assert [(f["state"], f["basis"]) for f in effect] == [(CONTRA, ART)]
    assert "recorded digest(s) per side are identical" in effect[0]["detail"]
    assert "does NOT prove the parameter was not applied" in effect[0]["detail"]
    # 2 requested + 2 recorded + 4 output digests, all resolved
    assert len(effect[0]["read_from"]) == 8


# --------------------------------------------------------------------------
# What this corpus measures, as counts over this corpus and nothing else
# --------------------------------------------------------------------------


def test_the_corpus_measures_its_own_coverage():
    """Every rule must have BOTH a fault and a legitimate witness here.

    🔴 A rule shown only on a fault has never been shown to discriminate: a rule
    that fires on everything detects nothing. The two sets below are derived
    from `DEVELOPMENT`, not restated from it.
    """
    with_fault = {
        rule for _, rule, expected, *_ in DEVELOPMENT if any(s == CONTRA for s, _ in expected)
    }
    with_witness = {
        rule
        for _, rule, expected, *_ in DEVELOPMENT
        if expected and all(s == OK for s, _ in expected)
    }
    declared = {vp.rule_id(rule) for rule in vp.RULES}

    assert declared - with_fault == set(), f"no faulty case for: {sorted(declared - with_fault)}"
    assert declared - with_witness == set(), (
        f"no legitimate witness for: {sorted(declared - with_witness)}"
    )


def test_no_witness_case_reports_a_contradiction(tmp_path):
    """False signals over this corpus, measured rather than assumed.

    A witness case is one whose expected states are all `SATISFIED`. If any rule
    fired a contradiction anywhere in such a dossier -- including a rule the case
    was not written for -- that is a false signal, and it is named.
    """
    false_signals = []
    for name, _, expected, manifest, files, _note in DEVELOPMENT:
        if not expected or not all(s == OK for s, _ in expected):
            continue
        root = build(tmp_path / f"witness-{name}", manifest, files)
        for finding in vp.run(root).findings:
            if finding["state"] == CONTRA:
                false_signals.append((name, finding["rule"], finding["detail"]))
    assert false_signals == [], f"false signals on witness dossiers: {false_signals}"


def test_every_faulty_case_is_caught_by_the_rule_it_targets(tmp_path):
    """Missed defects over this corpus, measured rather than assumed."""
    missed = []
    for name, rule, expected, manifest, files, _note in DEVELOPMENT:
        if not any(s == CONTRA for s, _ in expected):
            continue
        root = build(tmp_path / f"fault-{name}", manifest, files)
        if CONTRA not in [s for s, _ in outcomes(root, rule)]:
            missed.append((name, rule))
    assert missed == [], f"faulty cases this corpus does not catch: {missed}"

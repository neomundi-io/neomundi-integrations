"""The bounded corpus for `verify_provenance.py`, and what it measures.

## Two corpora, and they are not interchangeable

| corpus | what it is | what it may be cited for |
|---|---|---|
| **development** | the synthetic dossiers of `DEVELOPMENT`, written alongside the rules | that a rule fires on a fault, and does NOT fire on its witness |
| **confirmation** | the real retained artifacts of `CONFIRMATION`, committed in this repository | that a rule holds on data it was not shaped around |

🔴 One reading is explicitly excluded from the confirmation corpus and says so:
the source-digest reading of `PROV-RESCORE-01@1.1.0` was written **from** the
FinRobot mismatch, so FinRobot is *development* material for that reading. Its
discriminating witnesses are synthetic and live in `DEVELOPMENT`.

## What the counts say, and what they do not

`test_the_corpus_measures_its_own_coverage` derives from `DEVELOPMENT` which
rules actually have both a fault and a witness. 🔴 It reports **counts over
this corpus**, never a detection rate: a corpus of this size supports no claim
about defects outside it, and nothing here is asserted as a rate for exactly
that reason.

🔴 Every deliberately faulty dossier below is **constructed**, and identified
as constructed. None of them is reported as a defect found at a third party.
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


def states(root: Path, rule: str) -> list[str]:
    return [f["state"] for f in vp.run(root).findings if f["rule"] == rule]


# --------------------------------------------------------------------------
# DEVELOPMENT corpus -- every rule, a fault and a witness, plus the states
# the rule must refuse to collapse
# --------------------------------------------------------------------------

#: (case name, rule, expected states for that rule, manifest, files, note)
DEVELOPMENT: list[tuple[str, str, list[str], dict, dict, str]] = [
    # ---- PROV-INTEGRITY-01 ------------------------------------------------
    (
        "integrity-altered",
        "PROV-INTEGRITY-01",
        [CONTRA],
        {"artifacts": [{"path": "a.json", "sha256": "0" * 64}]},
        {"a.json": {"value": 1}},
        "CONSTRUCTED: the recorded digest is not the digest of the bytes",
    ),
    (
        "integrity-witness",
        "PROV-INTEGRITY-01",
        [OK],
        {"artifacts": [{"path": "a.json", "sha256": {"$sha256": "a.json"}}]},
        {"a.json": {"value": 1}},
        "the same shape, digest taken from the bytes on disk",
    ),
    (
        "integrity-absent",
        "PROV-INTEGRITY-01",
        [MISSING],
        {"artifacts": [{"path": "gone.json", "sha256": "0" * 64}]},
        {},
        "a declared artifact that is not there is MISSING_INPUT, not a contradiction",
    ),
    (
        "integrity-no-digest",
        "PROV-INTEGRITY-01",
        [MISSING],
        {"artifacts": [{"path": "a.json"}]},
        {"a.json": {"value": 1}},
        "an artifact listed without a digest establishes nothing about its bytes",
    ),
    # ---- PROV-VERSION-01 --------------------------------------------------
    (
        "version-drift",
        "PROV-VERSION-01",
        [CONTRA],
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
        "CONSTRUCTED on the shape of the real n8n catalogue/npm drift of 2026-12-28",
    ),
    (
        "version-aligned",
        "PROV-VERSION-01",
        [OK],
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
        "version-digest-only",
        "PROV-VERSION-01",
        [INDET],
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
        [MISSING],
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
        [CONTRA],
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
        [OK],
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
        [OK],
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
        "param-pointer-broken",
        "PROV-PARAM-01",
        [MISSING],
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
        "count-estimate-as-provider",
        "PROV-COUNT-01",
        [CONTRA],
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "host_estimate",
                    "evidence_field": "tokenUsageEstimate.totalTokens",
                }
            ]
        },
        {},
        "CONSTRUCTED: the host's own estimate presented as the provider's count",
    ),
    (
        "count-provider-and-estimate",
        "PROV-COUNT-01",
        [OK, OK],
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "provider_count",
                    "evidence_field": "usage.total_tokens",
                },
                {
                    "id": "t2",
                    "claimed_source": "host_estimate",
                    "field_kind": "host_estimate",
                    "evidence_field": "tokenUsageEstimate.totalTokens",
                },
            ]
        },
        {},
        "two witnesses: each quantity claimed as what its field actually is",
    ),
    (
        "count-unknown-provenance",
        "PROV-COUNT-01",
        [INDET],
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "unknown",
                    "evidence_field": "tokens",
                }
            ]
        },
        {},
        "an undeclared field provenance leaves the claim undecided, never accepted",
    ),
    (
        "count-no-claim",
        "PROV-COUNT-01",
        [MISSING],
        {"quantities": [{"id": "t1", "evidence_field": "tokens"}]},
        {},
        "a quantity with no declared source cannot be read at all",
    ),
    # ---- PROV-STAGE-01 ----------------------------------------------------
    (
        "stage-silent-loss",
        "PROV-STAGE-01",
        [CONTRA],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "total_tokens",
                    "upstream_from": "up.json#/usage/total_tokens",
                    "downstream_from": "down.json#/tokenCount",
                }
            ]
        },
        {"up.json": {"usage": {"total_tokens": 60}}, "down.json": {"status": "no_count"}},
        "CONSTRUCTED on the shape of the n8n sub-node loss, with the declaration removed",
    ),
    (
        "stage-declared-loss",
        "PROV-STAGE-01",
        [OK],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "tokenUsageEstimate.totalTokens",
                    "upstream_from": "up.json#/tokenUsageEstimate/totalTokens",
                    "downstream_from": "down.json#/tokenCount",
                    "downstream_declares_drop": True,
                    "drop_reason": "not_submitted_unverified_token_count",
                }
            ]
        },
        {"up.json": {"tokenUsageEstimate": {"totalTokens": 32}}, "down.json": {"status": "x"}},
        "the witness: the same loss, named downstream. A declared loss is not a defect",
    ),
    (
        "stage-value-changed",
        "PROV-STAGE-01",
        [CONTRA],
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
        [OK],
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
        "stage-drop-without-reason",
        "PROV-STAGE-01",
        [MISSING],
        {
            "stage_transitions": [
                {
                    "id": "s1",
                    "value_name": "n",
                    "upstream_from": "up.json#/n",
                    "downstream_from": "down.json#/n",
                    "downstream_declares_drop": True,
                }
            ]
        },
        {"up.json": {"n": 60}, "down.json": {}},
        "'it was dropped' with no reason is not a declaration a reviewer can use",
    ),
    # ---- PROV-RUNREF-01 ---------------------------------------------------
    (
        "runref-unknown",
        "PROV-RUNREF-01",
        [CONTRA],
        {"runs": [{"id": "A"}], "records": [{"id": "r1", "interaction_id": "i1", "run_ref": "B"}]},
        {},
        "CONSTRUCTED: a result attached to a run this dossier never declares",
    ),
    (
        "runref-known",
        "PROV-RUNREF-01",
        [OK],
        {"runs": [{"id": "A"}], "records": [{"id": "r1", "interaction_id": "i1", "run_ref": "A"}]},
        {},
        "the witness: the same record, attached to a declared run",
    ),
    (
        "runref-absent",
        "PROV-RUNREF-01",
        [MISSING],
        {"runs": [{"id": "A"}], "records": [{"id": "r1", "interaction_id": "i1"}]},
        {},
        "a record that names no run cannot be attached, right or wrong",
    ),
    # ---- PROV-DUP-01 ------------------------------------------------------
    (
        "dup-same-interaction",
        "PROV-DUP-01",
        [CONTRA],
        {
            "runs": [{"id": "A"}],
            "records": [
                {"id": "r1", "interaction_id": "i1", "run_ref": "A"},
                {"id": "r2", "interaction_id": "i1", "run_ref": "A"},
            ],
        },
        {},
        "CONSTRUCTED: one interaction identity under two records",
    ),
    (
        "dup-distinct",
        "PROV-DUP-01",
        [OK],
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
        [MISSING],
        {"runs": [{"id": "A"}], "records": [{"id": "r1", "run_ref": "A"}]},
        {},
        "🔴 duplication cannot be ruled out for a record nothing identified",
    ),
    # ---- PROV-RESCORE-01 --------------------------------------------------
    (
        "rescore-source-gone",
        "PROV-RESCORE-01",
        [CONTRA],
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
        [CONTRA, MISSING],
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
        "CONSTRUCTED: reusing a version identifier for a different semantics",
    ),
    (
        "rescore-digest-unreproducible",
        "PROV-RESCORE-01",
        [OK, CONTRA],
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
        "CONSTRUCTED witness for the 1.1.0 reading. The lineage is green and the "
        "LINK is broken, and the two are reported separately",
    ),
    (
        "rescore-witness",
        "PROV-RESCORE-01",
        [OK, OK],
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
            "new.json": {"scoring_version": "6.0.0", "source_sha256": {"$sha256": "old.json"}},
        },
        "the witness: both versions retained AND the source digest reproducible",
    ),
    (
        "rescore-no-digest",
        "PROV-RESCORE-01",
        [OK, MISSING],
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
        "a lineage with no source digest: green on versions, undecided on the link",
    ),
    # ---- PROV-EMPTY-01 ----------------------------------------------------
    (
        "empty-success",
        "PROV-EMPTY-01",
        [CONTRA],
        {"comparisons": [{"id": "c1", "fields_compared": 0, "outcome": "no_discrepancy"}]},
        {},
        "CONSTRUCTED: 'no discrepancy' over zero comparisons",
    ),
    (
        "empty-honest",
        "PROV-EMPTY-01",
        [OK],
        {"comparisons": [{"id": "c1", "fields_compared": 0, "outcome": "nothing_compared"}]},
        {},
        "the witness: zero comparisons, and the outcome says exactly that",
    ),
    (
        "empty-real-comparison",
        "PROV-EMPTY-01",
        [OK],
        {"comparisons": [{"id": "c1", "fields_compared": 6, "outcome": "no_discrepancy"}]},
        {},
        "the second witness: the six fields of the chatbot reconciliation",
    ),
    (
        "empty-boolean-is-not-a-count",
        "PROV-EMPTY-01",
        [MISSING],
        {"comparisons": [{"id": "c1", "fields_compared": True, "outcome": "no_discrepancy"}]},
        {},
        "True is not 1 here: a boolean cannot say how much was compared",
    ),
    # ---- PROV-EFFECT-01 ---------------------------------------------------
    (
        "effect-no-pair",
        "PROV-EFFECT-01",
        [NA],
        {"artifacts": []},
        {},
        "🔴 a parameter's effect is not decidable on a single artifact",
    ),
    (
        "effect-declared-but-absent",
        "PROV-EFFECT-01",
        [CONTRA],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {"run": "A", "value": 0.5},
                    "b": {"run": "B", "value": 2.0},
                    "outputs_identical": True,
                    "declares_effect": True,
                }
            ]
        },
        {},
        "CONSTRUCTED on the shape of MOLECULAR-02 run B",
    ),
    (
        "effect-outputs-differ",
        "PROV-EFFECT-01",
        [OK],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {"run": "A", "value": 0.5},
                    "b": {"run": "B", "value": 2.0},
                    "outputs_identical": False,
                    "declares_effect": True,
                }
            ]
        },
        {},
        "the witness: the parameter differs and so do the outputs",
    ),
    (
        "effect-pair-varies-nothing",
        "PROV-EFFECT-01",
        [NA],
        {
            "paired_comparisons": [
                {
                    "parameter": "seed",
                    "a": {"run": "A", "value": 123},
                    "b": {"run": "C", "value": 123},
                    "outputs_identical": True,
                    "declares_effect": True,
                }
            ]
        },
        {},
        "🔴 the seed case: identical output across the SAME value must never be "
        "read as recovering the seed",
    ),
    (
        "effect-outcome-unrecorded",
        "PROV-EFFECT-01",
        [MISSING],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {"run": "A", "value": 0.5},
                    "b": {"run": "B", "value": 2.0},
                }
            ]
        },
        {},
        "a pair that does not say whether the outputs matched decides nothing",
    ),
    (
        "effect-pair-half-declared",
        "PROV-EFFECT-01",
        [MISSING],
        {
            "paired_comparisons": [
                {
                    "parameter": "temperature",
                    "a": {"run": "A", "value": 0.5},
                    "b": {"run": "B"},
                    "outputs_identical": True,
                    "declares_effect": True,
                }
            ]
        },
        {},
        "one side without a value is not a pair varying one parameter",
    ),
]


@pytest.mark.parametrize(
    "name,rule,expected,manifest,files,note",
    DEVELOPMENT,
    ids=[case[0] for case in DEVELOPMENT],
)
def test_development_case(tmp_path, name, rule, expected, manifest, files, note):
    root = build(tmp_path / name, manifest, files)
    assert states(root, rule) == expected, note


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
    assert states(root, "PROV-PARAM-01") == [MISSING]

    manifest["artifacts"][0]["json_from_first_brace"] = True
    _write(root, vp.MANIFEST_NAME, manifest)
    assert states(root, "PROV-PARAM-01") == [OK]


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
    assert len(vp.build_payload(report, root)["rules_executed"]) == len(vp.RULES)


def test_not_established_names_every_undecided_finding(tmp_path):
    root = build(
        tmp_path / "not-established",
        {
            "quantities": [
                {
                    "id": "t1",
                    "claimed_source": "provider_published",
                    "field_kind": "unknown",
                    "evidence_field": "tokens",
                }
            ]
        },
    )
    listed = vp.not_established(vp.run(root))
    assert any("PROV-COUNT-01 on t1" in line and "indeterminable" in line for line in listed)
    assert any(line.startswith("authenticity:") for line in listed)
    assert any(line.startswith("completeness:") for line in listed)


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


def test_the_n8n_dossier_keeps_its_indeterminable_reading():
    """🔴 A tarball digest is not a version, and the tool must not fill the gap."""
    report = vp.run(ROOT / "integrations/n8n/evidence/demo_entreprise_20261208")
    assert [f["state"] for f in report.findings if f["rule"] == "PROV-VERSION-01"] == [INDET]


def test_the_finrobot_version_lineage_is_green_where_the_link_is_not():
    """Both halves of PROV-RESCORE-01 report separately, on the same artifacts."""
    report = vp.run(ROOT / "integrations/finrobot/evidence")
    rescore = [f for f in report.findings if f["rule"] == "PROV-RESCORE-01"]
    lineage = [f["state"] for f in rescore if "#source-digest" not in f["subject"]]
    links = [f["state"] for f in rescore if "#source-digest" in f["subject"]]
    assert lineage == [OK, OK]
    assert links == [CONTRA, CONTRA]


def test_the_molecular_seed_pair_is_not_read_as_recovering_a_seed():
    """The real receipt carries A~C at the same seed. It must bind on nothing."""
    report = vp.run(ROOT / "tools/provenance_fixtures/confirmation/molecular02_20261227")
    seed_pair = [f for f in report.findings if f["subject"].startswith("seed:")]
    assert [f["state"] for f in seed_pair] == [NA]


# --------------------------------------------------------------------------
# What this corpus measures, as counts over this corpus and nothing else
# --------------------------------------------------------------------------


def test_the_corpus_measures_its_own_coverage():
    """Every rule must have BOTH a fault and a legitimate witness here.

    🔴 A rule shown only on a fault has never been shown to discriminate: a
    rule that fires on everything detects nothing. The two sets below are
    derived from `DEVELOPMENT`, not restated from it.
    """
    with_fault = {rule for _, rule, expected, *_ in DEVELOPMENT if CONTRA in expected}
    with_witness = {
        rule
        for _, rule, expected, *_ in DEVELOPMENT
        if expected and all(state == OK for state in expected)
    }
    declared = {vp.rule_id(rule) for rule in vp.RULES}

    assert declared - with_fault == set(), f"no faulty case for: {sorted(declared - with_fault)}"
    assert declared - with_witness == set(), (
        f"no legitimate witness for: {sorted(declared - with_witness)}"
    )


def test_no_witness_case_reports_a_contradiction(tmp_path):
    """False signals over this corpus, measured rather than assumed.

    A witness case is one whose expected states are all `SATISFIED`. If any
    rule fired a contradiction anywhere in such a dossier -- including a rule
    the case was not written for -- that is a false signal, and it is named.
    """
    false_signals = []
    for name, _, expected, manifest, files, _note in DEVELOPMENT:
        if not expected or not all(state == OK for state in expected):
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
        if CONTRA not in expected:
            continue
        root = build(tmp_path / f"fault-{name}", manifest, files)
        if CONTRA not in states(root, rule):
            missed.append((name, rule))
    assert missed == [], f"faulty cases this corpus does not catch: {missed}"

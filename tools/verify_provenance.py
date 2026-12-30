"""Verify the provenance claims of a retained artifact dossier -- offline.

    python tools/verify_provenance.py <dossier>
    python tools/verify_provenance.py <dossier> --json report.json

## What this tool is for

A connector dossier keeps the artifacts of one observation: what was asked,
what the host recorded, what we read back. This tool answers one question per
rule: **does a provenance claim hold against the bytes that are actually
there?**

🔴 **It never emits a global "provenance is correct" verdict.** Each rule
reports its own state, and the report names, computed from the run itself,
what the run did NOT establish. A dossier whose essential parts were not
verified must not read as verified.

## Five states, and they never collapse into two

| state | what it asserts |
|---|---|
| `SATISFIED` | the claim holds, **within the scope this rule reads** |
| `CONTRADICTION` | two recorded facts disagree. This is a finding |
| `MISSING_INPUT` | the rule needs something the dossier does not carry |
| `INDETERMINABLE` | the inputs are present and the rule cannot decide |
| `NOT_APPLICABLE` | the dossier declares nothing this rule binds on |

⚠ `NOT_APPLICABLE` and `MISSING_INPUT` are deliberately distinct. "There is no
seed in this dossier" and "this dossier claims a seed and does not show it"
are not the same statement, and a verifier that merges them lets the second
hide behind the first.

## The manifest declares WHERE to look, the artifacts say WHAT is true

Every positional claim carries a pointer -- `file.json#/a/b/0` -- into an
artifact of the dossier. Where a pointer resolves, the rule reads the artifact
and ignores any value the manifest asserts. A manifest that only asserts is not
evidence; it is a table of contents.

🔴 Standard library only, no network, no writes outside `--json`. Integrity
here is SHA-256 over bytes; **signature verification is NOT reimplemented** --
`neomundi-evidence-gateway/verifier/verify.py` already does it against
published JWKS, and a second implementation of a signature check proves
nothing. This tool reports signatures as out of scope rather than green.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

MANIFEST_NAME = "provenance_manifest.json"
MANIFEST_SCHEMA = "neomundi.provenance.manifest/1"
REPORT_SCHEMA = "neomundi.provenance.verification-report/1"

SATISFIED = "SATISFIED"
CONTRADICTION = "CONTRADICTION"
MISSING_INPUT = "MISSING_INPUT"
INDETERMINABLE = "INDETERMINABLE"
NOT_APPLICABLE = "NOT_APPLICABLE"

#: Printed in this order, so findings are never buried under the greens.
STATE_ORDER = [CONTRADICTION, MISSING_INPUT, INDETERMINABLE, SATISFIED, NOT_APPLICABLE]

_UNSET = object()


class DossierError(Exception):
    """The dossier cannot be read at all. Not a finding -- a refusal to judge."""


# --------------------------------------------------------------------------
# Reading the dossier
# --------------------------------------------------------------------------


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _segment(node: object, raw: str) -> object:
    """One JSON-pointer step. Returns `_UNSET` when it does not resolve."""
    token = raw.replace("~1", "/").replace("~0", "~")
    if isinstance(node, dict):
        return node.get(token, _UNSET)
    if isinstance(node, list):
        try:
            index = int(token)
        except ValueError:
            return _UNSET
        return node[index] if -len(node) <= index < len(node) else _UNSET
    return _UNSET


class Dossier:
    """The artifacts on disk, plus the manifest that points into them."""

    def __init__(self, root: Path) -> None:
        self.root = root
        manifest_path = root / MANIFEST_NAME
        if not manifest_path.is_file():
            raise DossierError(f"no {MANIFEST_NAME} in {root}")
        try:
            self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise DossierError(f"{MANIFEST_NAME} is not readable JSON: {exc}") from exc
        if not isinstance(self.manifest, dict):
            raise DossierError(f"{MANIFEST_NAME} is not a JSON object")
        declared = self.manifest.get("schema")
        if declared != MANIFEST_SCHEMA:
            raise DossierError(
                f"{MANIFEST_NAME} declares schema {declared!r}, this tool reads "
                f"{MANIFEST_SCHEMA!r} only"
            )
        self._documents: dict[str, object] = {}
        #: Per-artifact reading options, declared by the dossier. A real host
        #: log with JSON embedded in it is not valid JSON, and GUESSING that
        #: would make the tool silently tolerant of a truncated file. The
        #: dossier declares the quirk; the tool never infers it.
        self._options = {
            str(entry.get("path")): entry for entry in self.block("artifacts") if entry.get("path")
        }

    def block(self, name: str) -> list[dict]:
        value = self.manifest.get(name)
        if not isinstance(value, list):
            return []
        return [entry for entry in value if isinstance(entry, dict)]

    def document(self, relative: str) -> object:
        """Parse an artifact once. `_UNSET` when absent or unparseable."""
        if relative in self._documents:
            return self._documents[relative]
        path = self.root / relative
        value: object = _UNSET
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            try:
                value = json.loads(text)
            except ValueError:
                value = _UNSET
            if value is _UNSET and self._options.get(relative, {}).get("json_from_first_brace"):
                brace = text.find("{")
                if brace >= 0:
                    try:
                        value = json.loads(text[brace:])
                    except ValueError:
                        value = _UNSET
        self._documents[relative] = value
        return value

    def resolve(self, pointer: object) -> object:
        """`file.json#/a/b/0` -> the value, or `_UNSET`.

        A pointer that names no file, a file that is absent, or a path that
        does not exist inside it all return `_UNSET`. The caller turns that
        into `MISSING_INPUT`; it is never silently treated as a value.
        """
        if not isinstance(pointer, str) or "#" not in pointer:
            return _UNSET
        relative, _, path = pointer.partition("#")
        node = self.document(relative)
        if node is _UNSET:
            return _UNSET
        for raw in [p for p in path.split("/") if p != ""]:
            node = _segment(node, raw)
            if node is _UNSET:
                return _UNSET
        return node


# --------------------------------------------------------------------------
# Results
# --------------------------------------------------------------------------


class Report:
    def __init__(self) -> None:
        self.findings: list[dict] = []

    def say(
        self,
        rule: str,
        version: str,
        state: str,
        subject: str,
        detail: str,
        evidence: list[str] | None = None,
    ) -> None:
        self.findings.append(
            {
                "rule": rule,
                "rule_version": version,
                "state": state,
                "subject": subject,
                "detail": detail,
                "evidence": sorted(set(evidence or [])),
            }
        )

    def count(self, state: str) -> int:
        return sum(1 for f in self.findings if f["state"] == state)

    def exit_code(self) -> int:
        """0 no contradiction, 1 a contradiction. 3 is reserved for unreadable."""
        return 1 if self.count(CONTRADICTION) else 0


# --------------------------------------------------------------------------
# Rules. Each declares its id, its version and what it reads.
# --------------------------------------------------------------------------


def rule_integrity(d: Dossier, r: Report) -> None:
    """PROV-INTEGRITY-01 -- every declared artifact hashes to its recorded digest."""
    rid, ver = "PROV-INTEGRITY-01", "1.0.0"
    artifacts = d.block("artifacts")
    if not artifacts:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no artifact")
        return
    for entry in artifacts:
        name = str(entry.get("path", "?"))
        recorded = entry.get("sha256")
        path = d.root / name
        if not isinstance(recorded, str):
            r.say(rid, ver, MISSING_INPUT, name, "no sha256 recorded for this artifact")
            continue
        if not path.is_file():
            r.say(rid, ver, MISSING_INPUT, name, "declared artifact is absent from the dossier")
            continue
        actual = sha256_file(path)
        if actual == recorded:
            r.say(rid, ver, SATISFIED, name, f"sha256 {actual[:16]}...", [name])
        else:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                name,
                f"recorded {recorded[:16]}... but the bytes hash to {actual[:16]}...",
                [name, MANIFEST_NAME],
            )


def rule_declared_version(d: Dossier, r: Report) -> None:
    """PROV-VERSION-01 -- a declared version against a manifest of what is served.

    🔴 An isolated digest cannot recover a version. When the dossier offers a
    digest and no mapping to a version, this reports `INDETERMINABLE` -- not a
    guess, and not a pass.
    """
    rid, ver = "PROV-VERSION-01", "1.0.0"
    entries = d.block("declared_versions")
    if not entries:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no version claim")
        return
    for entry in entries:
        subject = str(entry.get("subject", "?"))
        declared = entry.get("declared")
        pointer = entry.get("declared_from")
        if pointer is not None:
            read = d.resolve(pointer)
            if read is _UNSET:
                r.say(
                    rid, ver, MISSING_INPUT, subject, f"declared_from does not resolve: {pointer}"
                )
                continue
            declared = read
        reference = entry.get("content_manifest")
        if not isinstance(reference, dict):
            r.say(rid, ver, MISSING_INPUT, subject, "no content_manifest to compare against")
            continue
        serves = reference.get("serves", _UNSET)
        if serves is _UNSET or serves is None:
            where = reference.get("source", "an unnamed source")
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                f"{where} carries a digest or a name but no version to compare",
            )
            continue
        evidence = [str(pointer).split("#")[0]] if pointer else []
        if declared == serves:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"declared {declared!r}, {reference.get('source', 'reference')} serves the same",
                evidence,
            )
        else:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"declared {declared!r} but {reference.get('source', 'the reference')} "
                f"serves {serves!r}",
                evidence,
            )


def rule_parameter(d: Dossier, r: Report) -> None:
    """PROV-PARAM-01 -- a parameter asked for against the parameter recorded.

    The seed case: supplied on the command line, exported as `null`. Matching
    outputs cannot establish that it was applied, and this rule does not try;
    it compares the request to the record and names the divergence.
    """
    rid, ver = "PROV-PARAM-01", "1.0.0"
    entries = d.block("parameters")
    if not entries:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no parameter claim")
        return
    for entry in entries:
        name = str(entry.get("name", "?"))
        scope = str(entry.get("run", "-"))
        subject = f"{scope}/{name}"
        requested = d.resolve(entry.get("requested_from"))
        recorded = d.resolve(entry.get("recorded_from"))
        evidence = [
            str(entry[k]).split("#")[0]
            for k in ("requested_from", "recorded_from")
            if isinstance(entry.get(k), str)
        ]
        if requested is _UNSET:
            r.say(
                rid, ver, MISSING_INPUT, subject, "the requested value does not resolve", evidence
            )
            continue
        if recorded is _UNSET:
            r.say(rid, ver, MISSING_INPUT, subject, "the recorded value does not resolve", evidence)
            continue
        if requested == recorded:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"requested and recorded agree: {requested!r}",
                evidence,
            )
        else:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"requested {requested!r}, the artifact records {recorded!r} -- the record "
                f"alone would not let a reviewer recover the request",
                evidence,
            )


def rule_quantity_source(d: Dossier, r: Report) -> None:
    """PROV-COUNT-01 -- an estimate presented as a provider count.

    The refusal is a field name, not a judgement: `tokenUsage` is what the
    provider returned, `tokenUsageEstimate` is the host's own estimate. A
    quantity claimed as `provider_published` must not be read out of a field
    the dossier itself marks as an estimate.
    """
    rid, ver = "PROV-COUNT-01", "1.0.0"
    entries = d.block("quantities")
    if not entries:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no quantity claim")
        return
    provider_claims = {"provider_published", "provider_total", "provider_sum"}
    for entry in entries:
        subject = str(entry.get("id", "?"))
        claimed = entry.get("claimed_source")
        kind = entry.get("field_kind")
        field = entry.get("evidence_field", "?")
        if claimed is None or kind is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                "claimed_source or field_kind is absent -- the provenance of this "
                "quantity cannot be read",
            )
        elif claimed in provider_claims and kind == "host_estimate":
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"claimed {claimed!r} but the value is read from {field!r}, which the "
                f"dossier marks as the host's own estimate",
            )
        elif claimed in provider_claims and kind == "unknown":
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                f"claimed {claimed!r} and the provenance of {field!r} is declared unknown",
            )
        elif claimed == "host_estimate" and kind == "host_estimate":
            r.say(rid, ver, SATISFIED, subject, f"declared an estimate, read from {field!r}")
        elif claimed in provider_claims and kind == "provider_count":
            r.say(rid, ver, SATISFIED, subject, f"provider count read from {field!r}")
        else:
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                f"claimed {claimed!r} against field kind {kind!r}: this rule has no "
                f"reading for that pair",
            )


def rule_stage_transition(d: Dossier, r: Report) -> None:
    """PROV-STAGE-01 -- a value lost between two stages, declared or silent.

    A value that disappears is not a defect by itself. A value that disappears
    **without the downstream saying so** is the n8n sub-node case: the count
    existed one layer down and the workflow output carried nothing.
    """
    rid, ver = "PROV-STAGE-01", "1.0.0"
    entries = d.block("stage_transitions")
    if not entries:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no stage transition")
        return
    for entry in entries:
        subject = str(entry.get("id", "?"))
        value_name = entry.get("value_name", "a value")
        upstream = d.resolve(entry.get("upstream_from"))
        if upstream is _UNSET:
            r.say(rid, ver, MISSING_INPUT, subject, "the upstream value does not resolve")
            continue
        downstream = d.resolve(entry.get("downstream_from"))
        declares_drop = entry.get("downstream_declares_drop")
        reason = entry.get("drop_reason")
        if downstream is not _UNSET and downstream is not None:
            if downstream == upstream:
                r.say(rid, ver, SATISFIED, subject, f"{value_name} crosses the stage unchanged")
            else:
                r.say(
                    rid,
                    ver,
                    CONTRADICTION,
                    subject,
                    f"{value_name} is {upstream!r} upstream and {downstream!r} downstream, "
                    f"and the dossier declares no transformation",
                )
        elif declares_drop is True and isinstance(reason, str) and reason:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"{value_name} exists upstream ({upstream!r}) and the downstream declares "
                f"its absence as {reason!r}",
            )
        elif declares_drop is True:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                f"{value_name} is declared dropped with no reason recorded",
            )
        else:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"{value_name} is {upstream!r} upstream and absent downstream, and nothing "
                f"downstream says it was dropped",
            )


def rule_run_reference(d: Dossier, r: Report) -> None:
    """PROV-RUNREF-01 -- a result attached to a run the dossier actually declares."""
    rid, ver = "PROV-RUNREF-01", "1.0.0"
    records = d.block("records")
    runs = d.block("runs")
    if not records:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no record")
        return
    if not runs:
        r.say(rid, ver, MISSING_INPUT, "-", "records are declared but no run is")
        return
    known = {str(run.get("id")) for run in runs if run.get("id") is not None}
    for record in records:
        subject = str(record.get("id", "?"))
        reference = record.get("run_ref")
        if reference is None:
            r.say(rid, ver, MISSING_INPUT, subject, "this record names no run")
        elif str(reference) in known:
            r.say(rid, ver, SATISFIED, subject, f"attached to declared run {reference!r}")
        else:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"attached to run {reference!r}, which this dossier does not declare "
                f"(declared: {sorted(known)})",
            )


def rule_duplicate_interaction(d: Dossier, r: Report) -> None:
    """PROV-DUP-01 -- the same interaction recorded twice.

    ⚠ Scope, and it is narrow: this reads the identities the dossier
    **declares**. It cannot invent an identity the artifacts do not carry, so
    it detects a duplicated declaration, never a duplicated interaction that
    nothing identified. Records with no `interaction_id` are reported as
    `MISSING_INPUT`, never folded into the satisfied count.
    """
    rid, ver = "PROV-DUP-01", "1.0.0"
    records = d.block("records")
    if not records:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no record")
        return
    seen: dict[str, list[str]] = {}
    unnamed = 0
    for record in records:
        key = record.get("interaction_id")
        if key is None:
            unnamed += 1
            continue
        seen.setdefault(str(key), []).append(str(record.get("id", "?")))
    duplicated = {k: v for k, v in seen.items() if len(v) > 1}
    for key, owners in sorted(duplicated.items()):
        r.say(
            rid,
            ver,
            CONTRADICTION,
            key,
            f"one interaction identity carried by {len(owners)} records: {sorted(owners)}",
        )
    if unnamed:
        r.say(
            rid,
            ver,
            MISSING_INPUT,
            "-",
            f"{unnamed} record(s) carry no interaction_id -- duplication cannot be ruled "
            f"out for them",
        )
    if seen and not duplicated:
        r.say(rid, ver, SATISFIED, "-", f"{len(seen)} interaction identities, each carried once")
    elif not seen and not unnamed:
        r.say(rid, ver, NOT_APPLICABLE, "-", "no interaction identity declared")


def rule_rescoring(d: Dossier, r: Report) -> None:
    """PROV-RESCORE-01 -- a rescoring that does not keep the initial result.

    Rescoring the same answers is legitimate and cheap. Overwriting what the
    earlier version said is what makes the comparison unauditable.

    Since `1.1.0` it also confronts the **source digest** a rescoring records
    against the bytes of the artifact it names. A recorded digest that nobody
    can reproduce from the repository is a broken link, not a guarantee -- and
    the usual cause is hashing a working copy instead of the stored object.
    """
    rid, ver = "PROV-RESCORE-01", "1.1.0"
    entries = d.block("rescorings")
    if not entries:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no rescoring")
        return
    for entry in entries:
        subject = str(entry.get("artifact", "?"))
        initial = entry.get("initial_artifact")
        new_version = entry.get("new_version")
        initial_version = entry.get("initial_version")
        if initial is None:
            r.say(rid, ver, MISSING_INPUT, subject, "no initial artifact is named")
        elif not (d.root / str(initial)).is_file():
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"rescored from {initial!r}, which is not retained in this dossier -- the "
                f"earlier result cannot be read back",
                [subject],
            )
        elif initial_version is None or new_version is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                "the rescoring does not record both version identifiers",
                [subject, str(initial)],
            )
        elif initial_version == new_version:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"a rescoring is declared and both sides carry version {new_version!r} -- two "
                f"different results cannot share one version identifier",
                [subject, str(initial)],
            )
        else:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"{initial_version!r} retained in {initial!r}, rescored as {new_version!r}",
                [subject, str(initial)],
            )
        # The source link is a separate claim from the version lineage, so it
        # gets its own finding -- a rescoring can keep both versions and still
        # point at bytes nobody can reproduce.
        if initial is None or not (d.root / str(initial)).is_file():
            continue
        pointer = entry.get("source_digest_from")
        if pointer is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                f"{subject}#source-digest",
                "the rescoring records no digest of the artifact it rescored",
                [subject],
            )
            continue
        recorded = d.resolve(pointer)
        if recorded is _UNSET:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                f"{subject}#source-digest",
                f"source_digest_from does not resolve: {pointer}",
                [subject],
            )
            continue
        actual = sha256_file(d.root / str(initial))
        if recorded == actual:
            r.say(
                rid,
                ver,
                SATISFIED,
                f"{subject}#source-digest",
                f"the recorded source digest matches the bytes of {initial!r}",
                [subject, str(initial)],
            )
        else:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                f"{subject}#source-digest",
                f"records source digest {str(recorded)[:16]}... for {initial!r}, whose bytes "
                f"hash to {actual[:16]}... -- the link to the rescored source cannot be "
                f"reproduced from this dossier",
                [subject, str(initial)],
            )


def rule_empty_success(d: Dossier, r: Report) -> None:
    """PROV-EMPTY-01 -- a success that could not have failed.

    A reconciliation that compared zero fields reports "no discrepancy". That
    sentence is true and worthless. Here it is named rather than counted as a
    guarantee.
    """
    rid, ver = "PROV-EMPTY-01", "1.0.0"
    entries = d.block("comparisons")
    if not entries:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no comparison summary")
        return
    for entry in entries:
        subject = str(entry.get("id", "?"))
        compared = entry.get("fields_compared")
        outcome = entry.get("outcome")
        if compared is None:
            r.say(
                rid, ver, MISSING_INPUT, subject, "the comparison does not say how much it compared"
            )
        elif not isinstance(compared, int) or isinstance(compared, bool):
            r.say(rid, ver, MISSING_INPUT, subject, f"fields_compared is not a count: {compared!r}")
        elif compared == 0 and outcome in {"no_discrepancy", "pass", "ok"}:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"outcome {outcome!r} over zero comparisons -- a success that could not "
                f"have failed",
            )
        elif compared == 0:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"zero comparisons, and the outcome says so: {outcome!r}",
            )
        else:
            r.say(
                rid, ver, SATISFIED, subject, f"{compared} field(s) compared, outcome {outcome!r}"
            )


def rule_parameter_effect(d: Dossier, r: Report) -> None:
    """PROV-EFFECT-01 -- a parameter declared applied whose effect is not observable.

    🔴 This cannot be decided on a single artifact, and the rule says so rather
    than guessing. It binds only on a **paired comparison**: two runs that
    differ in exactly one declared parameter. Identical outputs then mean the
    parameter had no observable effect **in that pair's scope** -- never that
    it is broken, and never that a seed can be recovered from matching output.
    """
    rid, ver = "PROV-EFFECT-01", "1.0.0"
    pairs = d.block("paired_comparisons")
    if not pairs:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "no paired comparison is declared -- a parameter's effect is not decidable "
            "on a single artifact",
        )
        return
    for pair in pairs:
        name = str(pair.get("parameter", "?"))
        left = pair.get("a") if isinstance(pair.get("a"), dict) else {}
        right = pair.get("b") if isinstance(pair.get("b"), dict) else {}
        subject = f"{name}:{left.get('run', '?')}~{right.get('run', '?')}"
        left_value = left.get("value", _UNSET)
        right_value = right.get("value", _UNSET)
        if left_value is _UNSET or right_value is _UNSET:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                f"one side of the pair does not declare its {name}: the pair cannot be read "
                f"as varying one parameter",
            )
            continue
        if left_value == right_value:
            r.say(
                rid,
                ver,
                NOT_APPLICABLE,
                subject,
                f"both sides declare {name} = {left_value!r}: this pair varies nothing and "
                f"binds on nothing",
            )
            continue
        identical = pair.get("outputs_identical")
        if identical is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                "the pair does not record whether the outputs matched",
            )
        elif identical and pair.get("declares_effect") is True:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"{name} differs across the pair, the outputs are identical, and the dossier "
                f"declares the parameter applied -- no effect is observable in this pair's scope",
            )
        elif identical:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"{name} differs, outputs identical, and the dossier claims no effect",
            )
        else:
            r.say(rid, ver, SATISFIED, subject, f"{name} differs and the outputs differ")


#: Order is the reading order of the synthesis, not a priority.
RULES = (
    rule_integrity,
    rule_declared_version,
    rule_parameter,
    rule_quantity_source,
    rule_stage_transition,
    rule_run_reference,
    rule_duplicate_interaction,
    rule_rescoring,
    rule_empty_success,
    rule_parameter_effect,
)


def rule_id(rule) -> str:
    """The identifier a rule publishes, read from its own docstring."""
    return (rule.__doc__ or "? ").split(" ", 1)[0]


# --------------------------------------------------------------------------
# What the run did NOT establish -- computed, never a frozen list
# --------------------------------------------------------------------------

#: A frozen list of limitations goes stale the moment a rule gains a reading,
#: and then it understates the tool in a machine-readable report. Everything
#: below is either structurally true of this tool, or derived from the run.
_ALWAYS_OUT_OF_SCOPE = [
    "authenticity: no signature is verified here. Integrity is SHA-256 over the bytes "
    "this dossier carries; a coherent rewrite that also recomputes the manifest is not "
    "caught by the dossier alone, and the external anchor is the commit that published it",
    "completeness: nothing here establishes that the dossier contains every artifact of "
    "the observation",
    "correctness of the measurement: every rule reads provenance, never whether a "
    "measured value is right",
]


def not_established(report: Report) -> list[str]:
    out = list(_ALWAYS_OUT_OF_SCOPE)
    for finding in report.findings:
        if finding["state"] in (MISSING_INPUT, INDETERMINABLE):
            out.append(
                f"{finding['rule']} on {finding['subject']}: {finding['state'].lower()} -- "
                f"{finding['detail']}"
            )
    executed = {f["rule"] for f in report.findings}
    for rule in RULES:
        if rule_id(rule) not in executed:
            out.append(f"{rule_id(rule)}: did not run")
    return out


def run(root: Path) -> Report:
    dossier = Dossier(root)
    report = Report()
    for rule in RULES:
        rule(dossier, report)
    return report


def synthesis(report: Report, root: Path) -> str:
    lines = [f"dossier: {root}", ""]
    for state in STATE_ORDER:
        for finding in report.findings:
            if finding["state"] == state:
                lines.append(
                    f"[{finding['state']:<15}] {finding['rule']}@{finding['rule_version']} "
                    f"{finding['subject']} - {finding['detail']}"
                )
    lines += [
        "",
        "  ".join(f"{state.lower()}={report.count(state)}" for state in STATE_ORDER),
        "",
        # 🔴 The wording is deliberate. "no contradiction within the scope read"
        # is the strongest thing a run of these ten rules can say, and calling
        # it "provenance correct" would be a different, false claim.
        (
            "A CONTRADICTION WAS FOUND."
            if report.count(CONTRADICTION)
            else "No contradiction within the scope read. This is not a verdict of correct "
            "provenance."
        ),
    ]
    return "\n".join(lines)


def build_payload(report: Report, root: Path) -> dict:
    return {
        "schema": REPORT_SCHEMA,
        "dossier": str(root),
        "rules_executed": sorted({(f["rule"], f["rule_version"]) for f in report.findings}),
        "findings": report.findings,
        "counts": {state.lower(): report.count(state) for state in STATE_ORDER},
        "verdict": (
            "contradiction" if report.count(CONTRADICTION) else "no_contradiction_within_scope"
        ),
        "not_established": not_established(report),
        "exit_code": report.exit_code(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parser.add_argument("dossier", type=Path, help=f"directory containing {MANIFEST_NAME}")
    parser.add_argument("--json", type=Path, default=None, help="write the machine report here")
    arguments = parser.parse_args(argv)

    try:
        report = run(arguments.dossier)
    except DossierError as exc:
        # Refusing to judge is not a pass, and it is not a failure of the
        # dossier's claims either: it is a third thing, with its own exit code.
        print(f"[UNREADABLE] {exc}", file=sys.stderr)
        return 3

    print(synthesis(report, arguments.dossier))

    if arguments.json:
        arguments.json.write_text(
            json.dumps(build_payload(report, arguments.dossier), ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf-8",
        )
        print(f"\nmachine report: {arguments.json}")

    return report.exit_code()


if __name__ == "__main__":
    sys.exit(main())

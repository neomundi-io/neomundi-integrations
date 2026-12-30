"""Verify the provenance claims of a retained artifact dossier -- offline.

    python tools/verify_provenance.py <dossier>
    python tools/verify_provenance.py <dossier> --json report.json

## What this tool is for

A connector dossier keeps the artifacts of one observation: what was asked, what
the host recorded, what we read back. This tool answers one question per rule:
**does a provenance claim hold against the bytes that are actually there?**

🔴 **It never emits a global "provenance is correct" verdict.** Each rule reports
its own state, and the report names, computed from the run itself, what the run
did NOT establish.

## 🔴 The manifest says WHERE to look; the artifacts say WHAT is recorded

This is the whole discipline, and version 2 of several rules exists because
version 1 broke it. **A declaration in the manifest must never become a
verification of the artifact.** Three defects were reproduced on `f1d88ff`:

| rule | the defect | what it does now |
|---|---|---|
| `PROV-COUNT-01` | never read `value_from`; it concluded "provider count read from X" from the manifest's own `field_kind` | resolves the pointer and derives the field kind from the **pointer path** against a declared reference |
| `PROV-STAGE-01` | believed `drop_reason` without looking for it anywhere | resolves the **recorded** status and reason downstream and compares |
| `PROV-EFFECT-01` | `outputs_identical: false` in the manifest flipped a finding, with the artifact untouched | resolves the recorded parameters and the recorded output digests |

Every finding therefore carries a **`basis`**:

| basis | meaning |
|---|---|
| `artifact` | the conclusion rests on values read out of the artifacts |
| `manifest_internal` | 🔴 the conclusion is about the **manifest's internal consistency only**. Useful, and never evidence about the host |
| `mixed` | part read, part declared -- the detail says which |

🔴 Every `manifest_internal` conclusion is repeated in `not_established`. A
dossier whose essential parts were only checked against themselves must not read
as verified.

## Five states, and they never collapse into two

| state | what it asserts |
|---|---|
| `SATISFIED` | the claim holds, **within the scope this rule reads** |
| `CONTRADICTION` | two facts are genuinely incompatible. This is a finding |
| `MISSING_INPUT` | the rule needs something the dossier does not carry |
| `INDETERMINABLE` | the inputs are present and the rule cannot decide |
| `NOT_APPLICABLE` | the dossier declares nothing this rule binds on |

⚠ `NOT_APPLICABLE` and `MISSING_INPUT` are deliberately distinct. "There is no
seed in this dossier" and "this dossier claims a seed and does not show it" are
not the same statement.

⚠ And a pointer that fails is not one failure but four: **the file is absent**,
**the file does not parse**, **the path is not in it**, or **nothing was
pointed at**. They are reported apart because they call for different repairs.
A field present and explicitly `null` is a **recorded value**, not an absence.

🔴 Standard library only, no network, no writes outside `--json`. Integrity here
is SHA-256 over bytes; **signature verification is NOT reimplemented** --
`neomundi-evidence-gateway/verifier/verify.py` already does it against published
JWKS, and a second implementation of a signature check proves nothing.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

MANIFEST_NAME = "provenance_manifest.json"
MANIFEST_SCHEMA = "neomundi.provenance.manifest/1"
REPORT_SCHEMA = "neomundi.provenance.verification-report/2"

SATISFIED = "SATISFIED"
CONTRADICTION = "CONTRADICTION"
MISSING_INPUT = "MISSING_INPUT"
INDETERMINABLE = "INDETERMINABLE"
NOT_APPLICABLE = "NOT_APPLICABLE"

#: Printed in this order, so findings are never buried under the greens.
STATE_ORDER = [CONTRADICTION, MISSING_INPUT, INDETERMINABLE, SATISFIED, NOT_APPLICABLE]

ARTIFACT = "artifact"
MANIFEST_INTERNAL = "manifest_internal"
MIXED = "mixed"


class DossierError(Exception):
    """The dossier cannot be read at all. Not a finding -- a refusal to judge."""


# --------------------------------------------------------------------------
# Resolving a pointer, and saying precisely how it failed
# --------------------------------------------------------------------------

#: Why a pointer did not yield a value. Four distinct repairs, four names.
NO_POINTER = "no pointer was declared"
FILE_ABSENT = "the artifact named by the pointer is not in the dossier"
FILE_UNPARSEABLE = "the artifact is present and does not parse as JSON"
PATH_ABSENT = "the artifact parses and does not carry that path"
MALFORMED = "the pointer is not of the form file.json#/path"


class Read:
    """The outcome of resolving one pointer.

    🔴 `found` and `value is None` are independent. A field explicitly set to
    `null` is a RECORDED value and must not be read as an absence.
    """

    __slots__ = ("found", "pointer", "value", "why")

    def __init__(self, found: bool, value: object = None, why: str = "", pointer: str = "") -> None:
        self.found = found
        self.value = value
        self.why = why
        self.pointer = pointer

    @property
    def is_null(self) -> bool:
        return self.found and self.value is None

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"Read(found={self.found}, value={self.value!r}, why={self.why!r})"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


_MISS = object()


def _segment(node: object, raw: str) -> object:
    """One JSON-pointer step. Returns `_MISS` when it does not resolve."""
    token = raw.replace("~1", "/").replace("~0", "~")
    if isinstance(node, dict):
        return node.get(token, _MISS)
    if isinstance(node, list):
        try:
            index = int(token)
        except ValueError:
            return _MISS
        return node[index] if -len(node) <= index < len(node) else _MISS
    return _MISS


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
        #: Per-artifact reading options, declared by the dossier. A real host log
        #: with JSON embedded in it is not valid JSON, and GUESSING that would
        #: make the tool silently tolerant of a truncated file. The dossier
        #: declares the quirk; the tool never infers it.
        self._options = {
            str(entry.get("path")): entry for entry in self.block("artifacts") if entry.get("path")
        }

    def block(self, name: str) -> list[dict]:
        value = self.manifest.get(name)
        if not isinstance(value, list):
            return []
        return [entry for entry in value if isinstance(entry, dict)]

    def document(self, relative: str) -> object:
        """Parse an artifact once. `_MISS` when absent or unparseable."""
        if relative in self._documents:
            return self._documents[relative]
        path = self.root / relative
        value: object = _MISS
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            try:
                value = json.loads(text)
            except ValueError:
                value = _MISS
            if value is _MISS and self._options.get(relative, {}).get("json_from_first_brace"):
                brace = text.find("{")
                if brace >= 0:
                    try:
                        value = json.loads(text[brace:])
                    except ValueError:
                        value = _MISS
        self._documents[relative] = value
        return value

    def read(self, pointer: object) -> Read:
        """`file.json#/a/b/0` -> a `Read`, naming precisely what happened."""
        if pointer is None:
            return Read(False, why=NO_POINTER)
        if not isinstance(pointer, str) or "#" not in pointer:
            return Read(False, why=MALFORMED, pointer=str(pointer))
        relative, _, path = pointer.partition("#")
        if not (self.root / relative).is_file():
            return Read(False, why=FILE_ABSENT, pointer=pointer)
        node = self.document(relative)
        if node is _MISS:
            return Read(False, why=FILE_UNPARSEABLE, pointer=pointer)
        for raw in [p for p in path.split("/") if p != ""]:
            node = _segment(node, raw)
            if node is _MISS:
                return Read(False, why=PATH_ABSENT, pointer=pointer)
        return Read(True, value=node, pointer=pointer)


# --------------------------------------------------------------------------
# The reference used to recognise where a number came from
# --------------------------------------------------------------------------

#: 🔴 WHY THIS TABLE IS EXPLICIT AND NOT A HEURISTIC.
#:
#: `PROV-COUNT-01` must decide whether a number is a provider count or the
#: host's own estimate. Version 1 asked the manifest, which is the thing under
#: test. The decision now comes from the FIELD the pointer actually reaches,
#: matched against this table -- and the table names its authority, so a
#: reviewer can disagree with a line rather than with a black box.
#:
#: A field that is not in this table yields `INDETERMINABLE`. 🔴 Never a guess
#: from the shape of the name: `usage_estimate` and `usage` differ by a word,
#: and a substring rule would call the first a provider count.
FIELD_PROVENANCE_REFERENCE: dict[str, tuple[str, str]] = {
    # n8n writes the provider's counts and its own estimate under two different
    # keys, and that difference IS the measurement question. Authority:
    # n8n's `N8nLlmTracing` callback, restated in integrations/n8n/src/core/tokens.ts.
    "tokenUsage": ("provider_count", "n8n: the counts the PROVIDER returned"),
    "tokenUsageEstimate": ("host_estimate", "n8n: n8n's OWN estimate, the provider returned none"),
    # OpenAI-compatible completion bodies. Authority: the OpenAI API response
    # schema, which every compatible endpoint mirrors.
    "usage": ("provider_count", "OpenAI-compatible: the `usage` object of the response body"),
    # Ollama native generate/chat bodies. Authority: the Ollama API response
    # fields. ⚠ These are the names the n8n node deliberately does NOT read.
    "eval_count": ("provider_count", "Ollama native: completion token count"),
    "prompt_eval_count": ("provider_count", "Ollama native: prompt token count"),
}

PROVIDER_CLAIMS = frozenset({"provider_published", "provider_total", "provider_sum"})


def classify_pointer(pointer: str) -> tuple[str | None, str]:
    """Which reference line the pointer's path matches, if any.

    Matches on whole path SEGMENTS, longest-standing first. A pointer that
    reaches `.../json/usage/total_tokens` matches `usage`; one that reaches
    `.../json/tokenUsageEstimate/totalTokens` matches `tokenUsageEstimate`.
    """
    _, _, path = pointer.partition("#")
    segments = [p for p in path.split("/") if p != ""]
    for segment in reversed(segments):
        if segment in FIELD_PROVENANCE_REFERENCE:
            kind, authority = FIELD_PROVENANCE_REFERENCE[segment]
            return kind, f"field {segment!r} -- {authority}"
    return None, f"no segment of {path!r} is in the declared field-provenance reference"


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
        *,
        basis: str,
        read: list[str] | None = None,
        evidence: list[str] | None = None,
    ) -> None:
        self.findings.append(
            {
                "rule": rule,
                "rule_version": version,
                "state": state,
                "subject": subject,
                "detail": detail,
                # 🔴 The field that keeps a manifest assertion from reading as
                # an artifact verification.
                "basis": basis,
                "read_from": sorted(set(read or [])),
                "evidence": sorted(set(evidence or [])),
            }
        )

    def count(self, state: str) -> int:
        return sum(1 for f in self.findings if f["state"] == state)

    def exit_code(self) -> int:
        """0 no contradiction, 1 a contradiction. 3 is reserved for unreadable."""
        return 1 if self.count(CONTRADICTION) else 0


def _miss(read: Read, what: str) -> str:
    """A uniform, precise sentence for a pointer that did not yield a value."""
    where = f" ({read.pointer})" if read.pointer else ""
    return f"{what}: {read.why}{where}"


# --------------------------------------------------------------------------
# Rules. Each declares its id, its version, and the basis of its conclusions.
# --------------------------------------------------------------------------


def rule_integrity(d: Dossier, r: Report) -> None:
    """PROV-INTEGRITY-01 -- every declared artifact hashes to its recorded digest.

    Genuinely artifact-grounded: the manifest declares a digest, and the bytes
    on disk decide.
    """
    rid, ver = "PROV-INTEGRITY-01", "1.1.0"
    artifacts = d.block("artifacts")
    if not artifacts:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no artifact", basis=ARTIFACT)
        return
    for entry in artifacts:
        name = str(entry.get("path", "?"))
        recorded = entry.get("sha256")
        path = d.root / name
        if not isinstance(recorded, str):
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                name,
                "no sha256 recorded for this artifact",
                basis=ARTIFACT,
            )
        elif not path.is_file():
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                name,
                "declared artifact is absent from the dossier",
                basis=ARTIFACT,
            )
        else:
            actual = sha256_file(path)
            if actual == recorded:
                r.say(
                    rid,
                    ver,
                    SATISFIED,
                    name,
                    f"sha256 {actual[:16]}...",
                    basis=ARTIFACT,
                    evidence=[name],
                )
            else:
                r.say(
                    rid,
                    ver,
                    CONTRADICTION,
                    name,
                    f"recorded {recorded[:16]}... but the bytes hash to {actual[:16]}...",
                    basis=ARTIFACT,
                    evidence=[name, MANIFEST_NAME],
                )


def rule_declared_version(d: Dossier, r: Report) -> None:
    """PROV-VERSION-01 -- a declared version against what is actually served.

    ⚠ Since `1.1.0` the two sides are reported apart. `declared_from` is read
    from an artifact; the reference side is read from `serves_from` when the
    dossier points at one, and is otherwise a **manifest assertion about an
    external index** that no artifact here can settle. The finding says which.

    🔴 An isolated digest cannot recover a version: a reference with no version
    to compare yields `INDETERMINABLE`, never a pass.
    """
    rid, ver = "PROV-VERSION-01", "1.1.0"
    entries = d.block("declared_versions")
    if not entries:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "the manifest declares no version claim",
            basis=MANIFEST_INTERNAL,
        )
        return
    for entry in entries:
        subject = str(entry.get("subject", "?"))
        reference = entry.get("content_manifest")
        if not isinstance(reference, dict):
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                "no content_manifest to compare against",
                basis=MANIFEST_INTERNAL,
            )
            continue

        declared_read = d.read(entry.get("declared_from"))
        if entry.get("declared_from") is not None and not declared_read.found:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(declared_read, "the declared version does not resolve"),
                basis=ARTIFACT,
            )
            continue
        declared = declared_read.value if declared_read.found else entry.get("declared")
        declared_basis = ARTIFACT if declared_read.found else MANIFEST_INTERNAL

        serves_read = d.read(reference.get("serves_from"))
        if reference.get("serves_from") is not None and not serves_read.found:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(serves_read, "the served version does not resolve"),
                basis=ARTIFACT,
            )
            continue
        if serves_read.found:
            serves, serves_basis = serves_read.value, ARTIFACT
        elif "serves" in reference:
            serves, serves_basis = reference.get("serves"), MANIFEST_INTERNAL
        else:
            serves, serves_basis = None, MANIFEST_INTERNAL

        read = [p for p in (declared_read.pointer, serves_read.pointer) if p]
        basis = ARTIFACT if declared_basis == serves_basis == ARTIFACT else MIXED
        source = reference.get("source", "the reference")

        if serves is None:
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                f"{source} carries a digest or a name but no version to compare -- "
                f"an isolated fingerprint does not recover a version",
                basis=basis,
                read=read,
            )
        elif declared == serves:
            note = "" if serves_basis == ARTIFACT else " (the reference side is DECLARED, not read)"
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"declared {declared!r}, {source} serves the same{note}",
                basis=basis,
                read=read,
            )
        else:
            note = (
                "" if serves_basis == ARTIFACT else " -- the reference side is DECLARED, not read"
            )
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"declared {declared!r} but {source} serves {serves!r}{note}",
                basis=basis,
                read=read,
            )


def rule_parameter(d: Dossier, r: Report) -> None:
    """PROV-PARAM-01 -- a parameter asked for against the parameter recorded.

    Both sides are read from artifacts. The seed case: supplied on the command
    line, exported as `null`. Matching outputs cannot establish that it was
    applied, and this rule does not try.

    ⚠ Since `1.1.0` an unresolved pointer says WHICH of the four failures it
    was, and a recorded `null` is treated as a recorded value.
    """
    rid, ver = "PROV-PARAM-01", "1.1.0"
    entries = d.block("parameters")
    if not entries:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "the manifest declares no parameter claim",
            basis=ARTIFACT,
        )
        return
    for entry in entries:
        name = str(entry.get("name", "?"))
        subject = f"{entry.get('run', '-')}/{name}"
        requested = d.read(entry.get("requested_from"))
        recorded = d.read(entry.get("recorded_from"))
        read = [p for p in (requested.pointer, recorded.pointer) if p]
        evidence = [p.split("#")[0] for p in read]
        if not requested.found:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(requested, "the requested value does not resolve"),
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        elif not recorded.found:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(recorded, "the recorded value does not resolve"),
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        elif requested.value == recorded.value:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"requested and recorded agree: {requested.value!r}",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        else:
            null_note = (
                " The record carries an explicit null, which is a recorded value and not "
                "an absent field."
                if recorded.is_null
                else ""
            )
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"requested {requested.value!r}, the artifact records {recorded.value!r} -- "
                f"the record alone would not let a reviewer recover the request.{null_note}",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )


def rule_quantity_source(d: Dossier, r: Report) -> None:
    """PROV-COUNT-01 -- an estimate presented as a provider count.

    🔴 **Version 2 exists because version 1 never read the number.** It
    concluded "provider count read from X" out of the manifest's own
    `field_kind`, so breaking `value_from` left the finding `SATISFIED`.

    Now: the pointer is resolved, and the kind of the field is derived from the
    **pointer's own path** against `FIELD_PROVENANCE_REFERENCE`, whose lines
    name their authority. The manifest's `field_kind` is no longer evidence --
    it is a declaration this rule CHECKS.

    `CONTRADICTION` is reserved for genuinely incompatible facts: a claim of a
    provider count over a field the reference calls the host's own estimate, or
    a manifest classification the reference contradicts. A field the reference
    does not know yields `INDETERMINABLE`.
    """
    rid, ver = "PROV-COUNT-01", "2.0.0"
    entries = d.block("quantities")
    if not entries:
        r.say(
            rid, ver, NOT_APPLICABLE, "-", "the manifest declares no quantity claim", basis=ARTIFACT
        )
        return
    for entry in entries:
        subject = str(entry.get("id", "?"))
        claimed = entry.get("claimed_source")
        pointer = entry.get("value_from")
        value = d.read(pointer)

        if claimed is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                "claimed_source is absent -- there is no claim to check",
                basis=MANIFEST_INTERNAL,
            )
            continue
        if pointer is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                "no value_from pointer -- the origin of this quantity cannot be read, "
                "and the manifest's own classification is not evidence of it",
                basis=MANIFEST_INTERNAL,
            )
            continue
        if not value.found:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(value, "the quantity does not resolve"),
                basis=ARTIFACT,
                read=[str(pointer)],
            )
            continue

        read = [str(pointer)]
        evidence = [str(pointer).split("#")[0]]
        kind, authority = classify_pointer(str(pointer))
        stated = entry.get("field_kind")

        if kind is None:
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                f"value {value.value!r} is recorded, and {authority}: whether it is a "
                f"provider count or the host's own estimate cannot be established here",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
            continue
        if stated is not None and stated != kind:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"the manifest classifies this field as {stated!r}; the reference says "
                f"{kind!r} ({authority})",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
            continue
        if claimed in PROVIDER_CLAIMS and kind == "host_estimate":
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"claimed {claimed!r}, and the value {value.value!r} is read from a field the "
                f"reference calls the host's own estimate ({authority})",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        elif claimed == "host_estimate" and kind == "provider_count":
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"claimed {claimed!r}, and the value {value.value!r} is read from a field the "
                f"reference calls a provider count ({authority})",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        elif claimed in PROVIDER_CLAIMS and kind == "provider_count":
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"value {value.value!r} read from a provider field ({authority})",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        elif claimed == "host_estimate" and kind == "host_estimate":
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"value {value.value!r} read from a host-estimate field ({authority})",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        else:
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                f"claimed {claimed!r} against a field the reference calls {kind!r} "
                f"({authority}): this rule has no reading for that pair",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )


def rule_stage_transition(d: Dossier, r: Report) -> None:
    """PROV-STAGE-01 -- a value lost between two stages, declared or silent.

    🔴 **Version 2 exists because version 1 believed `drop_reason`.** Writing a
    reason that appears in no artifact left the finding `SATISFIED`, with the
    tool asserting that the downstream declared it.

    Now, when the value is absent downstream the rule resolves
    `downstream_status_from` (and `downstream_reason_from` when given) and
    compares what the artifact RECORDS to what the manifest declares.

    ⚠ **A missing downstream piece is never a silent loss.** If the artifact
    that would carry the declaration is itself absent, that is `MISSING_INPUT`:
    the tool cannot tell a silent drop from an undelivered file, and it says so.
    No reason is ever invented, and no declaration is inferred from an absence.
    """
    rid, ver = "PROV-STAGE-01", "2.0.0"
    entries = d.block("stage_transitions")
    if not entries:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "the manifest declares no stage transition",
            basis=ARTIFACT,
        )
        return
    for entry in entries:
        subject = str(entry.get("id", "?"))
        label = entry.get("value_name", "a value")
        upstream = d.read(entry.get("upstream_from"))
        if not upstream.found:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(upstream, "the upstream value does not resolve"),
                basis=ARTIFACT,
                read=[p for p in [upstream.pointer] if p],
            )
            continue

        downstream = d.read(entry.get("downstream_from"))
        read = [p for p in (upstream.pointer, downstream.pointer) if p]
        evidence = [p.split("#")[0] for p in read]

        if downstream.found and not downstream.is_null:
            if downstream.value == upstream.value:
                r.say(
                    rid,
                    ver,
                    SATISFIED,
                    subject,
                    f"{label} crosses the stage unchanged ({upstream.value!r})",
                    basis=ARTIFACT,
                    read=read,
                    evidence=evidence,
                )
            else:
                r.say(
                    rid,
                    ver,
                    CONTRADICTION,
                    subject,
                    f"{label} is {upstream.value!r} upstream and {downstream.value!r} "
                    f"downstream, and the dossier declares no transformation",
                    basis=ARTIFACT,
                    read=read,
                    evidence=evidence,
                )
            continue

        # The value is gone downstream. Everything below decides whether the
        # downstream SAYS so -- read out of the artifact, never believed.
        if downstream.found and downstream.is_null:
            gone = f"{label} is {upstream.value!r} upstream and explicitly null downstream"
        elif downstream.why in (FILE_ABSENT, FILE_UNPARSEABLE):
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(downstream, f"{label} exists upstream and the downstream piece is unusable")
                + " -- this is NOT reported as a silent loss: a missing artifact and a "
                "silent drop cannot be told apart from here",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
            continue
        else:
            gone = f"{label} is {upstream.value!r} upstream and absent downstream"

        status_pointer = entry.get("downstream_status_from")
        if status_pointer is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                f"{gone}; the manifest declares a drop reason "
                f"{entry.get('drop_reason')!r} and gives no pointer to the status the "
                f"downstream actually recorded -- a declaration is not a verification",
                basis=MANIFEST_INTERNAL,
                read=read,
                evidence=evidence,
            )
            continue

        status = d.read(status_pointer)
        read = read + [str(status_pointer)]
        evidence = sorted({p.split("#")[0] for p in read})
        if not status.found:
            if status.why in (FILE_ABSENT, FILE_UNPARSEABLE):
                r.say(
                    rid,
                    ver,
                    MISSING_INPUT,
                    subject,
                    f"{gone}; "
                    + _miss(status, "the recorded status is unreachable")
                    + " -- NOT reported as a silent loss, the piece that would carry the "
                    "declaration is missing",
                    basis=ARTIFACT,
                    read=read,
                    evidence=evidence,
                )
            else:
                r.say(
                    rid,
                    ver,
                    CONTRADICTION,
                    subject,
                    f"{gone}, and the downstream artifact records no status at that path "
                    f"({status.why}): nothing downstream says the value was dropped",
                    basis=ARTIFACT,
                    read=read,
                    evidence=evidence,
                )
            continue

        declared_reason = entry.get("drop_reason")
        recorded_reason = status.value
        if declared_reason is None:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"{gone}, and the downstream records the status {recorded_reason!r}",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        elif recorded_reason == declared_reason:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"{gone}, and the downstream RECORDS that absence as {recorded_reason!r} -- "
                f"read from the artifact, matching the manifest",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )
        else:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"{gone}; the manifest declares the reason {declared_reason!r} and the "
                f"downstream records {recorded_reason!r}",
                basis=ARTIFACT,
                read=read,
                evidence=evidence,
            )


def rule_run_reference(d: Dossier, r: Report) -> None:
    """PROV-RUNREF-01 -- a result attached to a run the dossier declares.

    🔴 **This is a manifest-internal consistency check, and says so.** `run_ref`
    and `runs[].id` are both manifest declarations; nothing here is read out of
    an artifact unless the entry supplies `run_ref_from`, in which case that
    side is read and the finding is `mixed`.
    """
    rid, ver = "PROV-RUNREF-01", "1.1.0"
    records = d.block("records")
    runs = d.block("runs")
    if not records:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "the manifest declares no record",
            basis=MANIFEST_INTERNAL,
        )
        return
    if not runs:
        r.say(
            rid,
            ver,
            MISSING_INPUT,
            "-",
            "records are declared but no run is",
            basis=MANIFEST_INTERNAL,
        )
        return
    known = {str(run.get("id")) for run in runs if run.get("id") is not None}
    for record in records:
        subject = str(record.get("id", "?"))
        from_artifact = d.read(record.get("run_ref_from"))
        if record.get("run_ref_from") is not None and not from_artifact.found:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(from_artifact, "the recorded run reference does not resolve"),
                basis=ARTIFACT,
            )
            continue
        if from_artifact.found:
            reference, basis = from_artifact.value, MIXED
            read = [from_artifact.pointer]
        else:
            reference, basis = record.get("run_ref"), MANIFEST_INTERNAL
            read = []
        if reference is None:
            r.say(rid, ver, MISSING_INPUT, subject, "this record names no run", basis=basis)
        elif str(reference) in known:
            note = "" if basis == MIXED else " (declared, not read from an artifact)"
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"attached to declared run {reference!r}{note}",
                basis=basis,
                read=read,
            )
        else:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"attached to run {reference!r}, which this dossier does not declare "
                f"(declared: {sorted(known)})",
                basis=basis,
                read=read,
            )


def rule_duplicate_interaction(d: Dossier, r: Report) -> None:
    """PROV-DUP-01 -- the same interaction recorded twice.

    🔴 **Manifest-internal, and the finding says so.** It reads the identities
    the dossier DECLARES. It cannot invent an identity the artifacts do not
    carry, so it detects a duplicated declaration, never a duplicated
    interaction that nothing identified. Records with no `interaction_id` are
    `MISSING_INPUT`, never folded into the satisfied count.
    """
    rid, ver = "PROV-DUP-01", "1.1.0"
    records = d.block("records")
    if not records:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "the manifest declares no record",
            basis=MANIFEST_INTERNAL,
        )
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
            f"one declared interaction identity carried by {len(owners)} records: {sorted(owners)}",
            basis=MANIFEST_INTERNAL,
        )
    if unnamed:
        r.say(
            rid,
            ver,
            MISSING_INPUT,
            "-",
            f"{unnamed} record(s) carry no interaction_id -- duplication cannot be ruled "
            f"out for them",
            basis=MANIFEST_INTERNAL,
        )
    if seen and not duplicated:
        r.say(
            rid,
            ver,
            SATISFIED,
            "-",
            f"{len(seen)} DECLARED interaction identities, each carried once -- internal "
            f"consistency of the manifest, not a statement about the host",
            basis=MANIFEST_INTERNAL,
        )
    elif not seen and not unnamed:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "no interaction identity declared",
            basis=MANIFEST_INTERNAL,
        )


def rule_rescoring(d: Dossier, r: Report) -> None:
    """PROV-RESCORE-01 -- a rescoring that does not keep the initial result.

    Rescoring the same answers is legitimate. Overwriting what the earlier
    version said is what makes the comparison unauditable.

    Two independent halves, reported apart:

    - the **version lineage**. Since `1.2.0` the two versions are read from the
      artifacts when `initial_version_from` / `new_version_from` are given, and
      the finding is marked `manifest_internal` when they are not.
    - the **source link**. A recorded digest that nobody can reproduce from the
      repository is a broken link, not a guarantee -- the usual cause being a
      working copy hashed instead of the stored object.
    """
    rid, ver = "PROV-RESCORE-01", "1.2.0"
    entries = d.block("rescorings")
    if not entries:
        r.say(rid, ver, NOT_APPLICABLE, "-", "the manifest declares no rescoring", basis=ARTIFACT)
        return
    for entry in entries:
        subject = str(entry.get("artifact", "?"))
        initial = entry.get("initial_artifact")

        if initial is None:
            r.say(rid, ver, MISSING_INPUT, subject, "no initial artifact is named", basis=ARTIFACT)
            continue
        if not (d.root / str(initial)).is_file():
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"rescored from {initial!r}, which is not retained in this dossier -- the "
                f"earlier result cannot be read back",
                basis=ARTIFACT,
                evidence=[subject],
            )
            continue

        initial_read = d.read(entry.get("initial_version_from"))
        new_read = d.read(entry.get("new_version_from"))
        unresolved = [
            rd
            for key, rd in (("initial_version_from", initial_read), ("new_version_from", new_read))
            if entry.get(key) is not None and not rd.found
        ]
        if unresolved:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(unresolved[0], "a declared scoring version does not resolve"),
                basis=ARTIFACT,
                evidence=[subject, str(initial)],
            )
        else:
            initial_version = (
                initial_read.value if initial_read.found else entry.get("initial_version")
            )
            new_version = new_read.value if new_read.found else entry.get("new_version")
            read = [p for p in (initial_read.pointer, new_read.pointer) if p]
            basis = ARTIFACT if initial_read.found and new_read.found else MANIFEST_INTERNAL
            note = "" if basis == ARTIFACT else " (versions DECLARED, not read from the artifacts)"
            if initial_version is None or new_version is None:
                r.say(
                    rid,
                    ver,
                    MISSING_INPUT,
                    subject,
                    "the rescoring does not record both version identifiers",
                    basis=basis,
                    read=read,
                    evidence=[subject, str(initial)],
                )
            elif initial_version == new_version:
                r.say(
                    rid,
                    ver,
                    CONTRADICTION,
                    subject,
                    f"a rescoring is declared and both sides carry version {new_version!r} -- "
                    f"two different results cannot share one version identifier{note}",
                    basis=basis,
                    read=read,
                    evidence=[subject, str(initial)],
                )
            else:
                r.say(
                    rid,
                    ver,
                    SATISFIED,
                    subject,
                    f"{initial_version!r} retained in {initial!r}, rescored as "
                    f"{new_version!r}{note}",
                    basis=basis,
                    read=read,
                    evidence=[subject, str(initial)],
                )

        # The source link is a separate claim: a rescoring can keep both
        # versions and still point at bytes nobody can reproduce.
        digest_pointer = entry.get("source_digest_from")
        digest = d.read(digest_pointer)
        if digest_pointer is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                f"{subject}#source-digest",
                "the rescoring records no digest of the artifact it rescored",
                basis=ARTIFACT,
                evidence=[subject],
            )
        elif not digest.found:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                f"{subject}#source-digest",
                _miss(digest, "the recorded source digest does not resolve"),
                basis=ARTIFACT,
                evidence=[subject],
            )
        else:
            actual = sha256_file(d.root / str(initial))
            if digest.value == actual:
                r.say(
                    rid,
                    ver,
                    SATISFIED,
                    f"{subject}#source-digest",
                    f"the recorded source digest matches the bytes of {initial!r}",
                    basis=ARTIFACT,
                    read=[str(digest_pointer)],
                    evidence=[subject, str(initial)],
                )
            else:
                r.say(
                    rid,
                    ver,
                    CONTRADICTION,
                    f"{subject}#source-digest",
                    f"records source digest {str(digest.value)[:16]}... for {initial!r}, whose "
                    f"bytes hash to {actual[:16]}... -- the link to the rescored source cannot "
                    f"be reproduced from this dossier",
                    basis=ARTIFACT,
                    read=[str(digest_pointer)],
                    evidence=[subject, str(initial)],
                )


def rule_empty_success(d: Dossier, r: Report) -> None:
    """PROV-EMPTY-01 -- a success that could not have failed.

    A reconciliation that compared zero fields reports "no discrepancy". That
    sentence is true and worthless.

    🔴 **Manifest-internal unless the entry points at the recorded counts.**
    Since `1.1.0`, `fields_compared_from` and `outcome_from` read the
    comparison's own record when the dossier retains it.
    """
    rid, ver = "PROV-EMPTY-01", "1.1.0"
    entries = d.block("comparisons")
    if not entries:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "the manifest declares no comparison summary",
            basis=MANIFEST_INTERNAL,
        )
        return
    for entry in entries:
        subject = str(entry.get("id", "?"))
        count_read = d.read(entry.get("fields_compared_from"))
        outcome_read = d.read(entry.get("outcome_from"))
        unresolved = [
            rd
            for key, rd in (("fields_compared_from", count_read), ("outcome_from", outcome_read))
            if entry.get(key) is not None and not rd.found
        ]
        if unresolved:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(unresolved[0], "a declared comparison field does not resolve"),
                basis=ARTIFACT,
            )
            continue
        compared = count_read.value if count_read.found else entry.get("fields_compared")
        outcome = outcome_read.value if outcome_read.found else entry.get("outcome")
        read = [p for p in (count_read.pointer, outcome_read.pointer) if p]
        basis = ARTIFACT if count_read.found else MANIFEST_INTERNAL
        note = "" if basis == ARTIFACT else " (declared, not read from an artifact)"

        if compared is None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                "the comparison does not say how much it compared",
                basis=basis,
                read=read,
            )
        elif not isinstance(compared, int) or isinstance(compared, bool):
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                f"fields_compared is not a count: {compared!r}",
                basis=basis,
                read=read,
            )
        elif compared == 0 and outcome in {"no_discrepancy", "pass", "ok"}:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"outcome {outcome!r} over zero comparisons -- a success that could not "
                f"have failed{note}",
                basis=basis,
                read=read,
            )
        elif compared == 0:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"zero comparisons, and the outcome says so: {outcome!r}{note}",
                basis=basis,
                read=read,
            )
        else:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"{compared} field(s) compared, outcome {outcome!r}{note}",
                basis=basis,
                read=read,
            )


def _digests(d: Dossier, side: dict) -> tuple[list[object], Read | None, list[str]]:
    """Resolve a side's declared output digests. Returns (values, failure, pointers)."""
    pointers = side.get("output_digest_from")
    if isinstance(pointers, str):
        pointers = [pointers]
    if not isinstance(pointers, list):
        return [], None, []
    values: list[object] = []
    resolved: list[str] = []
    for pointer in pointers:
        read = d.read(pointer)
        if not read.found:
            return [], read, resolved
        values.append(read.value)
        resolved.append(str(pointer))
    return values, None, resolved


def rule_parameter_effect(d: Dossier, r: Report) -> None:
    """PROV-EFFECT-01 -- a parameter declared applied whose effect is not observable.

    🔴 **Version 2 exists because version 1 took the manifest's word.** Setting
    `outputs_identical: false` in the manifest flipped a `CONTRADICTION` to a
    `SATISFIED` with `receipt.json` byte-identical.

    Now every input comes from the artifacts, and the four things the mandate
    separates stay separate:

    1. the **requested** parameter, read per side. Equal on both sides means the
       pair does not vary it -> `NOT_APPLICABLE`, and the seed case pins that:
       **a seed is never inferred from matching output**;
    2. the **recorded** parameter, read per side. Absent, null, or different
       from the request -> `INDETERMINABLE`: which value was in force cannot be
       established, so the pair decides nothing;
    3. the parameter **declared applied** -- which is the host having exported
       it as its own configuration, i.e. the recorded value matching the
       request. Not a manifest flag;
    4. the **observable effect**, from the output digests the artifacts record.

    🔴 Identical outputs do not prove the parameter was not applied, and
    different outputs do not prove the parameter is the cause. Both sentences
    are in the findings, not only here.

    ⚠ The digests are the ones the host's own receipt records; the outputs
    themselves are not re-hashed, because a dossier of receipts does not carry
    them.
    """
    rid, ver = "PROV-EFFECT-01", "2.0.0"
    pairs = d.block("paired_comparisons")
    if not pairs:
        r.say(
            rid,
            ver,
            NOT_APPLICABLE,
            "-",
            "no paired comparison is declared -- a parameter's effect is not decidable on "
            "a single artifact",
            basis=ARTIFACT,
        )
        return
    for pair in pairs:
        name = str(pair.get("parameter", "?"))
        left = pair.get("a") if isinstance(pair.get("a"), dict) else {}
        right = pair.get("b") if isinstance(pair.get("b"), dict) else {}
        subject = f"{name}:{left.get('run', '?')}~{right.get('run', '?')}"

        requested = [d.read(side.get("requested_from")) for side in (left, right)]
        recorded = [d.read(side.get("recorded_from")) for side in (left, right)]
        read = [rd.pointer for rd in requested + recorded if rd.pointer]

        unresolved = [rd for rd in requested if not rd.found]
        if unresolved:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(unresolved[0], f"a requested {name} does not resolve")
                + " -- without both requests, the pair cannot be read as varying one parameter",
                basis=ARTIFACT,
                read=read,
            )
            continue
        if requested[0].value == requested[1].value:
            r.say(
                rid,
                ver,
                NOT_APPLICABLE,
                subject,
                f"both sides REQUEST {name} = {requested[0].value!r}: this pair varies nothing "
                f"and binds on nothing. Identical output across it establishes nothing about "
                f"the parameter",
                basis=ARTIFACT,
                read=read,
            )
            continue

        unresolved = [rd for rd in recorded if not rd.found]
        if unresolved:
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                _miss(unresolved[0], f"a recorded {name} does not resolve")
                + " -- which value was in force cannot be established, so this pair decides "
                "nothing about the parameter's effect",
                basis=ARTIFACT,
                read=read,
            )
            continue
        null_side = [rd for rd in recorded if rd.is_null]
        if null_side:
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                f"one side records {name} as an explicit null: the host did not export the "
                f"value it was given, so whether it was applied cannot be established",
                basis=ARTIFACT,
                read=read,
            )
            continue
        mismatch = [
            (q.value, c.value)
            for q, c in zip(requested, recorded, strict=True)
            if q.value != c.value
        ]
        if mismatch:
            r.say(
                rid,
                ver,
                INDETERMINABLE,
                subject,
                f"a side requested {mismatch[0][0]!r} and records {mismatch[0][1]!r}: the "
                f"parameter actually in force is not established, so no effect can be read "
                f"off this pair",
                basis=ARTIFACT,
                read=read,
            )
            continue

        left_digests, left_fail, left_read = _digests(d, left)
        right_digests, right_fail, right_read = _digests(d, right)
        read = read + left_read + right_read
        failure = left_fail or right_fail
        if failure is not None:
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                _miss(failure, "a declared output digest does not resolve"),
                basis=ARTIFACT,
                read=read,
            )
            continue
        if not left_digests or not right_digests or len(left_digests) != len(right_digests):
            r.say(
                rid,
                ver,
                MISSING_INPUT,
                subject,
                "the pair does not point at comparable output digests on both sides -- "
                "whether the outputs differ cannot be read from the artifacts",
                basis=ARTIFACT,
                read=read,
            )
            continue

        identical = left_digests == right_digests
        shown = f"{len(left_digests)} recorded digest(s) per side"
        if identical:
            r.say(
                rid,
                ver,
                CONTRADICTION,
                subject,
                f"{name} differs across the pair ({requested[0].value!r} vs "
                f"{requested[1].value!r}), the host RECORDS each value as its own "
                f"configuration, and the {shown} are identical: no effect is observable in "
                f"this pair's scope. NOTE: this does NOT prove the parameter was not applied",
                basis=ARTIFACT,
                read=read,
            )
        else:
            r.say(
                rid,
                ver,
                SATISFIED,
                subject,
                f"{name} differs and the {shown} differ. NOTE: this does NOT establish that "
                f"{name} is the cause: nothing here isolates it from anything else that "
                f"varied",
                basis=ARTIFACT,
                read=read,
            )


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
    # 🔴 A conclusion checked only against the manifest is not a verified
    # provenance fact, however green it looks. Naming it here is what stops a
    # reader from counting it as one.
    for finding in report.findings:
        if finding["basis"] == MANIFEST_INTERNAL and finding["state"] in (SATISFIED, CONTRADICTION):
            out.append(
                f"{finding['rule']} on {finding['subject']}: {finding['state'].lower()} on the "
                f"MANIFEST'S INTERNAL CONSISTENCY only -- no artifact was read for it"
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
                mark = {ARTIFACT: "artifact", MANIFEST_INTERNAL: "MANIFEST ONLY", MIXED: "mixed"}[
                    finding["basis"]
                ]
                lines.append(
                    f"[{finding['state']:<15}] [{mark:^13}] "
                    f"{finding['rule']}@{finding['rule_version']} {finding['subject']} - "
                    f"{finding['detail']}"
                )
    manifest_only = sum(1 for f in report.findings if f["basis"] == MANIFEST_INTERNAL)
    lines += [
        "",
        "  ".join(f"{state.lower()}={report.count(state)}" for state in STATE_ORDER),
        f"conclusions resting on the manifest alone: {manifest_only}",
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
        "field_provenance_reference": {
            field: {"kind": kind, "authority": authority}
            for field, (kind, authority) in sorted(FIELD_PROVENANCE_REFERENCE.items())
        },
        "findings": report.findings,
        "counts": {state.lower(): report.count(state) for state in STATE_ORDER},
        "basis_counts": {
            basis: sum(1 for f in report.findings if f["basis"] == basis)
            for basis in (ARTIFACT, MIXED, MANIFEST_INTERNAL)
        },
        "verdict": (
            "contradiction" if report.count(CONTRADICTION) else "no_contradiction_within_scope"
        ),
        "not_established": not_established(report),
        "exit_code": report.exit_code(),
    }


def _utf8_console() -> None:
    """Never let a console encoding kill the report.

    A Windows console at cp1252 cannot encode the characters this tool uses in
    its prose, and a verifier that dies while printing its own findings is
    worse than one that prints them plainly. Findings themselves stay ASCII;
    this is the belt for everything else.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="backslashreplace")
            except (ValueError, OSError):  # pragma: no cover - exotic streams
                pass


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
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

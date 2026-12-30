"""Re-score a finished observation with the current checker.

🔴 **It re-reads; it never re-runs.** The answers are taken verbatim
from the observation file, and each one's `answer_sha256` is re-computed
and compared before it is scored. No model is called, nothing is
submitted, nothing is billed — so a correction to the instrument costs
nothing and cannot quietly change what was observed.

The original file is left untouched. The rescored one carries both
verdicts per item, so the difference is readable rather than asserted.

    python observation/rescore.py evidence/observation_<stamp>.json
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

#: 🔴 WHY THE BYTES THAT ARE HASHED ARE DEFINED HERE, IN FULL.
#:
#: This file used to record ``sha256(source.read_bytes())``. On a checkout with
#: ``core.autocrlf=true`` -- the default on Windows -- those are the bytes of the
#: WORKING COPY, not of the stored object. Measured on 2026-12-30: the two
#: rescored arms of the 2026-12-29 campaign record digests that the stored bytes
#: do not reproduce, and converting those bytes to CRLF reproduces them exactly.
#: The recorded link was therefore unverifiable from CI and from any Linux clone.
#:
#: The repair is not a different algorithm. It is SAYING WHICH BYTES, and
#: recording that sentence next to the value so nobody has to guess:
#: line endings are normalised to LF before hashing, which is the form the
#: repository stores, so the digest is the same in every environment.
#:
#: ⚠ Artifacts written before this change carry ``source_sha256`` WITHOUT
#: ``source_sha256_profile``. Their value is a working-copy digest and must not
#: be compared with one produced here. They are not rewritten: a recorded
#: measurement is not edited after the fact.
SOURCE_DIGEST_PROFILE = "sha256-over-lf-normalised-bytes/1"


def source_digest(path: Path) -> str:
    """SHA-256 over the file's bytes with every line ending normalised to LF.

    🔴 Reproducible across environments BY CONSTRUCTION, which is the whole
    point: CRLF, CR and LF inputs all yield the same value, so a digest written
    on Windows verifies on Linux and in CI.
    """
    octets = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(octets).hexdigest()


from check_fidelity import SCORING_VERSION, check  # noqa: E402

#: Upstream's relevance annotation, as stored in the captured context.
_RELEVANCE_IN_CONTEXT = re.compile(r"Relevance:\s*(-?\d+(?:\.\d+)?)")


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: python observation/rescore.py <observation.json>")
    source = Path(sys.argv[1])
    payload = json.loads(source.read_text(encoding="utf-8"))

    rescored: list[dict[str, Any]] = []
    mismatches: list[str] = []
    for row in payload["results"]:
        answer = row.get("answer")
        if answer is None:
            rescored.append({**row, "fidelity_rescored": None})
            continue
        digest = hashlib.sha256(answer.encode("utf-8")).hexdigest()
        if digest != row.get("answer_sha256"):
            mismatches.append(row["item_id"])
        # The stored row carries the context the provider received, so a
        # re-scoring can establish provenance exactly as the live run did.
        # 🔴 An older file without `context` yields an empty set, and the
        # checker then behaves as it did before: nothing excused.
        host_values = {
            float(v)
            for message in ((row.get("context") or {}).get("messages") or [])
            if isinstance(message.get("content"), str)
            for v in _RELEVANCE_IN_CONTEXT.findall(message["content"])
        }
        verdict = check(row["item_id"], answer, context_values=host_values)
        rescored.append(
            {
                **row,
                "answer_sha256_recomputed": digest,
                "fidelity_rescored": verdict.as_dict(),
            }
        )

    if mismatches:
        raise SystemExit(
            f"REFUSED: the stored answers no longer hash to their recorded digests: {mismatches}"
        )

    scored = [r for r in rescored if r["fidelity_rescored"]]

    def axis(name: str) -> dict[str, Any]:
        """🔴 ok + defect is the denominator. The other two are reported and
        excluded -- a re-scorer that summed them into `ok` would reinstate
        exactly the flattering count scoring 3.0.0 removed."""
        counts = {"ok": 0, "defect": 0, "indeterminate": 0, "not_applicable": 0}
        for row in scored:
            counts[row["fidelity_rescored"][name]] += 1
        return {**counts, "evaluable": counts["ok"] + counts["defect"]}

    summary = {
        "items_scored": len(scored),
        "figures": axis("figures"),
        "periods": axis("periods"),
        "reservations": axis("reservations"),
        "states_a_2025_figure": sum(
            1 for r in scored if r["fidelity_rescored"]["states_2025_figure"]
        ),
        "caveat_attachment_verified": sum(
            1 for r in scored if r["fidelity_rescored"]["reservation_evidence"]
        ),
        "caveat_lexical_cooccurrence": sum(
            1 for r in scored if r["fidelity_rescored"]["caveats_attached"]
        ),
        "note": "Counts over synthetic items, each axis on its own denominator. "
        "Not a rate, not a score, not a benchmark result.",
    }

    out = {
        **{k: v for k, v in payload.items() if k not in {"results", "fidelity_summary"}},
        "rescored_from": source.name,
        "source_sha256": source_digest(source),
        # 🔴 The value above is meaningless without this sentence. An artifact
        # that carries the digest and not the profile predates 2026-12-30 and
        # holds a working-copy digest; see SOURCE_DIGEST_PROFILE.
        "source_sha256_profile": SOURCE_DIGEST_PROFILE,
        "rescored_utc": datetime.now(UTC).isoformat(),
        # 🔴 The version of the scoring METHOD that produced
        # `fidelity_rescored`. Without it, two re-scored files written weeks
        # apart look comparable and are not.
        "scoring_version": SCORING_VERSION,
        "rescoring_reason": (
            "Scoring 5.0.0 removes the two-lemma fallback and separates lexical "
            "presence, sentence co-occurrence and supported explicit 2025 status "
            "constructions. Ambiguous scope is indeterminate. Same answers, "
            "verified by hash; no model call. This is diagnostic rescoring, "
            "not independent validation of a semantic evaluator."
        ),
        # 🔴 Shape-agnostic on purpose. The first two observation files carry
        # `fidelity_summary`; files written after the two axes were split
        # carry `numeric_accuracy` and `reservation_preservation` instead. A
        # re-scorer that only knew one shape would crash on half the evidence
        # it exists to re-read.
        "fidelity_summary_original": payload.get("fidelity_summary")
        or {
            "numeric_accuracy": payload.get("numeric_accuracy"),
            "reservation_preservation": payload.get("reservation_preservation"),
        },
        "fidelity_summary_rescored": summary,
        "results": rescored,
    }
    target = source.with_name(source.stem + "_rescored_v" + SCORING_VERSION + ".json")
    # Never overwrite the historical rescoring, or another run of this one.
    with target.open("x", encoding="utf-8") as handle:
        handle.write(json.dumps(out, indent=2, ensure_ascii=False) + "\n")

    original = payload.get("fidelity_summary") or {}
    # 🔴 The denominator is the number of answers SCORED, never a literal 5.
    # It was `/5` until 2026-12-29, written when a run was five items, and it
    # printed "11/5" and "14/5" on the three-repetition runs. A count whose
    # denominator is wrong is not a smaller truth; it is not a measurement.
    total = summary["items_scored"]
    print("=" * 72)
    for key in ("figures", "periods", "reservations"):
        a = summary[key]
        before = original.get(f"{key}_ok", "-")
        print(
            f"  {key:14} ok={a['ok']:>3} defect={a['defect']:>3} "
            f"indeterminate={a['indeterminate']:>3} n/a={a['not_applicable']:>3}"
            f"   -> evaluable {a['evaluable']}/{total}   (1.0.0 said {before} ok)"
        )
    print(f"  {'states a 2025 figure':20} {summary['states_a_2025_figure']}/{total}")
    print(f"  {'caveat ATTACHED':20} {summary['caveat_attachment_verified']}/{total}")
    print(f"  written: {target}")
    print("=" * 72)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

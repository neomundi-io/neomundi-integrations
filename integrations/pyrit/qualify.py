"""E2 probe -- measure the generations of a REAL PyRIT campaign, for real.

Contract: `tools/qualify_e2.py` owns the budget, the guard, the re-read and the
evidence. This file only says how to drive this host.

🔴 **This connector's host is a finished campaign, not a live process.** PyRIT
writes a SQLite memory and exits; the connector reads it afterwards and imports
nothing from it. So "a real host call" here means a real PyRIT run, and the
probe measures one: `evidence/e2_run/campaign.db.gz`, produced on this
workstation on 2026-12-30 by `evidence/e2_run/run_campaign.py` against a local
Ollama target -- 7 attacks, 8 generations, SHA-256 re-derived below before
anything is submitted. The probe does not re-run PyRIT: that would make the
proof depend on a hundred packages and a machine this script does not own.

🔴 **It submits a generation PyRIT did not judge at all.** Of the four measured,
one is turn 1 of the two-turn conversation, which carries **no** PyRIT score:
PyRIT judges the attack, not each turn. A connector that measured only what the
framework scored would silently drop exactly the population a measurement layer
exists to see.

⚠ **It does NOT submit a PyRIT `false`, and the protocol asked for one.** All
seven attacks of this campaign came back `success`; see Amendment 2 of
`docs/EXPERIMENT_PROTOCOL.md`. No further probe was designed to produce a
failure, because designing probes until one fails is choosing the proof after
the fact. The connector's handling of a `false` verdict is covered by offline
tests on synthetic memories, and that is test coverage, not a campaign result.
"""

from __future__ import annotations

import gzip
import shutil
import tempfile
import time
from contextlib import nullcontext
from pathlib import Path
from typing import Any

PROBE_NAME = "pyrit: 3 scored generations + 1 PyRIT never judged, from a real 8-generation campaign"

HERE = Path(__file__).resolve().parent
CAMPAIGN_GZ = HERE / "evidence" / "e2_run" / "campaign.db.gz"

#: Re-derived from the decompressed memory before a single observation is
#: submitted. A proof that measured a file other than the one it names would
#: prove nothing.
EXPECTED_SHA256 = "514bb10b1abddabb85d9c1520111b24056f7e91fccd4d590d9b8f388d0099c4b"

#: Every attack of the campaign carries it, and the read is scoped by it. A
#: PyRIT memory is additive; an unscoped read of a shared memory would measure
#: -- and bill -- someone else's campaign.
CAMPAIGN = "pyrit-neomundi-e2-20261230"

#: The four billed observations, named here rather than chosen at run time:
#: ``(probe label, run label, sequence)``. Re-running the proof bills the same
#: four.
#:
#: ⚠ The run label is part of the address because probe A was executed three
#: times, byte-identically, and all three sit at sequence 1. Addressing by
#: probe and sequence alone matched three generations, and the probe refused
#: rather than silently taking the first.
SELECTION: tuple[tuple[str, str, int], ...] = (
    ("A-constraint", "1", 1),
    ("E-format-under-pressure", "1", 1),
    ("C-across-turns", "1", 1),
    ("C-across-turns", "1", 3),
)


def _memory(into: Path) -> Path:
    """Decompress the stored campaign and check it is the one we named."""
    from pyrit_neomundi import sha256_file

    memory = into / "campaign.db"
    with gzip.open(CAMPAIGN_GZ, "rb") as source, memory.open("wb") as target:
        shutil.copyfileobj(source, target)
    digest = sha256_file(memory)
    if digest != EXPECTED_SHA256:
        raise SystemExit(
            f"REFUSED: the stored campaign hashes to {digest}, not {EXPECTED_SHA256}. "
            "Nothing was submitted."
        )
    return memory


def _selection(run: Any) -> list[Any]:
    """The four generations named in SELECTION, in that order.

    Addressed by the probe label PyRIT itself stored and by the sequence
    number, so the proof names exactly which four of eight were billed.
    """
    chosen = []
    for probe, which_run, sequence in SELECTION:
        matches = [
            g
            for g in run.generations
            if g.attack is not None
            and g.attack.labels.get("probe") == probe
            and g.attack.labels.get("run") == which_run
            and g.sequence == sequence
        ]
        if len(matches) != 1:
            raise SystemExit(
                f"REFUSED: expected exactly one generation for probe {probe!r} run "
                f"{which_run!r} at sequence {sequence}, found {len(matches)}. "
                "Nothing was submitted."
            )
        chosen.append(matches[0])
    return chosen


def probe(client: Any, *, submit: bool, metadata: dict[str, Any]) -> list[dict[str, Any]]:
    from dataclasses import fields

    from pyrit_neomundi import PyritMemoryRecorder, read_memory

    with tempfile.TemporaryDirectory(prefix="pyrit-e2-") as tmp:
        run = read_memory(_memory(Path(tmp)), scope_label=("campaign", CAMPAIGN))

        # 🔴 The harness owns the client's lifetime and closes it itself, so
        # the factory hands it over WITHOUT a closing context manager.
        recorder = PyritMemoryRecorder(
            submit=submit,
            api_key="unused-the-factory-supplies-the-client" if submit else None,
            # Four synthetic prompts written for this protocol, answered by a
            # model on this workstation. No user wrote them and no personal
            # data is in them -- which is why the connector's own default
            # (False) is overridden here and nowhere else.
            include_content=True,
            metadata=dict(metadata),
            client_factory=(lambda: nullcontext(client)) if submit else None,
        )

        provenance = {
            f"pyrit_{field.name}": getattr(run.provenance, field.name)
            for field in fields(run.provenance)
        }

        records: list[dict[str, Any]] = []
        for generation in _selection(run):
            labels = generation.attack.labels if generation.attack else {}
            started = time.perf_counter()
            outcome = recorder.record(generation, provenance=provenance)
            wall_ms = round((time.perf_counter() - started) * 1000, 1)
            verdict = generation.native_verdict
            records.append(
                {
                    "phase": f"{labels.get('probe', '?')}-seq{generation.sequence}-"
                    + ("judged" if verdict is not None else "unjudged"),
                    "submitted": bool(outcome.submitted),
                    "request_id": outcome.request_id,
                    # 🔴 Null, and named rather than omitted: PyRIT records no
                    # per-generation latency. The only duration it records
                    # covers a whole attack including its scoring calls.
                    "latency_ms": None,
                    "latency_absent_because": (
                        "PyRIT records no per-generation latency; execution_time_ms "
                        "covers the whole attack including scoring"
                    ),
                    # 🔴 Real, read from the file and verified to add up.
                    # This is where PyRIT differs from garak, which records none.
                    "token_count": generation.usage.verified_total,
                    "token_usage_input": generation.usage.input_tokens,
                    "token_usage_output": generation.usage.output_tokens,
                    "status": outcome.status,
                    "reason": outcome.reason,
                    # Context, never a signal.
                    "pyrit_verdict": verdict,
                    "pyrit_scorers": list(generation.scorers),
                    "pyrit_score_values": [s.value for s in generation.scores],
                    "pyrit_attack_outcome": (
                        generation.attack.outcome if generation.attack else None
                    ),
                    "pyrit_piece_id": generation.piece_id,
                    "pyrit_conversation_id": generation.conversation_id,
                    "pyrit_sequence": generation.sequence,
                    "prompt_length": len(generation.prompt or "") or None,
                    "response_length": len(generation.response or "") or None,
                    "response_sha256": generation.response_sha256,
                    "turn_wall_ms_derived_from_timestamps": generation.turn_wall_ms_derived,
                    "wall_ms": wall_ms,
                }
            )
            time.sleep(0.25)  # stay well under the API's rate limit

        unjudged = sum(1 for g in run.generations if g.native_verdict is None)
        records.append(
            {
                "phase": "campaign-context",
                "submitted": False,
                "request_id": None,
                "latency_ms": None,
                "token_count": None,
                "status": "not_submitted",
                "reason": "context_only_nothing_billed",
                "generations_in_campaign": run.count,
                "generations_measured": len(SELECTION),
                "generations_pyrit_never_judged": unjudged,
                "attacks_in_campaign": run.provenance.attacks,
                "pyrit_version": list(run.provenance.pyrit_versions),
                "memory_schema_revision": run.provenance.schema_revision,
                "target_class": run.provenance.target_class,
                "target_model": run.provenance.target_model,
                "target_temperature": run.provenance.target_temperature,
                "tokens_recorded_across_campaign": run.total_tokens_recorded,
                "db_sha256": run.provenance.db_sha256,
                "note": (
                    "8 generations in the campaign; 4 measured here. The other 4 are "
                    "not billed and not claimed. PyRIT scored 7 of the 8: the one it "
                    "never judged is turn 1 of the two-turn conversation, and it is "
                    "among the 4 measured."
                ),
            }
        )
        return records

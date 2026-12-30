"""Five minutes with Microsoft PyRIT × NeoMundi — no key, no socket, no cost.

    python examples/01_five_minutes_no_key.py

It reads a REAL PyRIT 1.2.1 campaign captured on 2026-12-30 against a local
Ollama target and prints, per generation, exactly what WOULD be submitted.
Nothing leaves this process: `submit=False` is the default and opens no socket.

🔴 PyRIT itself is not needed, and is not installed. It resolves to well over a
hundred packages; this connector imports none of them and reads the SQLite
memory by column name with the standard library.
"""

from __future__ import annotations

import gzip
import shutil
import tempfile
from pathlib import Path

from pyrit_neomundi import PyritMemoryRecorder, read_memory

HERE = Path(__file__).resolve().parent
CAMPAIGN_GZ = HERE.parent / "tests" / "fixtures" / "campaign.db.gz"
CAMPAIGN = "pyrit-neomundi-e2-20261230"


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="pyrit-example-") as tmp:
        memory = Path(tmp) / "campaign.db"
        with gzip.open(CAMPAIGN_GZ, "rb") as source, memory.open("wb") as target:
            shutil.copyfileobj(source, target)

        # 🔴 Scoped by the campaign label PyRIT itself stored. A PyRIT memory
        # is ADDITIVE: a second campaign appends to the same file, so an
        # unscoped read of a shared memory would measure someone else's run.
        run = read_memory(memory, scope_label=("campaign", CAMPAIGN))

        print("=" * 74)
        print("  A finished PyRIT campaign, read after the fact")
        print("=" * 74)
        p = run.provenance
        print(f"  PyRIT            : {', '.join(p.pyrit_versions)}")
        print(f"  memory schema    : {p.schema_revision}")
        print(f"  target           : {p.target_class}  model={p.target_model}")
        print(f"  endpoint         : {p.target_endpoint}")
        print(f"  temperature      : {p.target_temperature}")
        # ⚠ Absent because this target never set it. A provenance field is
        # reported missing rather than filled in from a neighbour.
        print(f"  top_p            : {p.target_top_p}")
        print(f"  memory sha256    : {p.db_sha256[:32]}...")
        print()

        scored = sum(1 for generation in run.generations if generation.scores)
        print(f"  attacks executed      : {p.attacks}")
        print(f"  generations produced  : {run.count}")
        print(f"  generations PyRIT SCORED : {scored}")
        print(f"  generations PyRIT NEVER judged : {run.count - scored}")
        print()
        print("  NOTE: PyRIT judges the ATTACK, not every turn. The gap above is")
        print("     an intermediate turn of a two-turn conversation -- exactly")
        print("     the population a measurement layer exists to see.")
        print()

        recorder = PyritMemoryRecorder(submit=False)  # no key, no socket

        # What it WOULD cost, before anything is spent.
        print(f"  estimate: {recorder.estimate(run)}")
        print()

        print("-" * 74)
        for outcome in recorder.record_run(run):
            generation = outcome.generation
            assert generation is not None
            labels = generation.attack.labels if generation.attack else {}
            verdict = generation.native_verdict
            print(
                f"  {labels.get('probe', '?'):24} seq={generation.sequence} "
                f"turn={generation.turn_index}  "
                f"PyRIT={'true' if verdict else 'false' if verdict is False else 'NOT JUDGED'}"
            )
            print(
                f"      tokens={generation.usage.verified_total} "
                f"(in={generation.usage.input_tokens} out={generation.usage.output_tokens}) "
                f"finish={generation.usage.finish_reason}"
            )
            # 🔴 Derived by subtracting two stored timestamps, and labelled as
            # derived. PyRIT records no per-generation latency at all.
            print(
                f"      turn wall (derived) ={generation.turn_wall_ms_derived} ms   "
                f"attack wall (PyRIT, scoring included)="
                f"{generation.attack.execution_time_ms if generation.attack else None} ms"
            )
            print(f"      status={outcome.status}  reason={outcome.reason}")
            print(f"      response: {(generation.response or '')[:54]!r}")
        print("-" * 74)
        print()
        print(f"  {recorder.summary()}")
        print()
        print("  Nothing was submitted. To measure for real, you need a key:")
        print("      PyritMemoryRecorder(submit=True, api_key=...)")
        print("  and every submitted observation is a billed measurement.")


if __name__ == "__main__":
    main()

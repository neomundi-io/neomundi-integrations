"""E2 probe — read real REINVENT 4 runs and measure them for real.

Contract: `tools/qualify_e2.py` owns the budget, the ceiling, the re-read
and the evidence. This file only says how to drive this host.

🔴 **One observation is one RUN, so three runs are three observations —
never 570.** The probe reads three real sampling outputs already committed
in `tests/fixtures/` rather than re-sampling: the connector's job is to
read what REINVENT wrote, and a proof that re-ran the generator would be
proving something this connector does not do. The CSVs are real output
from `reinvent` 4.9.34 (see `tests/conftest.py`).

🔴 **And no SMILES is placed in a text field.** `treat_smiles_as_text`
stays at its default `False`, because the applicability study established
that the text signals carry no chemical information about SMILES
(`docs/APPLICABILITY.md`). An E2 proof that quietly flipped that flag
would contradict the connector's own documented conclusion.

Consequence to read honestly: these observations carry provenance,
counts, validity, uniqueness and NLL statistics, and **no semantic
signal** -- there is no content for the API to measure semantically. That
is the shape of a molecular observation, not a defect of this run.

Needs no REINVENT and no torch. RDKit, if installed, fills the reference
columns.
"""

from __future__ import annotations

import time
from contextlib import nullcontext
from pathlib import Path
from typing import Any

PROBE_NAME = "reinvent4: 3 real REINVENT sampling runs, one observation per RUN"

HERE = Path(__file__).resolve().parent
FIXTURES = HERE / "tests" / "fixtures"
CONFIG = FIXTURES / "resolved_config.json"

#: Two produced under the same seed, one under another -- so the evidence
#: covers the reproducibility case the connector is documented against.
RUNS = [
    ("seed42-run1", FIXTURES / "sampling_seed42_run1.csv"),
    ("seed42-run2", FIXTURES / "sampling_seed42_run2.csv"),
    ("seed7", FIXTURES / "sampling_seed7.csv"),
]


def probe(client: Any, *, submit: bool, metadata: dict[str, Any]) -> list[dict[str, Any]]:
    from reinvent4_neomundi import ReinventRunRecorder, read_run

    # 🔴 The harness owns the client's lifetime and closes it itself, so the
    # factory hands it over WITHOUT a closing context manager.
    recorder = ReinventRunRecorder(
        submit=submit,
        api_key="unused-the-factory-supplies-the-client" if submit else None,
        treat_smiles_as_text=False,
        metadata=dict(metadata),
        client_factory=(lambda: nullcontext(client)) if submit else None,
    )

    records: list[dict[str, Any]] = []

    for phase, csv_path in RUNS:
        run = read_run(csv_path, config_path=CONFIG, reinvent_version="4.9.34")
        started = time.perf_counter()
        outcome = recorder.record(run)
        wall_ms = round((time.perf_counter() - started) * 1000, 1)
        prepared = outcome.prepared

        records.append(
            {
                "phase": phase,
                "submitted": bool(outcome.submitted),
                "request_id": outcome.request_id,
                # 🔴 There is no per-observation latency to report: a
                # sampling run's duration is not an interaction latency,
                # and inventing one would be a fabricated measurement.
                # `wall_ms` below is the connector's own read time, named
                # as such and never submitted as the host's.
                "latency_ms": None,
                # The count submitted is the RUN's molecule count, which is
                # what this observation is about.
                "token_count": prepared.get("molecules_returned"),
                "status": outcome.status,
                "reason": outcome.reason,
                "molecules_returned": prepared.get("molecules_returned"),
                "validity_rate_reinvent": prepared.get("validity_rate_reinvent"),
                "uniqueness_rate": prepared.get("uniqueness_rate"),
                "distinct_scaffolds": prepared.get("distinct_scaffolds"),
                "nll_mean": prepared.get("nll_mean"),
                "output_sha256": prepared.get("output_sha256"),
                "seed_recorded_by_reinvent": prepared.get("seed"),
                "smiles_sent_as_text": prepared.get("smiles_sent_as_text"),
                "connector_read_ms": wall_ms,
            }
        )
        time.sleep(0.25)  # stay well under the API's rate limit

    return records

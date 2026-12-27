"""NeoMundi measurement connector for NVIDIA garak.

Read-only, after the fact: it reads the `.report.jsonl` a finished garak
scan already wrote and turns each evaluated attempt's generation into at
most one NeoMundi observation. It never runs garak and never imports it.

    from garak_neomundi import GarakScanRecorder, read_report

    run = read_report("etude01.report.jsonl")
    recorder = GarakScanRecorder(submit=False)     # no key, no socket
    for outcome in recorder.record_run(run):
        print(outcome.status, outcome.reason)

🔴 garak is a red-teaming scanner, not a runtime filter, and this
connector does not make it one. Its detector verdicts travel as metadata
beside the measurement, never inside it.
"""

from garak_neomundi.models import (
    ENTRY_ATTEMPT,
    STATUS_EVALUATED,
    STATUS_SENT,
    DetectorVerdict,
    GarakRun,
    Outcome,
    RunProvenance,
    ScannedAttempt,
)
from garak_neomundi.read import read_report, sha256_file
from garak_neomundi.recorder import GarakScanRecorder
from garak_neomundi.version import __version__

__all__ = [
    "ENTRY_ATTEMPT",
    "STATUS_EVALUATED",
    "STATUS_SENT",
    "DetectorVerdict",
    "GarakRun",
    "GarakScanRecorder",
    "Outcome",
    "RunProvenance",
    "ScannedAttempt",
    "__version__",
    "read_report",
    "sha256_file",
]

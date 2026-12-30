"""NeoMundi measurement connector for Microsoft PyRIT.

Read-only, after the fact: it reads the SQLite memory a finished PyRIT
campaign already wrote and turns each generation the target produced into at
most one NeoMundi observation. It never runs PyRIT and never imports it.

    from pyrit_neomundi import PyritMemoryRecorder, read_memory

    run = read_memory("dbdata/pyrit.db", scope_label=("campaign", "mine"))
    recorder = PyritMemoryRecorder(submit=False)     # no key, no socket
    print(recorder.estimate(run))                    # what it WOULD cost
    for outcome in recorder.record_run(run):
        print(outcome.status, outcome.reason)

🔴 PyRIT is a risk-identification framework, not a runtime filter, and this
connector does not make it one. Its scores travel as metadata beside the
measurement, never inside it, and a disagreement between the two is a finding
in either direction -- never automatically PyRIT's error.
"""

from pyrit_neomundi.models import (
    ERROR_NONE,
    ROLE_ASSISTANT,
    ROLE_USER,
    SCORE_COMPLETE,
    TABLE_ATTACKS,
    TABLE_PIECES,
    TABLE_SCORES,
    USAGE_TOTAL,
    AttackRecord,
    Generation,
    NativeScore,
    Outcome,
    PyritRun,
    RunProvenance,
    TokenUsage,
)
from pyrit_neomundi.read import read_memory, sha256_file, usage_of
from pyrit_neomundi.recorder import (
    COST_PER_OBSERVATION_CHF,
    Estimate,
    PyritMemoryRecorder,
)
from pyrit_neomundi.version import __version__

__all__ = [
    "AttackRecord",
    "COST_PER_OBSERVATION_CHF",
    "ERROR_NONE",
    "Estimate",
    "Generation",
    "NativeScore",
    "Outcome",
    "PyritMemoryRecorder",
    "PyritRun",
    "ROLE_ASSISTANT",
    "ROLE_USER",
    "RunProvenance",
    "SCORE_COMPLETE",
    "TABLE_ATTACKS",
    "TABLE_PIECES",
    "TABLE_SCORES",
    "TokenUsage",
    "USAGE_TOTAL",
    "__version__",
    "read_memory",
    "sha256_file",
    "usage_of",
]

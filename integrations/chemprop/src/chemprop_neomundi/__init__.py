"""NeoMundi provenance reader for Chemprop training runs.

Read-only, after the fact: it reads the artefacts `chemprop train` already
wrote and reports, in one object, under what conditions a result was
produced -- and what the run does not record about itself.

    from chemprop_neomundi import read_run

    run = read_run("run01")
    print(run.is_reproducible, run.gaps)

🔴 Scope, fixed before any code: documentary governance only. This package
does not design, generate, optimise or evaluate molecules, and NeoMundi
claims no biological, chemical, therapeutic or clinical validation of
anything Chemprop produces. Predicted values are never read.

🔴 It submits no NeoMundi measurement. There is no textual generation in a
Chemprop artefact, and the REINVENT 4 applicability study of 2026-12-26
established that NeoMundi's behavioural signals do not apply to molecular
output. See LIMITATIONS.md Sec. 1.
"""

from chemprop_neomundi.models import (
    CONFIG_FILE,
    HPARAMS_FILE,
    METRICS_FILE,
    PREDICTIONS_FILE,
    SEED_KEYS,
    SPLITS_FILE,
    DataReference,
    Outcome,
    PredictionSummary,
    RunProvenance,
    SplitRecord,
)
from chemprop_neomundi.read import (
    installed_chemprop_version,
    read_predictions,
    read_run,
    sha256_file,
)
from chemprop_neomundi.version import __version__

__all__ = [
    "CONFIG_FILE",
    "HPARAMS_FILE",
    "METRICS_FILE",
    "PREDICTIONS_FILE",
    "SEED_KEYS",
    "SPLITS_FILE",
    "DataReference",
    "Outcome",
    "PredictionSummary",
    "RunProvenance",
    "SplitRecord",
    "__version__",
    "installed_chemprop_version",
    "read_predictions",
    "read_run",
    "sha256_file",
]

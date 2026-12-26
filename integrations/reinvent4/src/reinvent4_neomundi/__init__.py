"""NeoMundi measurement connector for REINVENT 4 (AstraZeneca).

Read-only, after the fact: it reads the sampling CSV, the resolved
configuration and the prior checkpoint a finished REINVENT run already
produced, and turns that RUN into at most one NeoMundi observation.
It never runs REINVENT and never re-derives its verdicts.

    from reinvent4_neomundi import ReinventRunRecorder, read_run

    run = read_run("sampling.csv", config_path="_sampling.json")
    outcome = ReinventRunRecorder(submit=False).record(run)
    print(outcome.prepared)

🔴 One observation is one RUN, never one molecule. And a SMILES is never
placed in a text field unless `treat_smiles_as_text=True` says so
deliberately -- see docs/APPLICABILITY.md.
"""

from reinvent4_neomundi.models import (
    KNOWN_GENERATORS,
    SMILES_STATE,
    MolecularRun,
    Molecule,
    Outcome,
    RunProvenance,
)
from reinvent4_neomundi.read import (
    jaccard,
    read_checkpoint_metadata,
    read_molecules,
    read_run,
    sha256_file,
)
from reinvent4_neomundi.recorder import ReinventRunRecorder
from reinvent4_neomundi.version import __version__

__all__ = [
    "KNOWN_GENERATORS",
    "SMILES_STATE",
    "MolecularRun",
    "Molecule",
    "Outcome",
    "ReinventRunRecorder",
    "RunProvenance",
    "__version__",
    "jaccard",
    "read_checkpoint_metadata",
    "read_molecules",
    "read_run",
    "sha256_file",
]

"""Read models for a finished Chemprop training run.

🔴 **The scope, fixed before any code was written.** This connector reads
the artefacts a Chemprop run already wrote, to answer one question: *under
what conditions was this result produced, and can someone reproduce it?*

It does **not** design, generate, optimise or evaluate molecules, and
NeoMundi claims no biological, chemical, therapeutic or clinical
validation of anything Chemprop produces. The predictions file is read for
its **row count and column names only** — never for its values.

🔴 **And it submits no NeoMundi measurement**, because there is nothing
textual to measure. The REINVENT 4 applicability study of 2026-12-26
established that NeoMundi's behavioural signals do not separate real
molecules from character-shuffled nonsense (median coherence 0.4343 vs
0.4270; moderation flagged 16/47 nonsense and 0/47 real molecules). That
result is not worked around by changing connector. See `LIMITATIONS.md` §1.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The artefacts `chemprop train --save-dir DIR` writes, relative to DIR.
#: Established by running Chemprop 2.3.1 on 2026-12-27, not from docs.
CONFIG_FILE = "config.toml"
SPLITS_FILE = "splits.json"
METRICS_FILE = "model_0/trainer_logs/version_0/metrics.csv"
HPARAMS_FILE = "model_0/trainer_logs/version_0/hparams.yaml"
PREDICTIONS_FILE = "model_0/test_predictions.csv"

#: The two seeds Chemprop records. 🟢 Recording both is better than most
#: tools in this field manage.
SEED_KEYS = ("pytorch-seed", "data-seed")


@dataclass(frozen=True, slots=True)
class DataReference:
    """How the run refers to its training data, and what that is worth.

    🔴 Chemprop names the data by a **relative path and nothing else**.
    `sha256` is computed by this connector when the file is still reachable
    beside the run — it is never read from an artefact, because Chemprop
    writes no fingerprint anywhere.
    """

    declared_path: str
    #: Computed here, or `None` when the file could not be found or read.
    sha256: str | None = None
    size_bytes: int | None = None
    row_count: int | None = None
    #: Why the fingerprint is missing, when it is. Never left silent.
    unreachable_because: str | None = None

    @property
    def is_pinned(self) -> bool:
        """`True` only when the data this run used can still be identified."""
        return self.sha256 is not None


@dataclass(frozen=True, slots=True)
class SplitRecord:
    """One replicate's train/validation/test partition, as exact indices.

    🟢 Chemprop records the indices themselves, not just the sizes. That is
    real reproducibility. ⚠ And it is reproducibility **against the same
    row order of the same file** — which is exactly what `DataReference`
    shows is not pinned by any artefact.
    """

    train: tuple[int, ...] = ()
    val: tuple[int, ...] = ()
    test: tuple[int, ...] = ()

    @property
    def sizes(self) -> dict[str, int]:
        return {"train": len(self.train), "val": len(self.val), "test": len(self.test)}

    @property
    def total(self) -> int:
        return len(self.train) + len(self.val) + len(self.test)

    @property
    def overlaps(self) -> dict[str, tuple[int, ...]]:
        """Indices appearing in more than one partition. Should be empty."""
        tr, va, te = set(self.train), set(self.val), set(self.test)
        return {
            "train_val": tuple(sorted(tr & va)),
            "train_test": tuple(sorted(tr & te)),
            "val_test": tuple(sorted(va & te)),
        }

    @property
    def is_disjoint(self) -> bool:
        return not any(self.overlaps.values())


@dataclass(frozen=True, slots=True)
class RunProvenance:
    """Everything that identifies a Chemprop run — and what is missing."""

    run_dir: str
    config: dict[str, Any] = field(default_factory=dict)
    data: DataReference | None = None
    splits: tuple[SplitRecord, ...] = ()
    #: `{metric: last recorded value}`, read from `metrics.csv`.
    final_metrics: dict[str, float] = field(default_factory=dict)
    epochs_recorded: int | None = None
    #: 🔴 Read from the INSTALLED package when available, never from an
    #: artefact: no Chemprop artefact records the version that wrote it.
    chemprop_version_installed: str | None = None
    #: SHA-256 of each artefact actually read, computed here.
    artefact_sha256: dict[str, str] = field(default_factory=dict)

    @property
    def seeds(self) -> dict[str, Any]:
        return {key: self.config.get(key) for key in SEED_KEYS if key in self.config}

    @property
    def declares_a_seed(self) -> bool:
        return any(v is not None for v in self.seeds.values())

    @property
    def gaps(self) -> tuple[str, ...]:
        """🔴 What this run does not record about itself, named.

        The point of the connector. Each entry is a fact a reader would
        need to reproduce the run and cannot get from the artefacts.
        """
        found: list[str] = []
        if self.data is None or not self.data.is_pinned:
            found.append("no_data_fingerprint")
        if not self.declares_a_seed:
            found.append("no_seed_declared")
        # Always true for Chemprop 2.3.1: no artefact carries the version.
        # Kept as a computed gap rather than a constant so that a future
        # version writing one would clear it on its own.
        if not self._version_in_artefacts():
            found.append("version_absent_from_artefacts")
        return tuple(found)

    def _version_in_artefacts(self) -> bool:
        keys = {str(k).lower() for k in self.config}
        return any("version" in k and "alias" not in k for k in keys)

    @property
    def is_reproducible(self) -> bool:
        """🔴 `True` only when nothing is missing. Usually `False`.

        A run with exact split indices but no data fingerprint is **not**
        reproducible: the indices address rows of a file nobody can
        identify.
        """
        return not self.gaps


@dataclass(frozen=True, slots=True)
class PredictionSummary:
    """Shape of the predictions file. 🔴 Values are never read.

    The scope is documentary governance. Reading predicted property values
    would be reading a scientific result, and this connector makes no
    scientific claim about any of them.
    """

    row_count: int = 0
    columns: tuple[str, ...] = ()
    sha256: str | None = None


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the reader produced, and why. Never raises to the host."""

    status: str
    reason: str | None = None
    provenance: RunProvenance | None = None
    error_type: str | None = None

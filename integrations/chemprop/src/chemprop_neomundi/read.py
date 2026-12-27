"""Read a finished Chemprop run from the artefacts it already wrote.

Pure: no network, no NeoMundi client, **no `chemprop` import required**.
A test reads the syntax tree to establish that last point — Chemprop pulls
torch, rdkit and lightning (6.1 GB, 81 packages measured on 2026-12-27),
and none of that belongs in an offline suite.

🟢 `chemprop` IS imported, lazily and optionally, for exactly one purpose:
reading the **installed version**, which no artefact records. If it is
absent, the field is `None` and the gap is named.
"""

from __future__ import annotations

import csv
import hashlib
import json
import tomllib
from pathlib import Path
from typing import Any

from chemprop_neomundi.models import (
    CONFIG_FILE,
    METRICS_FILE,
    PREDICTIONS_FILE,
    SPLITS_FILE,
    DataReference,
    PredictionSummary,
    RunProvenance,
    SplitRecord,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def installed_chemprop_version() -> str | None:
    """The version of Chemprop installed here, or `None`.

    🔴 This is the only place the version can come from. Searched for
    `version`, `chemprop`, `sha`, `hash`, `md5` and `commit` across every
    text artefact a run writes — `config.toml`, `splits.json`,
    `hparams.yaml`, `metrics.csv` — and across the root keys of `best.pt`:
    not one of them records it.
    """
    try:
        import chemprop
    except Exception:  # noqa: BLE001 - absence is an answer, not an error
        return None
    version = getattr(chemprop, "__version__", None)
    return str(version) if version else None


def _read_config(path: Path) -> dict[str, Any]:
    """`config.toml` is TOML-ish: Chemprop writes bare words unquoted."""
    text = path.read_text(encoding="utf-8")
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        pass
    # 🔴 Chemprop writes `task-type = regression`, which is not valid TOML.
    # Quoting bare right-hand sides is the minimum repair that keeps every
    # value readable; anything still unparseable is skipped, never guessed.
    repaired: list[str] = []
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        value = value.strip()
        if sep and value and value[0] not in "[\"'" and not _is_scalar(value):
            line = f'{key}= "{value}"'
        repaired.append(line)
    try:
        return tomllib.loads("\n".join(repaired))
    except tomllib.TOMLDecodeError:
        return {}


def _is_scalar(value: str) -> bool:
    if value in ("true", "false"):
        return True
    try:
        float(value)
    except ValueError:
        return False
    return True


def _read_splits(path: Path) -> tuple[SplitRecord, ...]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw = [raw]
    records: list[SplitRecord] = []
    for entry in raw if isinstance(raw, list) else []:
        if not isinstance(entry, dict):
            continue
        records.append(
            SplitRecord(
                train=tuple(int(i) for i in entry.get("train", []) or ()),
                val=tuple(int(i) for i in entry.get("val", []) or ()),
                test=tuple(int(i) for i in entry.get("test", []) or ()),
            )
        )
    return tuple(records)


def _read_metrics(path: Path) -> tuple[dict[str, float], int | None]:
    """Last recorded value per metric, and how many epochs appear.

    ⚠ `metrics.csv` has **two rows per epoch** — Lightning writes the
    validation metrics and the training loss on separate lines, each with
    blank cells for the other's columns. Taking the last row would lose
    half the metrics, so the last non-blank value of each column is read.
    """
    final: dict[str, float] = {}
    epochs: set[int] = set()
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            for key, value in row.items():
                if key is None or value is None or value == "":
                    continue
                try:
                    number = float(value)
                except ValueError:
                    continue
                if key == "epoch":
                    epochs.add(int(number))
                    continue
                if key == "step":
                    continue
                final[key] = number
    return final, (max(epochs) + 1 if epochs else None)


def _read_data_reference(declared: str, run_dir: Path) -> DataReference:
    """Fingerprint the declared data file, if it can still be found.

    🔴 The path is relative and Chemprop writes no fingerprint, so this is
    best-effort by construction: it works when the file still sits beside
    the run, and says so plainly when it does not.
    """
    candidates = [run_dir / declared, run_dir.parent / declared, Path(declared)]
    for candidate in candidates:
        try:
            if not candidate.is_file():
                continue
            with candidate.open(encoding="utf-8", newline="") as handle:
                rows = sum(1 for _ in handle) - 1
            return DataReference(
                declared_path=declared,
                sha256=sha256_file(candidate),
                size_bytes=candidate.stat().st_size,
                row_count=max(rows, 0),
            )
        except OSError:
            continue
    return DataReference(
        declared_path=declared,
        unreachable_because=(
            "the config names a relative path and Chemprop writes no fingerprint; "
            "the file was not found beside the run"
        ),
    )


def read_predictions(run_dir: str | Path) -> PredictionSummary | None:
    """Shape of the predictions file. 🔴 Values are deliberately not read."""
    path = Path(run_dir) / PREDICTIONS_FILE
    if not path.is_file():
        return None
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, [])
        rows = sum(1 for _ in reader)
    return PredictionSummary(row_count=rows, columns=tuple(header), sha256=sha256_file(path))


def read_run(run_dir: str | Path) -> RunProvenance:
    """Read a `--save-dir` directory into a `RunProvenance`.

    A missing artefact is an absence, never an error: a run interrupted
    after its config was written is still worth what it holds.
    """
    root = Path(run_dir)
    artefacts: dict[str, str] = {}

    config: dict[str, Any] = {}
    config_path = root / CONFIG_FILE
    if config_path.is_file():
        config = _read_config(config_path)
        artefacts[CONFIG_FILE] = sha256_file(config_path)

    splits: tuple[SplitRecord, ...] = ()
    splits_path = root / SPLITS_FILE
    if splits_path.is_file():
        splits = _read_splits(splits_path)
        artefacts[SPLITS_FILE] = sha256_file(splits_path)

    metrics: dict[str, float] = {}
    epochs: int | None = None
    metrics_path = root / METRICS_FILE
    if metrics_path.is_file():
        metrics, epochs = _read_metrics(metrics_path)
        artefacts[METRICS_FILE] = sha256_file(metrics_path)

    predictions_path = root / PREDICTIONS_FILE
    if predictions_path.is_file():
        artefacts[PREDICTIONS_FILE] = sha256_file(predictions_path)

    declared = config.get("data-path")
    if isinstance(declared, list):
        declared = declared[0] if declared else None
    data = _read_data_reference(str(declared), root) if declared else None

    return RunProvenance(
        run_dir=str(root),
        config=config,
        data=data,
        splits=splits,
        final_metrics=metrics,
        epochs_recorded=epochs,
        chemprop_version_installed=installed_chemprop_version(),
        artefact_sha256=artefacts,
    )

"""Read a finished REINVENT 4 run from the files REINVENT itself wrote.

Three artefacts, all of them the host's own output:

* the **sampling CSV** (`SMILES, SMILES_state, NLL`, plus generator-specific
  columns) -- `reinvent.runmodes.samplers.run_sampling.HEADERS` at v4.9;
* the **resolved configuration** REINVENT writes when `json_out_config` is
  set -- the authoritative record of what actually ran, including the seed;
* the **prior checkpoint**, which carries a uuid4 `model_id`, an xxhash
  `hash_id`, the training data source and a creation date.

🔴 **Nothing here re-runs REINVENT, and nothing here re-derives its
verdicts.** `SMILES_state` is REINVENT's own validity call, read as given.
RDKit is used strictly as an **independent reference** -- the roadmap names
it as a reference tool, not as a second generator -- and when RDKit and
REINVENT disagree, both answers are kept and the disagreement is reported.

RDKit is optional. Without it every RDKit-derived field stays `None`, which
is "not measured", never "measured as zero".
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

from reinvent4_neomundi.models import (
    SMILES_STATE,
    MolecularRun,
    Molecule,
    RunProvenance,
)


def _rdkit():
    """Return the RDKit pieces, or None. Imported lazily and never required."""
    try:
        from rdkit import Chem, RDLogger
        from rdkit.Chem.Scaffolds import MurckoScaffold
    except ImportError:  # pragma: no cover - exercised by the no-rdkit test
        return None
    RDLogger.DisableLog("rdApp.*")
    return Chem, MurckoScaffold


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_checkpoint_metadata(model_file: Path) -> dict[str, Any]:
    """The provenance REINVENT stamped into its own checkpoint.

    Needs `torch` to unpickle. Returns an empty mapping when torch is
    absent or the file cannot be read -- an absent provenance is reported
    as absent, never filled in.
    """
    try:
        import torch
    except ImportError:  # pragma: no cover
        return {}
    try:
        payload = torch.load(model_file, map_location="cpu", weights_only=False)
    except Exception:  # noqa: BLE001 - a bad checkpoint is an absence, not a crash
        return {}
    if not isinstance(payload, dict):
        return {}
    metadata = payload.get("metadata") or {}

    def _text(value: Any) -> str | None:
        """Coerce to str, keeping absence as absence.

        🔴 `model_id` is a `uuid.UUID` object in a real checkpoint, not a
        string -- found by a campaign header failing to serialise. Every
        field here ends up in JSON records and in API metadata, so a
        non-JSON type is a defect wherever it reaches.
        """
        return None if value is None else str(value)

    return {
        "model_type": _text(payload.get("model_type")),
        "model_id": _text(metadata.get("model_id")),
        "hash_id": _text(metadata.get("hash_id")),
        "data_source": _text(metadata.get("origina_data_source")),  # REINVENT's own spelling
        "creation_date": _text(metadata.get("creation_date")),
    }


def read_molecules(csv_path: Path, *, with_rdkit: bool = True) -> list[Molecule]:
    """Read REINVENT's sampling CSV into `Molecule` rows."""
    chem = _rdkit() if with_rdkit else None
    molecules: list[Molecule] = []

    with csv_path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            smiles = (row.get("SMILES") or "").strip()
            if not smiles:
                continue
            raw_state = row.get("SMILES_state")
            try:
                state = SMILES_STATE.get(int(raw_state), "unknown")
            except (TypeError, ValueError):
                state = "unknown"
            try:
                nll = float(row["NLL"])
            except (KeyError, TypeError, ValueError):
                nll = None

            canonical = scaffold = None
            parsable: bool | None = None
            if chem is not None:
                Chem, Murcko = chem
                mol = Chem.MolFromSmiles(smiles)
                parsable = mol is not None
                if mol is not None:
                    canonical = Chem.MolToSmiles(mol)
                    try:
                        scaffold = Murcko.MurckoScaffoldSmiles(mol=mol)
                    except Exception:  # noqa: BLE001 - a scaffold can genuinely fail
                        scaffold = None

            molecules.append(
                Molecule(
                    smiles=smiles,
                    state=state,
                    nll=nll,
                    canonical_smiles=canonical,
                    rdkit_parsable=parsable,
                    scaffold=scaffold,
                )
            )
    return molecules


def read_run(
    csv_path: str | Path,
    *,
    config_path: str | Path | None = None,
    model_file: str | Path | None = None,
    with_rdkit: bool = True,
    reinvent_version: str | None = None,
) -> MolecularRun:
    """Assemble one finished run from the host's own artefacts."""
    csv_path = Path(csv_path)
    config: dict[str, Any] = {}
    if config_path is not None:
        config = json.loads(Path(config_path).read_text(encoding="utf-8"))

    params = config.get("parameters") or {}
    declared_model = params.get("model_file")
    checkpoint = {}
    target = Path(model_file) if model_file else (Path(declared_model) if declared_model else None)
    if target is not None and target.is_file():
        checkpoint = read_checkpoint_metadata(target)

    provenance = RunProvenance(
        resolved_config=config,
        run_type=config.get("run_type"),
        generator=checkpoint.get("model_type"),
        # `seed: null` is REINVENT saying it ran unseeded. Preserved as
        # None, because "no seed" is the single most important fact about
        # whether a run can be reproduced.
        seed=config.get("seed"),
        device=config.get("device"),
        sample_strategy=params.get("sample_strategy"),
        temperature=params.get("temperature"),
        num_smiles_requested=params.get("num_smiles"),
        model_file=str(declared_model) if declared_model else None,
        model_id=checkpoint.get("model_id"),
        model_hash_id=checkpoint.get("hash_id"),
        model_data_source=checkpoint.get("data_source"),
        model_type=checkpoint.get("model_type"),
        output_sha256=sha256_file(csv_path),
        reinvent_version=reinvent_version,
    )

    return MolecularRun(
        provenance=provenance,
        molecules=tuple(read_molecules(csv_path, with_rdkit=with_rdkit)),
    )


def jaccard(left: frozenset[str], right: frozenset[str]) -> float | None:
    """Overlap of two canonical-SMILES sets. `None` when both are empty.

    The reproducibility measure for a stochastic generator: 1.0 means two
    runs produced the same molecules, 0.0 means they shared none.
    """
    if not left and not right:
        return None
    union = left | right
    if not union:
        return None
    return len(left & right) / len(union)

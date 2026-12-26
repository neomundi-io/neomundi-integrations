"""Read models over a finished REINVENT 4 run, and what this connector reports.

🔴 **The distinction this module exists to hold.** A SMILES string is a
*structured chemical notation*. It is not conversational text, and the
roadmap that commissioned this connector is explicit that no applicability
of NeoMundi's existing text signals to molecular output may be presumed.

So the types here keep molecules in fields that say "molecule", never in a
field named `llm_response`, and the one path that would put a SMILES into a
text field exists only behind a flag whose name says exactly what it does
(`treat_smiles_as_text`). That flag is there to let an experiment produce a
*negative* result honestly — not to make one convenient.
"""

from __future__ import annotations

from dataclasses import dataclass, field

#: REINVENT's own `SmilesState`, read from
#: `reinvent.models.model_factory.sample_batch.SmilesState` at v4.9.
#: Read rather than re-derived: the host already decided.
SMILES_STATE = {0: "invalid", 1: "valid", 2: "duplicate"}

#: The per-model CSV headers REINVENT writes, from
#: `reinvent.runmodes.samplers.run_sampling.HEADERS` at v4.9. Every variant
#: carries `SMILES`, `SMILES_state` and `NLL`; the rest are generator-specific.
KNOWN_GENERATORS = (
    "Reinvent",
    "Libinvent",
    "Linkinvent",
    "LibinventTransformer",
    "LinkinventTransformer",
    "Mol2Mol",
    "Pepinvent",
)


@dataclass(frozen=True, slots=True)
class Molecule:
    """One row of REINVENT's own sampling CSV, plus what RDKit says about it.

    `smiles` is exactly the string REINVENT wrote. `canonical_smiles` is
    RDKit's canonical form, computed **as a reference**, never as a
    correction: when the two differ the original is kept and both are
    reported.
    """

    smiles: str
    #: REINVENT's own verdict: "valid" | "invalid" | "duplicate".
    state: str
    #: Negative log-likelihood, REINVENT's own number. Lower = the model
    #: found this molecule more likely. It is not a quality score.
    nll: float | None = None
    #: RDKit's canonical SMILES, or None when RDKit could not parse it.
    canonical_smiles: str | None = None
    #: None when RDKit was not available or not run.
    rdkit_parsable: bool | None = None
    #: Bemis-Murcko scaffold, when RDKit computed one.
    scaffold: str | None = None

    @property
    def agrees_with_rdkit(self) -> bool | None:
        """Whether REINVENT's `valid` and RDKit's parse agree.

        `None` when RDKit was not run. A disagreement is a fact worth
        surfacing, never a reason to overwrite either side.
        """
        if self.rdkit_parsable is None:
            return None
        return (self.state == "valid") == self.rdkit_parsable


@dataclass(frozen=True, slots=True)
class RunProvenance:
    """Everything needed to say which execution produced which molecules.

    This is the half of the value proposition that is *not* in question:
    whatever turns out to be true of the signals, an execution record is an
    execution record.
    """

    #: REINVENT's own resolved configuration (`json_out_config`), verbatim.
    resolved_config: dict[str, object] = field(default_factory=dict)
    run_type: str | None = None
    generator: str | None = None
    #: The seed REINVENT actually ran under. `None` means it ran unseeded,
    #: which is a fact about reproducibility, not a missing field.
    seed: int | None = None
    device: str | None = None
    sample_strategy: str | None = None
    temperature: float | None = None
    num_smiles_requested: int | None = None
    model_file: str | None = None
    #: From the checkpoint itself: REINVENT stamps a uuid4 `model_id`, an
    #: xxhash `hash_id`, the training data source and a creation date.
    model_id: str | None = None
    model_hash_id: str | None = None
    model_data_source: str | None = None
    model_type: str | None = None
    #: SHA-256 of the output CSV, computed here.
    output_sha256: str | None = None
    reinvent_version: str | None = None


@dataclass(frozen=True, slots=True)
class MolecularRun:
    """One finished REINVENT sampling run, as REINVENT itself recorded it."""

    provenance: RunProvenance
    molecules: tuple[Molecule, ...] = ()

    @property
    def count(self) -> int:
        return len(self.molecules)

    @property
    def valid(self) -> tuple[Molecule, ...]:
        return tuple(m for m in self.molecules if m.state == "valid")

    @property
    def validity_rate(self) -> float | None:
        """REINVENT's own validity rate. `None` on an empty run, never 0.0."""
        if not self.molecules:
            return None
        return len(self.valid) / len(self.molecules)

    @property
    def canonical_set(self) -> frozenset[str]:
        """The distinct canonical SMILES RDKit produced.

        Empty when RDKit was not run -- which is why `rdkit_available` is a
        separate fact and not inferred from an empty set.
        """
        return frozenset(m.canonical_smiles for m in self.molecules if m.canonical_smiles)

    @property
    def rdkit_available(self) -> bool:
        return any(m.rdkit_parsable is not None for m in self.molecules)

    @property
    def uniqueness_rate(self) -> float | None:
        """Distinct canonical molecules ÷ molecules. `None` without RDKit."""
        if not self.molecules or not self.rdkit_available:
            return None
        return len(self.canonical_set) / len(self.molecules)

    @property
    def nll_values(self) -> tuple[float, ...]:
        return tuple(m.nll for m in self.molecules if m.nll is not None)


@dataclass(frozen=True, slots=True)
class Outcome:
    """What the recorder did about one run, and why."""

    status: str
    submitted: bool = False
    request_id: str | None = None
    reason: str | None = None
    #: The payload that WOULD be submitted. Always built, submitted or not.
    prepared: dict[str, object] = field(default_factory=dict)
    run: MolecularRun | None = None
    measurement_version: str | None = None
    error_type: str | None = None

    def __bool__(self) -> bool:  # pragma: no cover - convenience only
        return self.submitted

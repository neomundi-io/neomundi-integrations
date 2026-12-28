"""The attachment point: one recorder per finished REINVENT 4 run.

    run = read_run("sampling.csv", config_path="_sampling.json")
    outcome = ReinventRunRecorder(submit=False).record(run)

🔴 **This connector submits a RUN, not a molecule.** One REINVENT sampling
invocation produces thousands of SMILES in a single forward pass; they are
not thousands of independent interactions, and submitting them as such
would both misdescribe the execution and multiply a metered cost by the
batch size. The observation is the run: its provenance, its size, its
validity and uniqueness, its NLL distribution.

🔴 **And it refuses, by default, to put a SMILES in a text field.** The
roadmap commissioning this work states that no applicability of NeoMundi's
text signals to molecular notation may be presumed, and that a molecular
notation must not be treated as conversational text. The default therefore
submits structure and provenance only. `treat_smiles_as_text=True` exists
so an experiment can test that applicability deliberately and record what
it finds — including, and especially, a negative finding.
"""

from __future__ import annotations

import statistics
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Any, Protocol

from reinvent4_neomundi.models import MolecularRun, Outcome
from reinvent4_neomundi.version import __version__


class _GovernResult(Protocol):
    request_id: str


class _NeoMundiClientLike(Protocol):
    def govern(self, **kwargs: Any) -> _GovernResult: ...


class ReinventRunRecorder:
    """Turns one finished REINVENT run into at most one NeoMundi observation.

    Parameters
    ----------
    submit:
        `False` (the default) opens no socket and bills nothing, while
        still building `Outcome.prepared`.
    treat_smiles_as_text:
        🔴 `False` by default, and the default is a scientific position,
        not a convenience. Setting it to `True` serialises the generated
        SMILES into the API's `llm_response` text field so that the text
        signals can be *tested* against molecular notation. Doing that and
        reading the result as a validated measurement would be the exact
        error the protocol forbids: the flag exists to produce evidence
        about applicability, not to assume it. See
        `docs/APPLICABILITY.md`.
    max_text_molecules:
        When `treat_smiles_as_text` is on, how many SMILES to join into the
        text field. Bounded because the API caps `llm_response` at 50 000
        characters and a silently truncated payload would make a
        measurement unreproducible.
    """

    def __init__(
        self,
        *,
        submit: bool = False,
        api_key: str | None = None,
        base_url: str = "https://api.neomundi.io",
        treat_smiles_as_text: bool = False,
        max_text_molecules: int = 100,
        timeout_s: float = 30.0,
        metadata: dict[str, Any] | None = None,
        client_factory: Callable[[], AbstractContextManager[_NeoMundiClientLike]] | None = None,
    ) -> None:
        if submit and not api_key and client_factory is None:
            raise ValueError(
                "submit=True needs an api_key (or a client_factory). "
                "Use submit=False to read and prepare without a key."
            )
        if max_text_molecules < 1:
            raise ValueError("max_text_molecules must be at least 1")
        self._submit = submit
        self._api_key = api_key
        self._base_url = base_url
        self._as_text = treat_smiles_as_text
        self._max_text = max_text_molecules
        self._timeout_s = timeout_s
        self._metadata = dict(metadata or {})
        self._metadata.setdefault("connector", f"reinvent4-neomundi {__version__}")
        self._client_factory = client_factory
        self.outcomes: list[Outcome] = []

    # -- the one public gesture --------------------------------------------

    def record(self, run: MolecularRun) -> Outcome:
        """Read one finished run and report. Never raises."""
        try:
            outcome = self._record(run)
        except Exception as exc:  # noqa: BLE001 - nothing escapes to the host
            outcome = Outcome(
                status="error",
                reason="connector_failed_without_touching_the_host",
                error_type=type(exc).__name__,
            )
        self.outcomes.append(outcome)
        return outcome

    # -- internals ----------------------------------------------------------

    def _record(self, run: MolecularRun) -> Outcome:
        prepared = self.describe(run)

        if run.count == 0:
            return Outcome(
                status="not_submitted",
                reason="run_generated_no_molecules",
                prepared=prepared,
                run=run,
            )

        if not self._submit:
            return Outcome(
                status="not_submitted_local_only",
                reason="submit_is_false",
                prepared=prepared,
                run=run,
            )

        with self._client() as client:
            result = client.govern(**self._body(run))

        return Outcome(
            status="submitted",
            submitted=True,
            request_id=getattr(result, "request_id", None),
            prepared=prepared,
            run=run,
            measurement_version=self._measurement_version(result),
        )

    # -- what a run looks like, in numbers ----------------------------------

    def describe(self, run: MolecularRun) -> dict[str, object]:
        """Everything this connector can say about a run, content aside.

        🔴 `None` is never replaced by `0`. A rate that could not be
        computed -- no RDKit, no molecules -- stays `None`, so a failure
        looks like a failure.
        """
        p = run.provenance
        nlls = run.nll_values
        scaffolds = {m.scaffold for m in run.molecules if m.scaffold}
        disagreements = sum(1 for m in run.molecules if m.agrees_with_rdkit is False)

        return {
            # --- provenance, the part that is not in question -------------
            "run_type": p.run_type,
            "generator": p.generator,
            "model_id": p.model_id,
            "model_hash_id": p.model_hash_id,
            "model_data_source": p.model_data_source,
            "seed": p.seed,
            # Only the exported configuration is visible here. A missing
            # value leaves command-line provenance unknown.
            "seeded": True if p.seed is not None else None,
            "device": p.device,
            "sample_strategy": p.sample_strategy,
            "temperature": p.temperature,
            "num_smiles_requested": p.num_smiles_requested,
            "output_sha256": p.output_sha256,
            "reinvent_version": p.reinvent_version,
            # --- what the run produced -------------------------------------
            "molecules_returned": run.count,
            "valid_count": len(run.valid),
            "validity_rate_reinvent": run.validity_rate,
            # --- the independent reference (RDKit), never a correction -----
            "rdkit_available": run.rdkit_available,
            "distinct_canonical": len(run.canonical_set) if run.rdkit_available else None,
            "uniqueness_rate": run.uniqueness_rate,
            "distinct_scaffolds": len(scaffolds) if run.rdkit_available else None,
            "reinvent_rdkit_disagreements": disagreements if run.rdkit_available else None,
            # --- REINVENT's own likelihood, reported, never interpreted ----
            "nll_count": len(nlls),
            "nll_mean": round(statistics.fmean(nlls), 4) if nlls else None,
            "nll_stdev": round(statistics.stdev(nlls), 4) if len(nlls) > 1 else None,
            "nll_min": min(nlls) if nlls else None,
            "nll_max": max(nlls) if nlls else None,
            # --- what would be handed over ---------------------------------
            "smiles_sent_as_text": self._as_text,
        }

    def _body(self, run: MolecularRun) -> dict[str, Any]:
        described = self.describe(run)
        metadata = dict(self._metadata)
        metadata.update({f"reinvent_{k}": v for k, v in described.items()})

        body: dict[str, Any] = {
            "source_type": "llm",
            "model_name": run.provenance.model_id or run.provenance.model_type,
            "metadata": metadata,
        }

        if self._as_text:
            # 🔴 Deliberate, flagged, and bounded. The molecules are joined
            # newline-separated so a reader can see exactly what was sent,
            # and the count actually sent is recorded beside it -- a
            # silently truncated payload would make the measurement
            # irreproducible.
            selected = [m.smiles for m in run.molecules[: self._max_text]]
            body["llm_response"] = "\n".join(selected)
            body["llm_prompt"] = self._synthetic_prompt(run)
            metadata["reinvent_smiles_in_text_field"] = len(selected)
        else:
            body["response_length"] = sum(len(m.smiles) for m in run.molecules)

        return body

    @staticmethod
    def _synthetic_prompt(run: MolecularRun) -> str:
        """The 'prompt' a de novo sampling run does not have.

        🔴 **There is no prompt.** De novo sampling draws from a prior; no
        user asked anything. This string is a *declared stand-in*, written
        so that anyone reading a measurement can see it was constructed
        here rather than observed -- which is itself one of the findings
        the applicability study reports.
        """
        p = run.provenance
        return (
            "[synthetic descriptor constructed by reinvent4-neomundi: de novo "
            "sampling has no prompt] "
            f"REINVENT {p.generator or 'model'} de novo sampling, "
            f"strategy={p.sample_strategy}, temperature={p.temperature}, "
            f"n={p.num_smiles_requested}"
        )

    @staticmethod
    def _measurement_version(result: Any) -> str | None:
        audit = getattr(result, "audit", None)
        version = getattr(audit, "measurement_version", None)
        if version is None and isinstance(audit, dict):
            version = audit.get("measurement_version")
        return str(version) if version is not None else None

    def _client(self) -> AbstractContextManager[_NeoMundiClientLike]:
        if self._client_factory is not None:
            return self._client_factory()
        from neomundi import NeoMundiClient  # imported lazily: tests inject a fake

        return NeoMundiClient(
            api_key=self._api_key, base_url=self._base_url, timeout=self._timeout_s
        )

    # -- reporting ----------------------------------------------------------

    def summary(self) -> str:
        total = len(self.outcomes)
        submitted = sum(1 for o in self.outcomes if o.submitted)
        molecules = sum((o.run.count if o.run else 0) for o in self.outcomes)
        return (
            f"{total} run(s) read, {molecules} molecule(s) in total, "
            f"{submitted} observation(s) submitted. One observation is one RUN, "
            f"never one molecule."
        )

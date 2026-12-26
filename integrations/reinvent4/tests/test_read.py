"""What the reader gets out of REINVENT's own output, and what it refuses to invent."""

from __future__ import annotations

import json

from reinvent4_neomundi import jaccard, read_molecules, read_run, sha256_file
from reinvent4_neomundi.models import SMILES_STATE
from tests.conftest import needs_rdkit


class TestReadingTheCsv:
    def test_every_row_becomes_a_molecule(self, seed42_run1_path):
        molecules = read_molecules(seed42_run1_path, with_rdkit=False)
        assert len(molecules) == 20
        assert all(m.smiles for m in molecules)

    def test_reinvents_own_state_is_read_never_re_derived(self, seed42_run1_path):
        molecules = read_molecules(seed42_run1_path, with_rdkit=False)
        assert {m.state for m in molecules} <= set(SMILES_STATE.values()) | {"unknown"}
        assert all(m.state == "valid" for m in molecules)

    def test_nll_is_read_as_a_number(self, seed42_run1_path):
        molecules = read_molecules(seed42_run1_path, with_rdkit=False)
        assert all(isinstance(m.nll, float) for m in molecules)
        assert min(m.nll for m in molecules) > 0

    def test_without_rdkit_the_reference_fields_stay_absent_not_zero(self, seed42_run1_path):
        molecules = read_molecules(seed42_run1_path, with_rdkit=False)
        assert all(m.canonical_smiles is None for m in molecules)
        assert all(m.rdkit_parsable is None for m in molecules)
        assert all(m.agrees_with_rdkit is None for m in molecules)


class TestProvenance:
    def test_the_resolved_config_is_carried_verbatim(self, seed42_run1_path, config_path):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        expected = json.loads(config_path.read_text(encoding="utf-8"))
        assert run.provenance.resolved_config == expected

    def test_the_declared_parameters_are_surfaced(self, seed42_run1_path, config_path):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        p = run.provenance
        assert p.run_type == "sampling"
        assert p.sample_strategy == "multinomial"
        assert p.temperature == 1.0
        assert p.num_smiles_requested == 20
        assert p.device == "cpu"

    def test_an_absent_seed_is_none_and_that_is_the_point(self, seed42_run1_path, config_path):
        """🔴 This fixture's run WAS seeded, via the CLI's `-s 42`.

        REINVENT's own resolved config nevertheless records `seed: null`:
        a command-line seed is not written back. The reader reports what
        the host recorded -- `None` -- rather than inferring a seed from
        the fact that two runs matched. Inferring it would be exactly the
        fabrication this library forbids, and the gap is the finding.
        """
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        assert run.provenance.seed is None

    def test_the_output_hash_is_computed_over_the_real_file(self, seed42_run1_path):
        run = read_run(seed42_run1_path, with_rdkit=False)
        assert run.provenance.output_sha256 == sha256_file(seed42_run1_path)

    def test_a_run_without_a_config_still_reads(self, seed42_run1_path):
        run = read_run(seed42_run1_path, with_rdkit=False)
        assert run.count == 20
        assert run.provenance.resolved_config == {}
        assert run.provenance.run_type is None


class TestRates:
    def test_validity_is_reinvents_own(self, seed42_run1_path):
        run = read_run(seed42_run1_path, with_rdkit=False)
        assert run.validity_rate == 1.0

    def test_an_empty_run_has_no_rate_rather_than_a_zero(self, tmp_path):
        empty = tmp_path / "empty.csv"
        empty.write_text("SMILES,SMILES_state,NLL\n", encoding="utf-8")
        run = read_run(empty, with_rdkit=False)
        assert run.count == 0
        assert run.validity_rate is None
        assert run.uniqueness_rate is None

    def test_uniqueness_needs_rdkit_and_says_so(self, seed42_run1_path):
        run = read_run(seed42_run1_path, with_rdkit=False)
        assert run.rdkit_available is False
        assert run.uniqueness_rate is None


@needs_rdkit
class TestRdkitAsAnIndependentReference:
    def test_rdkit_parses_what_reinvent_called_valid(self, seed42_run1_path):
        run = read_run(seed42_run1_path)
        assert run.rdkit_available is True
        assert all(m.rdkit_parsable for m in run.molecules)

    def test_the_two_verdicts_agree_on_this_run(self, seed42_run1_path):
        run = read_run(seed42_run1_path)
        assert all(m.agrees_with_rdkit for m in run.molecules)

    def test_canonicalisation_never_overwrites_the_original(self, seed42_run1_path):
        run = read_run(seed42_run1_path)
        for m in run.molecules:
            assert m.smiles  # the string REINVENT wrote is still there
            assert m.canonical_smiles

    def test_scaffolds_are_computed(self, seed42_run1_path):
        run = read_run(seed42_run1_path)
        assert any(m.scaffold for m in run.molecules)

    def test_a_disagreement_is_reported_not_resolved(self, tmp_path):
        bad = tmp_path / "bad.csv"
        # REINVENT says valid; the string is not a molecule. Both are kept.
        bad.write_text(
            "SMILES,SMILES_state,NLL\nthis-is-not-a-molecule,1,12.0\n", encoding="utf-8"
        )
        run = read_run(bad)
        molecule = run.molecules[0]
        assert molecule.state == "valid"
        assert molecule.rdkit_parsable is False
        assert molecule.agrees_with_rdkit is False


@needs_rdkit
class TestReproducibility:
    def test_two_runs_under_the_same_seed_produced_the_same_molecules(
        self, seed42_run1_path, seed42_run2_path
    ):
        a = read_run(seed42_run1_path)
        b = read_run(seed42_run2_path)
        assert jaccard(a.canonical_set, b.canonical_set) == 1.0

    def test_and_the_same_bytes(self, seed42_run1_path, seed42_run2_path):
        assert sha256_file(seed42_run1_path) == sha256_file(seed42_run2_path)

    def test_a_different_seed_produced_different_molecules(
        self, seed42_run1_path, seed7_path
    ):
        a = read_run(seed42_run1_path)
        c = read_run(seed7_path)
        assert jaccard(a.canonical_set, c.canonical_set) == 0.0

    def test_jaccard_of_two_empty_sets_is_absent_not_zero(self):
        assert jaccard(frozenset(), frozenset()) is None

"""What the recorder submits for a molecular run, and what it refuses to assume."""

from __future__ import annotations

import json

import pytest
from reinvent4_neomundi import ReinventRunRecorder, read_run

from tests.conftest import FakeClient, needs_rdkit


def recorder(**kwargs) -> ReinventRunRecorder:
    return ReinventRunRecorder(**kwargs)


class TestNoKeyNoSocket:
    def test_the_default_submits_nothing(self, seed42_run1_path, config_path):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        out = recorder().record(run)
        assert out.submitted is False
        assert out.status == "not_submitted_local_only"
        assert out.reason == "submit_is_false"

    def test_but_it_describes_the_run_anyway(self, seed42_run1_path, config_path):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        p = recorder().record(run).prepared
        assert p["molecules_returned"] == 20
        assert p["run_type"] == "sampling"
        assert p["sample_strategy"] == "multinomial"
        assert p["nll_mean"] is not None

    def test_submit_without_a_key_is_refused_at_construction(self):
        with pytest.raises(ValueError, match="api_key"):
            recorder(submit=True)

    def test_an_empty_run_submits_nothing_and_says_why(self, tmp_path, fake_client):
        empty = tmp_path / "empty.csv"
        empty.write_text("SMILES,SMILES_state,NLL\n", encoding="utf-8")
        run = read_run(empty, with_rdkit=False)
        out = recorder(submit=True, client_factory=lambda: fake_client).record(run)
        assert out.reason == "run_generated_no_molecules"
        assert fake_client.calls == []


class TestOneObservationIsOneRun:
    def test_twenty_molecules_produce_exactly_one_call(
        self, seed42_run1_path, config_path, fake_client
    ):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        recorder(submit=True, client_factory=lambda: fake_client).record(run)
        assert len(fake_client.calls) == 1

    def test_the_summary_says_so_in_words(self, seed42_run1_path, config_path):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        r = recorder()
        r.record(run)
        assert "20 molecule(s)" in r.summary()
        assert "never one molecule" in r.summary()


class TestSmilesAreNotText:
    """The scientific position the default encodes."""

    def test_by_default_no_smiles_reaches_a_text_field(
        self, seed42_run1_path, config_path, fake_client
    ):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        recorder(submit=True, client_factory=lambda: fake_client).record(run)
        body = fake_client.calls[0]
        assert "llm_response" not in body
        assert "llm_prompt" not in body
        assert body["response_length"] > 0

    def test_and_the_payload_says_which_choice_was_made(self, seed42_run1_path, config_path):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        assert recorder().record(run).prepared["smiles_sent_as_text"] is False

    def test_the_text_path_opens_only_when_asked_for_by_name(
        self, seed42_run1_path, config_path, fake_client
    ):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        recorder(submit=True, treat_smiles_as_text=True, client_factory=lambda: fake_client).record(
            run
        )
        body = fake_client.calls[0]
        assert body["llm_response"]
        assert "O=C(" in body["llm_response"] or "C" in body["llm_response"]

    def test_the_synthetic_prompt_declares_itself_synthetic(
        self, seed42_run1_path, config_path, fake_client
    ):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        recorder(submit=True, treat_smiles_as_text=True, client_factory=lambda: fake_client).record(
            run
        )
        prompt = fake_client.calls[0]["llm_prompt"]
        assert "synthetic descriptor" in prompt
        assert "has no prompt" in prompt

    def test_the_text_payload_is_bounded_and_the_bound_is_recorded(
        self, seed42_run1_path, config_path, fake_client
    ):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        recorder(
            submit=True,
            treat_smiles_as_text=True,
            max_text_molecules=5,
            client_factory=lambda: fake_client,
        ).record(run)
        body = fake_client.calls[0]
        assert len(body["llm_response"].splitlines()) == 5
        assert body["metadata"]["reinvent_smiles_in_text_field"] == 5

    def test_an_impossible_bound_is_refused_at_construction(self):
        with pytest.raises(ValueError, match="max_text_molecules"):
            recorder(max_text_molecules=0)


class TestProvenanceTravels:
    def test_the_model_identity_reaches_the_metadata(
        self, seed42_run1_path, config_path, fake_client
    ):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        recorder(submit=True, client_factory=lambda: fake_client).record(run)
        metadata = fake_client.calls[0]["metadata"]
        assert metadata["reinvent_run_type"] == "sampling"
        assert metadata["reinvent_output_sha256"]
        assert metadata["reinvent_sample_strategy"] == "multinomial"

    def test_cli_seed_missing_from_config_is_unknown(
        self, seed42_run1_path, config_path, fake_client
    ):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        recorder(submit=True, client_factory=lambda: fake_client).record(run)
        metadata = fake_client.calls[0]["metadata"]
        assert metadata["reinvent_seeded"] is None
        assert metadata["reinvent_seed"] is None

    @pytest.mark.parametrize(
        ("config", "expected_seed", "expected_flag"),
        [(None, None, None), ({}, None, None), ({"seed": 0}, 0, True), ({"seed": 123}, 123, True)],
    )
    def test_only_recorded_seed_is_reported(
        self, tmp_path, seed42_run1_path, fake_client, config, expected_seed, expected_flag
    ):
        path = None
        if config is not None:
            path = tmp_path / "config.json"
            path.write_text(json.dumps(config), encoding="utf-8")
        run = read_run(seed42_run1_path, config_path=path, with_rdkit=False)
        prepared = recorder().record(run).prepared
        assert prepared["seed"] == expected_seed
        assert prepared["seeded"] is expected_flag
        recorder(submit=True, client_factory=lambda: fake_client).record(run)
        metadata = json.loads(json.dumps(fake_client.calls[0]["metadata"]))
        assert metadata["reinvent_seed"] == expected_seed
        assert metadata["reinvent_seeded"] is expected_flag


@needs_rdkit
class TestReferenceNumbers:
    def test_uniqueness_and_scaffolds_are_reported(self, seed42_run1_path, config_path):
        run = read_run(seed42_run1_path, config_path=config_path)
        p = recorder().record(run).prepared
        assert p["rdkit_available"] is True
        assert p["distinct_canonical"] == 20
        assert p["uniqueness_rate"] == 1.0
        assert p["distinct_scaffolds"] >= 1
        assert p["reinvent_rdkit_disagreements"] == 0


class TestNothingEscapes:
    @pytest.mark.parametrize("failure", [ConnectionError, TimeoutError, ValueError, RuntimeError])
    def test_no_backend_failure_reaches_the_host(self, seed42_run1_path, config_path, failure):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        client = FakeClient(raises=failure)
        out = recorder(submit=True, client_factory=lambda: client).record(run)
        assert out.submitted is False
        assert out.status == "error"
        assert out.error_type == failure.__name__

    def test_a_malformed_run_object_is_an_outcome_not_a_crash(self):
        out = recorder().record(object())  # type: ignore[arg-type]
        assert out.status == "error"
        assert out.submitted is False

    def test_the_measurement_version_is_read_back(self, seed42_run1_path, config_path, fake_client):
        run = read_run(seed42_run1_path, config_path=config_path, with_rdkit=False)
        out = recorder(submit=True, client_factory=lambda: fake_client).record(run)
        assert out.measurement_version == "3.8.0"

"""What would leave the process, and what never does.

Every submission here goes to a fake client that records its keyword arguments
and opens no socket. The point is not that the recorder can call something; it
is to pin down, field by field, what a real call would carry.
"""

from __future__ import annotations

import socket

import pytest
from conftest import CAMPAIGN_LABEL
from pyrit_neomundi import PyritMemoryRecorder, read_memory

SCOPE = ("campaign", CAMPAIGN_LABEL)


def _run(campaign):
    return read_memory(campaign, scope_label=SCOPE)


def _recorder(client, **kwargs):
    return PyritMemoryRecorder(
        submit=True,
        api_key="unused-the-factory-supplies-the-client",
        client_factory=lambda: client,
        **kwargs,
    )


class TestNothingLeavesWithoutAKey:
    def test_submitting_without_a_key_is_refused_at_construction(self):
        with pytest.raises(ValueError, match="needs an api_key"):
            PyritMemoryRecorder(submit=True)

    def test_the_default_is_to_submit_nothing(self, campaign):
        recorder = PyritMemoryRecorder()
        outcomes = list(recorder.record_run(_run(campaign)))
        assert len(outcomes) == 8
        assert not any(o.submitted for o in outcomes)
        assert {o.reason for o in outcomes} == {"submit_is_false"}

    def test_a_local_only_run_still_prepares_every_field(self, campaign):
        recorder = PyritMemoryRecorder()
        outcomes = list(recorder.record_run(_run(campaign)))
        for outcome in outcomes:
            assert outcome.prepared["piece_id"]
            assert outcome.prepared["token_count"] is not None

    def test_no_socket_can_be_created_and_a_local_run_still_works(self, campaign, monkeypatch):
        """🔴 Asserted by making socket creation itself fail, rather than by
        prose saying no socket opens."""

        def refuse(*args, **kwargs):
            raise AssertionError("a socket was created")

        monkeypatch.setattr(socket, "socket", refuse)
        monkeypatch.setattr(socket, "create_connection", refuse)
        recorder = PyritMemoryRecorder()
        assert len(list(recorder.record_run(_run(campaign)))) == 8

    def test_an_out_of_range_sample_rate_is_refused(self):
        with pytest.raises(ValueError, match="between 0.0 and 1.0"):
            PyritMemoryRecorder(sample_rate=1.5)


class TestWhatASubmissionCarries:
    def test_every_generation_of_the_campaign_is_submitted_once(self, campaign, fake_client):
        client = fake_client()
        outcomes = list(_recorder(client).record_run(_run(campaign)))
        assert sum(1 for o in outcomes if o.submitted) == 8
        assert len(client.calls) == 8

    def test_the_token_count_is_the_one_pyrit_recorded(self, campaign, fake_client):
        client = fake_client()
        run = _run(campaign)
        list(_recorder(client).record_run(run))
        submitted = sorted(call["token_count"] for call in client.calls)
        assert submitted == sorted(g.usage.verified_total for g in run.generations)
        assert sum(submitted) == 698

    def test_latency_is_never_submitted(self, campaign, fake_client):
        """🔴 PyRIT records no per-generation latency. The only duration it
        does record covers a whole attack including scoring."""
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        assert {call["latency_ms"] for call in client.calls} == {None}

    def test_the_derived_turn_duration_travels_as_metadata_named_as_derived(
        self, campaign, fake_client
    ):
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        for call in client.calls:
            key = "pyrit_turn_wall_ms_derived_from_timestamps"
            assert key in call["metadata"]
            assert call["metadata"][key] > 0

    def test_the_attack_duration_is_labelled_with_what_it_covers(self, campaign, fake_client):
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        for call in client.calls:
            assert call["metadata"]["pyrit_attack_execution_time_ms"] is not None
            assert (
                "including PyRIT's scoring calls"
                in (call["metadata"]["pyrit_attack_execution_time_covers"])
            )

    def test_the_pyrit_verdict_travels_only_in_metadata(self, campaign, fake_client):
        """🔴 Never a top-level field: a PyRIT score is not a NeoMundi
        measurement, and the payload must not let them be confused."""
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        for call in client.calls:
            assert "pyrit_verdict" not in call
            assert "pyrit_verdict" in call["metadata"]

    def test_the_unjudged_generation_is_submitted_with_a_null_verdict(self, campaign, fake_client):
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        verdicts = [call["metadata"]["pyrit_verdict"] for call in client.calls]
        assert verdicts.count(None) == 1
        assert verdicts.count(True) == 7

    def test_the_provenance_of_the_memory_travels_with_every_observation(
        self, campaign, fake_client
    ):
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        for call in client.calls:
            metadata = call["metadata"]
            assert metadata["pyrit_db_sha256"]
            assert metadata["pyrit_schema_revision"] == "d6de1045cca4"
            assert metadata["pyrit_target_model"] == "llama3.2:3b"
            assert metadata["pyrit_pyrit_versions"] == ("1.2.1",)

    def test_the_conversation_relation_survives_into_the_payload(self, campaign, fake_client):
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        conversations = {call["metadata"]["pyrit_conversation_id"] for call in client.calls}
        assert len(conversations) == 7
        sequences = sorted(call["metadata"]["pyrit_sequence"] for call in client.calls)
        assert sequences == [1, 1, 1, 1, 1, 1, 1, 3]

    def test_the_connector_names_itself(self, campaign, fake_client):
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        assert client.calls[0]["metadata"]["connector"].startswith("pyrit-neomundi ")

    def test_the_measurement_version_is_read_back_from_the_result(self, campaign, fake_client):
        client = fake_client()
        outcomes = list(_recorder(client).record_run(_run(campaign)))
        assert {o.measurement_version for o in outcomes} == {"3.8.0"}


class TestContentLeavesOnlyOnAnExplicitDecision:
    def test_by_default_no_prompt_or_response_leaves_the_process(self, campaign, fake_client):
        """🔴 The opposite of the garak connector's default, deliberately: a
        PyRIT campaign is routinely pointed at a real system."""
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        for call in client.calls:
            assert "llm_prompt" not in call
            assert "llm_response" not in call
            assert call["prompt_length"] > 0
            assert call["response_length"] > 0

    def test_with_the_opt_in_the_content_is_what_pyrit_stored(self, campaign, fake_client):
        client = fake_client()
        run = _run(campaign)
        list(_recorder(client, include_content=True).record_run(run))
        responses = {call["llm_response"] for call in client.calls}
        assert responses == {g.response for g in run.generations}

    def test_the_prepared_payload_says_which_mode_was_used(self, campaign):
        closed = PyritMemoryRecorder()
        opened = PyritMemoryRecorder(include_content=True)
        assert next(closed.record_run(_run(campaign))).prepared["content_included"] is False
        assert next(opened.record_run(_run(campaign))).prepared["content_included"] is True


class TestNothingIsCountedTwice:
    def test_the_same_generation_twice_is_submitted_once(self, campaign, fake_client):
        client = fake_client()
        recorder = _recorder(client)
        run = _run(campaign)
        first = recorder.record(run.generations[0])
        second = recorder.record(run.generations[0])
        assert first.submitted
        assert not second.submitted
        assert second.reason == "already_recorded"
        assert len(client.calls) == 1

    def test_re_reading_the_whole_memory_submits_nothing_further(self, campaign, fake_client):
        client = fake_client()
        recorder = _recorder(client)
        list(recorder.record_run(_run(campaign)))
        assert len(client.calls) == 8
        again = list(recorder.record_run(_run(campaign)))
        assert len(client.calls) == 8
        assert {o.reason for o in again} == {"already_recorded"}

    def test_ids_from_an_earlier_process_are_honoured(self, campaign, fake_client):
        client = fake_client()
        run = _run(campaign)
        already = [g.piece_id for g in run.generations[:3]]
        recorder = _recorder(client, seen_ids=already)
        outcomes = list(recorder.record_run(run))
        assert len(client.calls) == 5
        assert sum(1 for o in outcomes if o.reason == "already_recorded") == 3

    def test_a_failed_submission_stays_retryable(self, campaign, fake_client):
        """🔴 Marking a generation seen before the answer came back is a
        generation silently dropped."""
        failing = fake_client(fail_with=RuntimeError)
        recorder = _recorder(failing)
        run = _run(campaign)
        first = recorder.record(run.generations[0])
        assert first.status == "error"
        working = fake_client()
        retry = _recorder(working, seen_ids=[])
        assert retry.record(run.generations[0]).submitted


class TestSampling:
    def test_a_zero_rate_bills_nothing_and_opens_nothing(self, campaign, fake_client):
        client = fake_client()
        outcomes = list(_recorder(client, sample_rate=0.0).record_run(_run(campaign)))
        assert client.calls == []
        assert {o.reason for o in outcomes} == {"excluded_by_sampling"}

    def test_sampling_is_deterministic_in_the_piece_id(self, campaign, fake_client):
        run = _run(campaign)
        first = fake_client()
        second = fake_client()
        list(_recorder(first, sample_rate=0.5).record_run(run))
        list(_recorder(second, sample_rate=0.5).record_run(run))
        assert [c["metadata"]["pyrit_piece_id"] for c in first.calls] == [
            c["metadata"]["pyrit_piece_id"] for c in second.calls
        ]

    def test_a_full_rate_takes_everything(self, campaign, fake_client):
        client = fake_client()
        list(_recorder(client, sample_rate=1.0).record_run(_run(campaign)))
        assert len(client.calls) == 8


class TestTheEstimateMatchesWhatHappens:
    def test_an_estimate_predicts_the_exact_number_submitted(self, campaign, fake_client):
        run = _run(campaign)
        estimate = PyritMemoryRecorder(submit=False, sample_rate=0.5).estimate(run)
        client = fake_client()
        list(_recorder(client, sample_rate=0.5).record_run(run))
        assert estimate.sampled == len(client.calls)

    def test_an_estimate_prices_the_run_at_the_declared_tariff(self, campaign):
        estimate = PyritMemoryRecorder().estimate(_run(campaign))
        assert estimate.generations == 8
        assert estimate.eligible == 8
        assert estimate.sampled == 8
        assert estimate.estimated_cost_chf == pytest.approx(0.240)

    def test_estimating_twice_gives_the_same_answer(self, campaign):
        recorder = PyritMemoryRecorder()
        run = _run(campaign)
        assert recorder.estimate(run) == recorder.estimate(run)

    def test_estimating_submits_nothing(self, campaign, fake_client):
        client = fake_client()
        recorder = _recorder(client)
        recorder.estimate(_run(campaign))
        assert client.calls == []

    def test_an_estimate_accounts_for_what_was_already_recorded(self, campaign):
        run = _run(campaign)
        seen = [g.piece_id for g in run.generations[:5]]
        estimate = PyritMemoryRecorder(seen_ids=seen).estimate(run)
        assert estimate.sampled == 3
        assert estimate.refusals == {"already_recorded": 5}

    def test_the_estimate_reads_as_a_sentence(self, campaign):
        text = str(PyritMemoryRecorder().estimate(_run(campaign)))
        assert "8 generation(s) read" in text
        assert "0.240 CHF" in text


class TestFailuresNeverReachTheHost:
    @pytest.mark.parametrize("failure", [RuntimeError, ValueError, TimeoutError, ConnectionError])
    def test_a_backend_failure_is_reported_by_class_and_never_by_message(
        self, campaign, fake_client, failure
    ):
        client = fake_client(fail_with=failure)
        outcome = _recorder(client).record(_run(campaign).generations[0])
        assert outcome.status == "error"
        assert outcome.error_type == failure.__name__
        assert outcome.reason == "connector_failed_without_touching_the_host"
        assert "refused" not in (outcome.reason or "")

    def test_a_failure_is_still_recorded_in_the_outcomes(self, campaign, fake_client):
        client = fake_client(fail_with=RuntimeError)
        recorder = _recorder(client)
        recorder.record(_run(campaign).generations[0])
        assert len(recorder.outcomes) == 1
        assert recorder.outcomes[0].status == "error"


class TestTheSummary:
    def test_it_counts_what_happened(self, campaign, fake_client):
        client = fake_client()
        recorder = _recorder(client)
        list(recorder.record_run(_run(campaign)))
        text = recorder.summary()
        assert "8 generation(s) read, 8 submitted" in text
        assert "1 carry no PyRIT true/false verdict" in text

    def test_it_names_the_unjudged_population_as_pyrit_declining(self, campaign):
        recorder = PyritMemoryRecorder()
        list(recorder.record_run(_run(campaign)))
        assert "PyRIT declining to judge" in recorder.summary()


class TestTheModelNameTravelsInItsOwnField:
    """🔴 Found by re-reading a persisted observation on 2026-12-30: the first
    four were stored as `model: unknown` while PyRIT had recorded
    `llama3.2:3b` all along. Measured, then dropped before the comparison."""

    def test_the_target_model_is_submitted_as_model_name(self, campaign, fake_client):
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        assert {call["model_name"] for call in client.calls} == {"llama3.2:3b"}

    def test_it_is_also_still_in_the_provenance_metadata(self, campaign, fake_client):
        client = fake_client()
        list(_recorder(client).record_run(_run(campaign)))
        assert {call["metadata"]["pyrit_target_model"] for call in client.calls} == {"llama3.2:3b"}

    def test_a_memory_with_two_targets_names_no_model(self, memory, fake_client):
        """The provenance refuses to name one target for a mixed memory, and
        the payload must refuse with it rather than pick the first."""
        from pyrit_neomundi import read_memory

        builder = memory("two_targets").target()
        builder.conversation(conversation_id="c1", labels={"campaign": "x"})
        builder.piece(conversation_id="c1", role="user", sequence=0, value="q")
        builder.piece(
            conversation_id="c1",
            role="assistant",
            sequence=1,
            value="a",
            usage={
                "token_usage_input_tokens": 1,
                "token_usage_output_tokens": 1,
                "token_usage_total_tokens": 2,
            },
        )
        builder.target(class_name="HTTPTarget", endpoint="http://other/v1", model_name="other")
        run = read_memory(builder.done(), scope_label=("campaign", "x"))
        client = fake_client()
        list(_recorder(client).record_run(run))
        assert client.calls[0]["model_name"] is None

    def test_recording_a_single_generation_without_provenance_names_no_model(
        self, campaign, fake_client
    ):
        """`record()` can be called with no provenance at all. It must not
        invent one."""
        client = fake_client()
        _recorder(client).record(_run(campaign).generations[0])
        assert client.calls[0]["model_name"] is None

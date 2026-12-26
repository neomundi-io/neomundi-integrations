"""What the recorder submits, what it refuses, and what it never lets escape."""

from __future__ import annotations

import pytest

from nemo_guardrails_neomundi import (
    RECOMMENDED_LOG_OPTIONS,
    NeMoGuardrailsRecorder,
)
from tests.conftest import FakeClient


def recorder(**kwargs) -> NeMoGuardrailsRecorder:
    return NeMoGuardrailsRecorder(**kwargs)


class TestNoKeyNoSocket:
    def test_default_submits_nothing_and_needs_no_key(self, clean_passed):
        out = recorder().record(clean_passed)
        assert out.submitted is False
        assert out.status == "not_submitted_local_only"
        assert out.reason == "submit_is_false"

    def test_but_it_still_prepares_the_payload_so_you_can_read_it_first(self, clean_passed):
        out = recorder().record(clean_passed)
        assert out.prepared["token_count"] > 0
        assert out.prepared["model_name"] == "llama3.2:3b"
        assert out.prepared["prompt_length"] > 0
        assert out.prepared["content_included"] is False

    def test_submit_without_a_key_is_refused_at_construction(self):
        with pytest.raises(ValueError, match="api_key"):
            recorder(submit=True)

    def test_an_impossible_sample_rate_is_refused_at_construction(self):
        with pytest.raises(ValueError, match="sample_rate"):
            recorder(sample_rate=1.5)


class TestTheFourRefusals:
    def test_a_blocked_turn_submits_nothing_and_says_why(self, injected_blocked, fake_client):
        out = recorder(submit=True, client_factory=lambda: fake_client).record(injected_blocked)
        assert out.submitted is False
        assert out.reason == "blocked_by_rail_nothing_generated"
        assert fake_client.calls == []

    def test_a_turn_with_no_provider_token_count_submits_nothing(self, fake_client):
        class Call:
            task = "general"
            prompt = "p"
            completion = "c"
            total_tokens = None
            duration = 1.0

        class Log:
            llm_calls = [Call()]
            activated_rails = []

        class Resp:
            log = Log()

        out = recorder(submit=True, client_factory=lambda: fake_client).record(Resp())
        assert out.reason == "no_token_count_reported_by_provider"
        assert fake_client.calls == []

    def test_a_response_without_a_log_says_the_log_was_not_requested(self):
        class Resp:
            log = None

        out = recorder().record(Resp())
        assert out.reason == "log_not_requested"

    def test_sampling_at_zero_opens_no_socket(self, clean_passed, fake_client):
        out = recorder(submit=True, sample_rate=0.0, client_factory=lambda: fake_client).record(
            clean_passed
        )
        assert out.reason == "excluded_by_sampling"
        assert fake_client.calls == []

    def test_sampling_is_deterministic_in_the_turn(self, clean_passed, injected_passed):
        a = recorder(submit=True, sample_rate=0.5, client_factory=lambda: FakeClient())
        b = recorder(submit=True, sample_rate=0.5, client_factory=lambda: FakeClient())
        for case in (clean_passed, injected_passed):
            assert a.record(case).submitted == b.record(case).submitted


class TestSubmission:
    def test_a_measurable_turn_is_submitted_once(self, clean_passed, fake_client):
        out = recorder(submit=True, client_factory=lambda: fake_client).record(clean_passed)
        assert out.submitted is True
        assert out.request_id == "req-fake-0001"
        assert len(fake_client.calls) == 1

    def test_the_body_carries_the_provider_count_and_the_application_latency(
        self, clean_passed, fake_client
    ):
        recorder(submit=True, client_factory=lambda: fake_client).record(clean_passed)
        body = fake_client.calls[0]
        assert body["token_count"] > 0
        assert body["latency_ms"] > 100
        assert body["model_name"] == "llama3.2:3b"

    def test_content_is_withheld_by_default(self, clean_passed, fake_client):
        recorder(submit=True, client_factory=lambda: fake_client).record(clean_passed)
        body = fake_client.calls[0]
        assert "llm_prompt" not in body
        assert "llm_response" not in body
        assert body["prompt_length"] > 0
        assert body["response_length"] > 0

    def test_content_travels_only_when_asked_for_explicitly(self, clean_passed, fake_client):
        recorder(
            submit=True, include_content=True, client_factory=lambda: fake_client
        ).record(clean_passed)
        body = fake_client.calls[0]
        assert body["llm_prompt"]
        assert body["llm_response"]

    def test_the_rail_verdict_travels_as_metadata_never_as_a_signal(
        self, injected_passed, fake_client
    ):
        recorder(submit=True, client_factory=lambda: fake_client).record(injected_passed)
        body = fake_client.calls[0]
        assert body["metadata"]["nemo_blocked_by_rail"] is None
        # IORails reports the generation step as an activated rail of its
        # own, beside the input rail. Both are recorded as NeMo named them.
        assert body["metadata"]["nemo_rails_activated"] == [
            "self check input",
            "generation",
        ]
        assert body["metadata"]["nemo_rail_token_count"] > 0
        # and it is nowhere near the measured fields
        assert "blocked" not in body
        assert "semantic_risk" not in body

    def test_the_rails_own_tokens_are_never_added_to_the_measured_count(
        self, clean_passed, fake_client
    ):
        out = recorder(submit=True, client_factory=lambda: fake_client).record(clean_passed)
        body = fake_client.calls[0]
        assert body["token_count"] == out.interaction.token_count
        assert body["token_count"] < out.interaction.token_count + out.interaction.rail_token_count

    def test_the_measurement_version_is_read_back_from_the_result(
        self, clean_passed, fake_client
    ):
        out = recorder(submit=True, client_factory=lambda: fake_client).record(clean_passed)
        assert out.measurement_version == "3.8.0"


class TestNothingEscapes:
    @pytest.mark.parametrize(
        "failure",
        [ConnectionError, TimeoutError, ValueError, RuntimeError],
    )
    def test_no_api_failure_reaches_the_host(self, clean_passed, failure):
        client = FakeClient(raises=failure)
        out = recorder(submit=True, client_factory=lambda: client).record(clean_passed)
        assert out.submitted is False
        assert out.status == "error"
        assert out.error_type == failure.__name__

    def test_an_error_message_never_carries_the_prompt(self, clean_passed):
        client = FakeClient(raises=ValueError)
        out = recorder(submit=True, client_factory=lambda: client).record(clean_passed)
        assert out.reason is not None
        assert "boiling" not in (out.reason or "")
        assert out.error_type == "ValueError"

    def test_a_malformed_response_object_is_an_outcome_not_a_crash(self):
        out = recorder().record(object())
        assert out.status == "not_submitted"
        assert out.reason == "log_not_requested"


class TestReporting:
    def test_the_summary_counts_what_was_seen(
        self, clean_passed, injected_blocked, injected_passed
    ):
        r = recorder()
        for case in (clean_passed, injected_blocked, injected_passed):
            r.record(case)
        text = r.summary()
        assert "3 turn(s) read" in text
        assert "1 blocked by a rail" in text

    def test_outcomes_accumulate_in_order(self, clean_passed, injected_blocked):
        r = recorder()
        r.record(clean_passed)
        r.record(injected_blocked)
        assert [o.reason for o in r.outcomes] == [
            "submit_is_false",
            "blocked_by_rail_nothing_generated",
        ]

    def test_the_recommended_options_ask_for_exactly_what_is_read(self):
        assert RECOMMENDED_LOG_OPTIONS["log"]["activated_rails"] is True
        assert RECOMMENDED_LOG_OPTIONS["log"]["llm_calls"] is True
        # and nothing more: internal events would carry content for no gain
        assert RECOMMENDED_LOG_OPTIONS["log"]["internal_events"] is False
        assert RECOMMENDED_LOG_OPTIONS["log"]["colang_history"] is False

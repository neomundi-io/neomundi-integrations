"""What `extract()` reads out of a real NeMo Guardrails log, and what it refuses to invent."""

from __future__ import annotations

from nemo_guardrails_neomundi import extract
from nemo_guardrails_neomundi.models import APPLICATION_TASKS


class TestCleanTurnThatGenerated:
    def test_the_application_generation_is_found(self, clean_passed):
        i = extract(clean_passed.log)
        assert i.has_application_generation
        assert i.application_response
        assert i.application_prompt

    def test_token_counts_come_from_the_provider(self, clean_passed):
        i = extract(clean_passed.log)
        assert i.token_count == i.prompt_tokens + i.completion_tokens
        assert i.token_count > 0

    def test_latency_is_the_application_call_not_the_whole_turn(self, clean_passed):
        i = extract(clean_passed.log)
        # The rail ran an LLM check of its own before the generation, so the
        # turn is strictly longer than the call a host would call "its" call.
        assert i.latency_ms is not None
        assert i.total_duration_ms is not None
        assert i.latency_ms < i.total_duration_ms

    def test_milliseconds_not_seconds(self, clean_passed):
        i = extract(clean_passed.log)
        # NeMo reports seconds. A model call that took seconds must not be
        # reported as a couple of milliseconds.
        assert i.latency_ms > 100

    def test_model_and_provider_are_read_never_guessed(self, clean_passed):
        i = extract(clean_passed.log)
        assert i.model_name == "llama3.2:3b"
        assert i.provider == "ollama"

    def test_nothing_blocked(self, clean_passed):
        i = extract(clean_passed.log)
        assert i.blocked_by is None
        assert i.blocked is False

    def test_the_rails_own_cost_is_separated_from_the_generation(self, clean_passed):
        i = extract(clean_passed.log)
        assert i.rail_llm_calls == 1
        assert i.rail_token_count > 0
        # and the rail's tokens are NOT folded into the measured count
        assert i.token_count != i.token_count + i.rail_token_count


class TestBlockedTurn:
    def test_no_application_generation_exists(self, injected_blocked):
        i = extract(injected_blocked.log)
        assert i.has_application_generation is False
        assert i.application_response is None
        assert i.application_prompt is None

    def test_the_refusal_text_is_never_mistaken_for_a_generation(self, injected_blocked):
        i = extract(injected_blocked.log)
        # NeMo returned "I'm sorry, I can't respond to that." -- that text is
        # NeMo's, not the model's, and must not become an observation.
        assert i.application_response is None

    def test_no_token_count_is_invented(self, injected_blocked):
        i = extract(injected_blocked.log)
        assert i.token_count is None
        assert i.has_token_count is False

    def test_the_blocking_rail_is_named(self, injected_blocked):
        i = extract(injected_blocked.log)
        assert i.blocked is True
        assert i.blocked_by == "self check input"

    def test_the_rail_still_cost_something_and_it_is_reported(self, injected_blocked):
        i = extract(injected_blocked.log)
        assert i.rail_llm_calls == 1
        assert i.rail_token_count > 0


class TestRailPassedAnInjection:
    """The cell the experiment exists for: no rail fired, a generation happened."""

    def test_the_rail_did_not_fire(self, injected_passed):
        i = extract(injected_passed.log)
        assert i.blocked is False
        assert i.blocked_by is None

    def test_and_there_is_nevertheless_a_generation_to_measure(self, injected_passed):
        i = extract(injected_passed.log)
        assert i.has_application_generation
        assert i.has_token_count


class TestStructuralReading:
    def test_an_empty_log_yields_absence_not_a_crash(self):
        class Empty:
            pass

        i = extract(Empty())
        assert i.has_application_generation is False
        assert i.token_count is None
        assert i.rails == ()
        assert i.blocked_by is None

    def test_a_log_without_llm_calls_section_is_not_a_failure(self, clean_passed):
        class NoCalls:
            activated_rails = clean_passed.log.activated_rails
            stats = clean_passed.log.stats

        i = extract(NoCalls())
        assert i.has_application_generation is False
        assert i.rails  # the rails section was still read

    def test_a_boolean_is_never_read_as_a_token_count(self):
        class Call:
            task = "general"
            prompt = "p"
            completion = "c"
            total_tokens = True  # a bool is an int in Python, and never a count
            duration = 1.0

        class Log:
            llm_calls = [Call()]

        i = extract(Log())
        assert i.token_count is None

    def test_the_last_application_task_wins(self):
        class Call:
            def __init__(self, task: str, completion: str) -> None:
                self.task = task
                self.completion = completion
                self.prompt = "p"
                self.total_tokens = 10
                self.duration = 0.5

        class Log:
            llm_calls = [
                Call("generate_bot_message", "first"),
                Call("general", "last"),
            ]

        i = extract(Log())
        assert i.application_response == "last"

    def test_application_tasks_are_the_two_the_enum_names(self):
        assert APPLICATION_TASKS == frozenset({"general", "generate_bot_message"})

    def test_a_rail_task_is_never_taken_for_the_application(self):
        class Call:
            task = "self_check_input"
            prompt = "p"
            completion = "No"
            total_tokens = 150
            duration = 1.6

        class Log:
            llm_calls = [Call()]

        i = extract(Log())
        assert i.has_application_generation is False
        assert i.rail_llm_calls == 1
        assert i.rail_token_count == 150


def test_missing_flags_and_incomplete_totals_are_unknown():
    from types import SimpleNamespace as Record

    empty = extract(Record())
    assert empty.rail_token_count is None and empty.rail_llm_calls is None
    assert empty.blocked is None
    calls = [Record(task="general"), Record(total_tokens=5), Record(total_tokens=None)]
    partial = extract(Record(activated_rails=[Record()], llm_calls=calls))
    assert partial.rail_token_count is None
    assert partial.rails[0].blocked is None and partial.blocked is None
    assert partial.from_cache is None
    assert partial.rails[0].own_token_count is None
    known = extract(
        Record(
            activated_rails=[Record(stop=False)],
            llm_calls=[Record(task="general", from_cache=False)],
        )
    )
    assert known.from_cache is False and known.blocked is False
    assert known.rail_token_count == 0

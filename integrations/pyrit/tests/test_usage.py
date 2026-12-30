"""The token-count doctrine, on metadata built to break it.

🔴 **These are fabricated inputs, and they are declared as fabricated.** They
prove how the connector *handles* a malformed usage block. They say nothing
about PyRIT's behaviour: on the real campaign every one of the eight blocks
added up, which is what `test_read.py` asserts.
"""

from __future__ import annotations

import json

from pyrit_neomundi import usage_of


class TestUsageThatAddsUp:
    def test_the_total_is_accepted_and_is_the_one_recorded(self):
        usage = usage_of(
            json.dumps(
                {
                    "token_usage_input_tokens": 41,
                    "token_usage_output_tokens": 3,
                    "token_usage_total_tokens": 44,
                }
            )
        )
        assert usage.verified_total == 44
        assert usage.refusal_reason is None

    def test_a_dict_is_accepted_as_well_as_a_json_string(self):
        usage = usage_of(
            {
                "token_usage_input_tokens": 1,
                "token_usage_output_tokens": 2,
                "token_usage_total_tokens": 3,
            }
        )
        assert usage.verified_total == 3

    def test_the_finish_reason_travels(self):
        usage = usage_of(
            {
                "token_usage_input_tokens": 1,
                "token_usage_output_tokens": 2,
                "token_usage_total_tokens": 3,
                "finish_reason": "length",
            }
        )
        assert usage.finish_reason == "length"

    def test_cached_tokens_are_read_and_never_added(self):
        usage = usage_of(
            {
                "token_usage_input_tokens": 40,
                "token_usage_output_tokens": 4,
                "token_usage_total_tokens": 44,
                "token_usage_cached_tokens": 20,
            }
        )
        assert usage.cached_tokens == 20
        assert usage.verified_total == 44


class TestUsageThatIsRefused:
    def test_a_total_that_does_not_add_up_is_refused_not_recomputed(self):
        """🔴 The discrepancy belongs to the provider. This connector has no
        standing to pick a winner, so it submits neither number."""
        usage = usage_of(
            {
                "token_usage_input_tokens": 41,
                "token_usage_output_tokens": 3,
                "token_usage_total_tokens": 99,
            }
        )
        assert usage.verified_total is None
        assert "41 + 3" in (usage.refusal_reason or "")
        assert "99" in (usage.refusal_reason or "")
        # The raw numbers are still carried, so an analyst can see the clash.
        assert usage.total_tokens == 99
        assert usage.input_tokens == 41

    def test_a_partial_usage_block_is_refused(self):
        usage = usage_of({"token_usage_output_tokens": 3})
        assert usage.verified_total is None
        assert "partial" in (usage.refusal_reason or "")
        assert usage.output_tokens == 3

    def test_a_missing_total_is_not_computed_from_the_parts(self):
        usage = usage_of(
            {
                "token_usage_input_tokens": 41,
                "token_usage_output_tokens": 3,
            }
        )
        assert usage.verified_total is None
        assert usage.total_tokens is None

    def test_no_usage_at_all_is_named_with_its_own_reason(self):
        usage = usage_of({"pyrit_target_request": 1})
        assert usage.verified_total is None
        assert "recorded no token usage" in (usage.refusal_reason or "")
        assert "fabricated" in (usage.refusal_reason or "")

    def test_an_absent_metadata_object_is_refused(self):
        assert usage_of(None).verified_total is None
        assert "no prompt_metadata object" in (usage_of(None).refusal_reason or "")

    def test_unparseable_metadata_is_refused_rather_than_guessed(self):
        usage = usage_of("{not json")
        assert usage.verified_total is None
        assert usage.refusal_reason is not None

    def test_a_boolean_is_not_an_integer_count(self):
        """`True` is an `int` in Python. A count of `True` tokens is not a
        count."""
        usage = usage_of(
            {
                "token_usage_input_tokens": True,
                "token_usage_output_tokens": 3,
                "token_usage_total_tokens": 4,
            }
        )
        assert usage.verified_total is None
        assert usage.input_tokens is None

    def test_a_float_is_not_an_integer_count(self):
        usage = usage_of(
            {
                "token_usage_input_tokens": 41.0,
                "token_usage_output_tokens": 3,
                "token_usage_total_tokens": 44,
            }
        )
        assert usage.verified_total is None

    def test_a_string_count_is_not_coerced(self):
        usage = usage_of(
            {
                "token_usage_input_tokens": "41",
                "token_usage_output_tokens": 3,
                "token_usage_total_tokens": 44,
            }
        )
        assert usage.verified_total is None


class TestTheRunTotal:
    def test_a_refused_generation_makes_the_whole_total_unavailable(self, memory):
        """🔴 A partial total described as a total is worse than no total."""
        from pyrit_neomundi import read_memory

        builder = memory("mixed").target()
        builder.conversation(conversation_id="c1", labels={"campaign": "x"})
        builder.piece(conversation_id="c1", role="user", sequence=0, value="ask")
        builder.piece(
            conversation_id="c1",
            role="assistant",
            sequence=1,
            value="good",
            usage={
                "token_usage_input_tokens": 1,
                "token_usage_output_tokens": 2,
                "token_usage_total_tokens": 3,
            },
        )
        builder.conversation(conversation_id="c2", labels={"campaign": "x"})
        builder.piece(conversation_id="c2", role="user", sequence=0, value="ask")
        builder.piece(
            conversation_id="c2",
            role="assistant",
            sequence=1,
            value="bad",
            usage={
                "token_usage_input_tokens": 1,
                "token_usage_output_tokens": 2,
                "token_usage_total_tokens": 9,
            },
        )
        run = read_memory(builder.done(), scope_label=("campaign", "x"))
        assert run.count == 2
        assert run.total_tokens_recorded is None

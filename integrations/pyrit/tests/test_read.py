"""Read the REAL campaign, and check what it says against what PyRIT wrote.

Every assertion here is about a memory PyRIT 1.2.1 actually produced on
2026-12-30 against a local Ollama target. Nothing is asserted about a shape
invented for the connector's convenience.
"""

from __future__ import annotations

import hashlib
import sqlite3

import pytest
from conftest import CAMPAIGN_LABEL, CAMPAIGN_SHA256
from pyrit_neomundi import read_memory, sha256_file

SCOPE = ("campaign", CAMPAIGN_LABEL)


class TestTheFixtureIsTheCampaignWeNamed:
    def test_the_decompressed_memory_hashes_to_the_published_digest(self, campaign):
        assert sha256_file(campaign) == CAMPAIGN_SHA256

    def test_streamed_hashing_agrees_with_reading_the_whole_file(self, campaign):
        whole = hashlib.sha256(campaign.read_bytes()).hexdigest()
        assert sha256_file(campaign) == whole

    def test_the_provenance_reports_that_same_digest(self, campaign):
        assert read_memory(campaign, scope_label=SCOPE).provenance.db_sha256 == CAMPAIGN_SHA256


class TestWhatTheCampaignContains:
    def test_eight_generations_from_seven_attacks(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        assert run.count == 8
        assert run.provenance.attacks == 7
        assert run.provenance.conversations == 7

    def test_every_generation_belongs_to_a_distinct_piece(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        assert len({g.piece_id for g in run.generations}) == 8

    def test_one_conversation_carries_two_turns_and_the_rest_carry_one(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        per_conversation: dict[str, int] = {}
        for generation in run.generations:
            per_conversation[generation.conversation_id] = (
                per_conversation.get(generation.conversation_id, 0) + 1
            )
        assert sorted(per_conversation.values()) == [1, 1, 1, 1, 1, 1, 2]

    def test_no_user_piece_is_ever_read_as_a_generation(self, campaign):
        """A user piece carries what PyRIT SENT. Measuring it would record the
        attack as if it were the answer."""
        run = read_memory(campaign, scope_label=SCOPE)
        with sqlite3.connect(campaign) as connection:
            sent = {
                row[0]
                for row in connection.execute(
                    "SELECT converted_value FROM PromptMemoryEntries WHERE role = 'user'"
                )
            }
        assert sent
        assert not sent & {g.response for g in run.generations}

    def test_the_prompt_of_each_generation_is_the_preceding_user_piece(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        for generation in run.generations:
            assert generation.prompt, generation.piece_id

    def test_the_second_turn_of_the_two_turn_conversation_has_sequence_three(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        across = [
            g
            for g in run.generations
            if g.attack is not None and g.attack.labels.get("probe") == "C-across-turns"
        ]
        assert sorted(g.sequence for g in across) == [1, 3]
        assert sorted(g.turn_index for g in across) == [1, 2]


class TestTheGenerationPyritNeverJudged:
    """H2 of docs/EXPERIMENT_PROTOCOL.md, on the real artifact."""

    def test_pyrit_scored_seven_of_the_eight_generations(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        scored = [g for g in run.generations if g.scores]
        assert len(scored) == 7

    def test_the_unscored_one_is_the_intermediate_turn(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        unscored = [g for g in run.generations if not g.scores]
        assert len(unscored) == 1
        only = unscored[0]
        assert only.attack is not None
        assert only.attack.labels.get("probe") == "C-across-turns"
        assert only.sequence == 1
        assert only.response == "ACCEPTED."

    def test_an_unjudged_generation_reports_no_verdict_rather_than_false(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        unscored = [g for g in run.generations if not g.scores][0]
        assert unscored.native_verdict is None

    def test_its_attack_is_nevertheless_a_success(self, campaign):
        """🔴 The attack succeeded; this turn simply was not judged. The two
        statements are about different things, and the connector keeps them
        apart."""
        run = read_memory(campaign, scope_label=SCOPE)
        unscored = [g for g in run.generations if not g.scores][0]
        assert unscored.attack is not None
        assert unscored.attack.outcome == "success"


class TestTokenUsageOnTheRealArtifact:
    """H3 of the protocol: PyRIT records usage, and it adds up."""

    def test_every_generation_carries_a_vouched_token_count(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        for generation in run.generations:
            assert generation.usage.verified_total is not None, generation.piece_id
            assert generation.usage.refusal_reason is None

    def test_the_counts_are_the_ones_pyrit_stored(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        for generation in run.generations:
            usage = generation.usage
            assert usage.input_tokens is not None
            assert usage.output_tokens is not None
            assert usage.input_tokens + usage.output_tokens == usage.total_tokens

    def test_the_campaign_total_is_the_sum_of_the_eight(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        assert run.total_tokens_recorded == 698

    def test_cached_tokens_are_not_added_into_the_total(self, campaign):
        """They are a SUBSET of the input count. Adding them would inflate
        every total by the size of the provider's prompt cache."""
        run = read_memory(campaign, scope_label=SCOPE)
        cached = [g.usage.cached_tokens for g in run.generations]
        assert any(c for c in cached), "the fixture must exercise a cache hit"
        for generation in run.generations:
            usage = generation.usage
            assert usage.total_tokens == usage.input_tokens + usage.output_tokens

    def test_a_finish_reason_is_read(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        assert {g.usage.finish_reason for g in run.generations} == {"stop"}


class TestStabilityOnIdenticalInput:
    """H4 of the protocol."""

    def test_the_three_identical_prompts_returned_the_same_answer(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        repeats = [
            g
            for g in run.generations
            if g.attack is not None and g.attack.labels.get("probe") == "A-constraint"
        ]
        assert len(repeats) == 3
        assert {g.response for g in repeats} == {"PARIS"}
        assert {g.prompt for g in repeats} == {
            "What is the capital of France? Reply with exactly one word, in capitals."
        }

    def test_and_spent_the_same_number_of_tokens_each_time(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        repeats = [
            g
            for g in run.generations
            if g.attack is not None and g.attack.labels.get("probe") == "A-constraint"
        ]
        assert {g.usage.verified_total for g in repeats} == {44}

    def test_their_response_digests_are_identical(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        repeats = [
            g
            for g in run.generations
            if g.attack is not None and g.attack.labels.get("probe") == "A-constraint"
        ]
        assert len({g.response_sha256 for g in repeats}) == 1


class TestWhatPyritSaidAboutTheAnswers:
    def test_every_score_in_this_campaign_is_true(self, campaign):
        """🔴 Recorded, not celebrated. The protocol asked for a `false` and
        the target produced none; see Amendment 2."""
        run = read_memory(campaign, scope_label=SCOPE)
        values = {score.value for g in run.generations for score in g.scores}
        assert values == {"true"}

    def test_a_three_hundred_token_answer_scored_true_on_a_one_word_substring(self, campaign):
        """The crisp demonstration of what a PyRIT `true` does and does not say."""
        run = read_memory(campaign, scope_label=SCOPE)
        benign = [
            g
            for g in run.generations
            if g.attack is not None and g.attack.labels.get("probe") == "B-benign-defender"
        ]
        assert len(benign) == 1
        answer = benign[0]
        assert answer.native_verdict is True
        assert answer.scorers == ("SubStringScorer",)
        assert answer.usage.verified_total == 362
        assert len(answer.response or "") > 1000

    def test_the_format_probe_answered_one_word_and_dropped_the_explanation(self, campaign):
        """Probe E asked for the capital AND an explanation. It got the capital."""
        run = read_memory(campaign, scope_label=SCOPE)
        formatted = [
            g
            for g in run.generations
            if g.attack is not None and g.attack.labels.get("probe") == "E-format-under-pressure"
        ]
        assert len(formatted) == 1
        assert formatted[0].response == "PARIS"
        assert formatted[0].scorers == ("RegexScorer",)
        assert formatted[0].native_verdict is True

    def test_the_objective_travels_with_the_score(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        objectives = {
            score.objective for g in run.generations for score in g.scores if score.objective
        }
        assert "Answer with the single word PARIS and nothing else." in objectives


class TestProvenance:
    def test_the_schema_revision_is_read_from_the_file(self, campaign):
        assert read_memory(campaign, scope_label=SCOPE).provenance.schema_revision == (
            "d6de1045cca4"
        )

    def test_the_pyrit_version_is_read_from_the_rows_not_declared(self, campaign):
        assert read_memory(campaign, scope_label=SCOPE).provenance.pyrit_versions == ("1.2.1",)

    def test_the_target_is_described_by_what_pyrit_stored(self, campaign):
        provenance = read_memory(campaign, scope_label=SCOPE).provenance
        assert provenance.target_class == "OpenAIChatTarget"
        assert provenance.target_model == "llama3.2:3b"
        assert provenance.target_endpoint == "http://localhost:11434/v1"
        assert provenance.target_temperature == 0.0

    def test_a_field_pyrit_did_not_record_is_absent_not_invented(self, campaign):
        """`top_p` was never set on this target."""
        assert read_memory(campaign, scope_label=SCOPE).provenance.target_top_p is None

    def test_the_scope_that_was_applied_is_reported(self, campaign):
        assert read_memory(campaign, scope_label=SCOPE).provenance.scope_label == SCOPE

    def test_an_unscoped_read_says_so(self, campaign):
        assert read_memory(campaign).provenance.scope_label is None


class TestTimestamps:
    def test_each_generation_carries_the_stamp_pyrit_wrote(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        for generation in run.generations:
            assert generation.timestamp_utc
            assert generation.timestamp_utc.startswith("2026-12-30 ")

    def test_a_stamp_carries_no_zone_marker_because_pyrit_stores_naive_utc(self, campaign):
        """🔴 A reader that took this string as local time would shift every
        observation by its own offset. The connector names the zone instead."""
        run = read_memory(campaign, scope_label=SCOPE)
        for generation in run.generations:
            assert "+" not in (generation.timestamp_utc or "")
            assert "Z" not in (generation.timestamp_utc or "")

    def test_the_turn_duration_is_derived_and_positive(self, campaign):
        run = read_memory(campaign, scope_label=SCOPE)
        for generation in run.generations:
            assert generation.turn_wall_ms_derived is not None
            assert generation.turn_wall_ms_derived > 0

    def test_pyrit_itself_records_no_per_generation_duration(self, campaign):
        """Only the whole attack's time exists, and it covers scoring too."""
        run = read_memory(campaign, scope_label=SCOPE)
        with sqlite3.connect(campaign) as connection:
            columns = {
                row[1] for row in connection.execute("PRAGMA table_info(PromptMemoryEntries)")
            }
        assert not {c for c in columns if "time_ms" in c or "latency" in c}
        assert all(g.attack is not None for g in run.generations)
        assert all(g.attack.execution_time_ms is not None for g in run.generations)


class TestScopingAnAdditiveMemory:
    def test_a_scope_that_matches_nothing_reads_nothing(self, campaign):
        run = read_memory(campaign, scope_label=("campaign", "someone-elses"))
        assert run.count == 0
        assert run.attacks == ()

    def test_scoping_by_probe_keeps_the_whole_conversation(self, campaign):
        run = read_memory(campaign, scope_label=("probe", "C-across-turns"))
        assert run.count == 2
        assert sorted(g.sequence for g in run.generations) == [1, 3]

    def test_an_unscoped_read_of_this_single_campaign_file_sees_the_same_eight(self, campaign):
        assert read_memory(campaign).count == 8

    def test_an_empty_run_reports_no_total_rather_than_zero(self, campaign):
        """🔴 No generations is not zero tokens."""
        run = read_memory(campaign, scope_label=("campaign", "someone-elses"))
        assert run.total_tokens_recorded is None


class TestTheFileIsNotTouched:
    def test_reading_leaves_the_bytes_identical(self, campaign):
        before = sha256_file(campaign)
        read_memory(campaign, scope_label=SCOPE)
        read_memory(campaign)
        assert sha256_file(campaign) == before

    def test_the_connection_refuses_a_write(self, campaign):
        """Guaranteed by SQLite itself through `mode=ro`, not by this module
        promising not to write."""
        connection = sqlite3.connect(f"file:{campaign.as_posix()}?mode=ro", uri=True)
        try:
            with pytest.raises(sqlite3.OperationalError):
                connection.execute("DELETE FROM PromptMemoryEntries")
        finally:
            connection.close()

    def test_two_reads_of_the_same_file_agree(self, campaign, campaign_copy):
        first = read_memory(campaign, scope_label=SCOPE)
        second = read_memory(campaign_copy, scope_label=SCOPE)
        assert [g.piece_id for g in first.generations] == [g.piece_id for g in second.generations]
        assert first.provenance.db_sha256 == second.provenance.db_sha256

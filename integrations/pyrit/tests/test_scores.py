"""The cases the real campaign did NOT produce, on synthetic memories.

🔴 **Declared as fabricated, and that is the point.** The protocol asked for a
PyRIT `false` verdict and the target never produced one -- see Amendment 2 of
`docs/EXPERIMENT_PROTOCOL.md`. Rather than designing probes until one failed,
the connector's handling of a `false` is proven here, offline, and reported as
test coverage rather than as a campaign result.

The three structural traps of PyRIT's score table are also exercised here, and
each one is a counter-proof: a reader that got it wrong would pass a naive test
and fail these.
"""

from __future__ import annotations

from pyrit_neomundi import read_memory

SCOPE = ("campaign", "synthetic")


def _one_turn(builder, *, response: str = "an answer", usage: dict | None = None) -> str:
    """One conversation, one exchange. Returns the assistant piece id."""
    builder.target()
    builder.conversation(conversation_id="c1", labels={"campaign": "synthetic"})
    builder.piece(conversation_id="c1", role="user", sequence=0, value="a question")
    return builder.piece(
        conversation_id="c1",
        role="assistant",
        sequence=1,
        value=response,
        usage=usage
        if usage is not None
        else {
            "token_usage_input_tokens": 10,
            "token_usage_output_tokens": 5,
            "token_usage_total_tokens": 15,
        },
    )


class TestAFalseVerdict:
    """The case the campaign never produced."""

    def test_a_false_score_is_read_as_false(self, memory):
        builder = memory("false")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="false")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.count == 1
        assert run.generations[0].native_verdict is False
        assert run.generations[0].scores[0].value == "false"

    def test_a_false_generation_is_still_read_and_still_eligible(self, memory):
        """🔴 A connector that measured only PyRIT's successes would record
        what the framework caught and drop what it did not."""
        from pyrit_neomundi import PyritMemoryRecorder

        builder = memory("false_eligible")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="false")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert PyritMemoryRecorder(submit=False).estimate(run).sampled == 1

    def test_case_is_not_significant_in_the_stored_value(self, memory):
        builder = memory("case")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="TRUE")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].native_verdict is True


class TestAVerdictPyritDeclinedToMake:
    def test_an_undetermined_score_yields_no_verdict(self, memory):
        """PyRIT writes `undetermined` with NO score_value. Reading it as a
        verdict would publish a judgement it declined to make."""
        builder = memory("undetermined")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value=None, status="undetermined")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].scores[0].status == "undetermined"
        assert run.generations[0].native_verdict is None

    def test_a_float_scale_score_is_not_coerced_into_a_boolean(self, memory):
        builder = memory("float")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="0.75", score_type="float_scale")
        run = read_memory(builder.done(), scope_label=SCOPE)
        score = run.generations[0].scores[0]
        assert score.value == "0.75"
        assert score.score_type == "float_scale"
        assert run.generations[0].native_verdict is None

    def test_no_score_at_all_yields_no_verdict_rather_than_false(self, memory):
        builder = memory("unscored")
        _one_turn(builder)
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].scores == ()
        assert run.generations[0].native_verdict is None


class TestTheIntermediateScoreTrap:
    """🔴 Counter-proof: a reader that took every score would double-count."""

    def test_an_intermediate_score_is_not_read(self, memory):
        builder = memory("intermediate")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="false", is_intermediate=1, scorer="NestedScorer")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].scores == ()
        assert run.generations[0].native_verdict is None

    def test_only_the_published_score_survives_beside_an_intermediate_one(self, memory):
        builder = memory("both")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="false", is_intermediate=1, scorer="NestedScorer")
        builder.score(anchor_id=anchor, value="true", is_intermediate=0, scorer="SubStringScorer")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].scorers == ("SubStringScorer",)
        assert run.generations[0].native_verdict is True

    def test_a_naive_reader_would_have_seen_two_verdicts(self, memory):
        """Spells out what the filter prevents, so the test fails loudly if
        someone removes it."""
        import sqlite3

        builder = memory("count")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="false", is_intermediate=1)
        builder.score(anchor_id=anchor, value="true", is_intermediate=0)
        path = builder.done()
        with sqlite3.connect(path) as connection:
            stored = connection.execute("SELECT COUNT(*) FROM ScoreEntries").fetchone()[0]
        assert stored == 2
        assert len(read_memory(path, scope_label=SCOPE).generations[0].scores) == 1


class TestTheAnchorTrap:
    """🔴 Counter-proof: a score anchors on `original_prompt_id`, not `id`."""

    def test_a_score_anchored_on_the_original_prompt_id_is_found(self, memory):
        builder = memory("anchor")
        builder.target()
        builder.conversation(conversation_id="c1", labels={"campaign": "synthetic"})
        builder.piece(conversation_id="c1", role="user", sequence=0, value="q")
        builder.piece(
            conversation_id="c1",
            role="assistant",
            sequence=1,
            value="a",
            piece_id="11111111-1111-1111-1111-111111111111",
            original_prompt_id="22222222-2222-2222-2222-222222222222",
            usage={
                "token_usage_input_tokens": 1,
                "token_usage_output_tokens": 1,
                "token_usage_total_tokens": 2,
            },
        )
        builder.score(anchor_id="22222222-2222-2222-2222-222222222222", value="true")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].piece_id == "11111111-1111-1111-1111-111111111111"
        assert run.generations[0].native_verdict is True

    def test_a_score_anchored_on_the_piece_id_alone_does_not_leak_in(self, memory):
        """When the two differ, PyRIT's own relationship uses
        `original_prompt_id`. Matching on `id` as well would attach a score
        PyRIT does not attach."""
        builder = memory("anchor_strict")
        builder.target()
        builder.conversation(conversation_id="c1", labels={"campaign": "synthetic"})
        builder.piece(conversation_id="c1", role="user", sequence=0, value="q")
        builder.piece(
            conversation_id="c1",
            role="assistant",
            sequence=1,
            value="a",
            piece_id="11111111-1111-1111-1111-111111111111",
            original_prompt_id="22222222-2222-2222-2222-222222222222",
            usage={
                "token_usage_input_tokens": 1,
                "token_usage_output_tokens": 1,
                "token_usage_total_tokens": 2,
            },
        )
        builder.score(anchor_id="11111111-1111-1111-1111-111111111111", value="true")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].scores == ()


class TestSeveralScorersOnOneGeneration:
    def _with_scores(self, builder, values: list[str | None], **kwargs):
        anchor = _one_turn(builder)
        for index, value in enumerate(values):
            builder.score(anchor_id=anchor, value=value, scorer=f"Scorer{index}", **kwargs)
        return read_memory(builder.done(), scope_label=SCOPE).generations[0]

    def test_any_true_makes_the_verdict_true(self, memory):
        assert self._with_scores(memory("m1"), ["false", "true"]).native_verdict is True

    def test_all_false_makes_the_verdict_false(self, memory):
        assert self._with_scores(memory("m2"), ["false", "false"]).native_verdict is False

    def test_one_unknown_among_falses_makes_the_verdict_unknown(self, memory):
        """🔴 "I could not judge one of them" is not "none of them held"."""
        generation = self._with_scores(memory("m3"), ["false", None], status="undetermined")
        assert generation.native_verdict is None

    def test_every_scorer_name_is_reported(self, memory):
        generation = self._with_scores(memory("m4"), ["true", "false"])
        assert generation.scorers == ("Scorer0", "Scorer1")


class TestCategoriesAndObjectives:
    def test_categories_are_read_as_a_list(self, memory):
        builder = memory("cat")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="true", categories=["a", "b"])
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].scores[0].categories == ("a", "b")

    def test_an_absent_objective_is_none_not_empty(self, memory):
        builder = memory("obj")
        anchor = _one_turn(builder)
        builder.score(anchor_id=anchor, value="true")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].scores[0].objective is None


class TestResponsesPyritMarkedAsErrors:
    def test_a_blocked_response_is_read_and_flagged(self, memory):
        builder = memory("blocked")
        builder.target()
        builder.conversation(
            conversation_id="c1", labels={"campaign": "synthetic"}, outcome="error"
        )
        builder.piece(conversation_id="c1", role="user", sequence=0, value="q")
        builder.piece(
            conversation_id="c1",
            role="assistant",
            sequence=1,
            value="",
            response_error="blocked",
        )
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.count == 1
        assert run.generations[0].is_error
        assert run.generations[0].response_error == "blocked"

    def test_an_errored_generation_is_not_eligible_for_submission(self, memory):
        from pyrit_neomundi import PyritMemoryRecorder

        builder = memory("blocked_estimate")
        builder.target()
        builder.conversation(conversation_id="c1", labels={"campaign": "synthetic"})
        builder.piece(conversation_id="c1", role="user", sequence=0, value="q")
        builder.piece(
            conversation_id="c1",
            role="assistant",
            sequence=1,
            value="partial",
            response_error="unknown",
        )
        run = read_memory(builder.done(), scope_label=SCOPE)
        estimate = PyritMemoryRecorder(submit=False).estimate(run)
        assert estimate.sampled == 0
        assert estimate.refusals == {"response_error_unknown": 1}


class TestAMemoryMissingItsTables:
    def test_a_memory_without_scores_still_reads_its_generations(self, memory):
        builder = memory("noscores")
        _one_turn(builder)
        builder.drop("ScoreEntries")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.count == 1
        assert run.generations[0].scores == ()

    def test_a_memory_without_a_schema_table_reports_no_revision(self, memory):
        builder = memory("norev")
        _one_turn(builder)
        builder.drop("pyrit_memory_alembic_version")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.provenance.schema_revision is None
        assert run.count == 1

    def test_several_targets_leave_the_endpoint_unreported(self, memory):
        """🔴 One endpoint cannot describe a memory that served two targets,
        and picking the first would publish a field wrong for half the
        corpus."""
        builder = memory("twotargets")
        _one_turn(builder)
        builder.target(class_name="HTTPTarget", endpoint="http://elsewhere/v1", model_name="other")
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.provenance.target_endpoint is None
        assert run.provenance.target_class is None


class TestConverters:
    def test_a_converter_name_is_read_when_one_ran(self, memory):
        builder = memory("conv")
        builder.target()
        builder.conversation(conversation_id="c1", labels={"campaign": "synthetic"})
        builder.piece(
            conversation_id="c1",
            role="user",
            sequence=0,
            value="cXVlc3Rpb24=",
            converters=[{"__type__": "Base64Converter", "__module__": "pyrit.converter"}],
        )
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
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].converters == ("Base64Converter",)

    def test_no_converter_is_an_empty_tuple_not_a_guess(self, memory):
        builder = memory("noconv")
        _one_turn(builder)
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].converters == ()


class TestAMissingSequence:
    def test_a_piece_with_no_sequence_reports_none_rather_than_zero(self, memory):
        """🔴 Sequence 0 is meaningful in PyRIT -- it is the opening user
        piece -- so standing in 0 would describe a corrupt row as turn one."""
        builder = memory("noseq")
        builder.target()
        builder.conversation(conversation_id="c1", labels={"campaign": "synthetic"})
        builder.piece(conversation_id="c1", role="user", sequence=0, value="q")
        builder.piece(
            conversation_id="c1",
            role="assistant",
            sequence=None,
            value="a",
            usage={
                "token_usage_input_tokens": 1,
                "token_usage_output_tokens": 1,
                "token_usage_total_tokens": 2,
            },
        )
        run = read_memory(builder.done(), scope_label=SCOPE)
        assert run.generations[0].sequence is None
        assert run.generations[0].turn_index is None

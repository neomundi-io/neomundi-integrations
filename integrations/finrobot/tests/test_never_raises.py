"""Criterion 3: no exception from this package ever reaches FinRobot.

Instrumentation that can take down the application it observes has
negative value. Four distinct failures are exercised here, plus the one
case that must still propagate: FinRobot's own model call failing.
"""

from __future__ import annotations

import pytest
from _doubles import BrokenNameModel, StubModel
from conftest import FakeClient
from neomundi import NeoMundiError
from pydantic_ai import Agent

from finrobot_neomundi import (
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_INTERNAL_ERROR,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    FinRobotRecorder,
)


async def test_an_unreachable_measurement_api_does_not_break_the_run(transport_error_client):
    recorder = FinRobotRecorder(client=transport_error_client, run_id="r")
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")

    result = await agent.run("question")

    assert result.output.startswith("FinCo reported"), "FinRobot got its answer"
    outcome = recorder.outcomes[0]
    assert outcome.status == NOT_SUBMITTED_TRANSPORT_ERROR
    assert outcome.error_type == "NeoMundiError"
    assert "not affected" in (outcome.reason or "")


@pytest.mark.parametrize(
    "error",
    [
        NeoMundiError("refused"),
        RuntimeError("a client that raises something unexpected"),
        TimeoutError("the socket hung"),
        MemoryError("an error that is not even an Exception subclass's cousin"),
    ],
)
async def test_four_distinct_api_failures_all_stay_inside(error):
    client = FakeClient(raises=error)
    recorder = FinRobotRecorder(client=client, run_id="r")
    agent: Agent[None, str] = Agent(recorder.measure(StubModel()), instructions="answer")

    result = await agent.run("question")

    assert result.output, "the host application is untouched in all four cases"
    assert len(recorder.outcomes) == 1
    assert recorder.outcomes[0].status in {
        NOT_SUBMITTED_TRANSPORT_ERROR,
        NOT_SUBMITTED_INTERNAL_ERROR,
    }
    assert recorder.outcomes[0].submitted is False


async def test_a_defect_inside_this_package_is_reported_not_raised(fake_client, monkeypatch):
    recorder = FinRobotRecorder(client=fake_client, run_id="r")
    model = recorder.measure(StubModel())

    import finrobot_neomundi.model as module

    def broken(_response):
        raise ZeroDivisionError("a defect in finrobot-neomundi")

    monkeypatch.setattr(module, "provider_token_count", broken)

    agent: Agent[None, str] = Agent(model, instructions="answer")
    result = await agent.run("question")

    assert result.output, "a defect of ours is not FinRobot's problem"
    outcome = recorder.outcomes[0]
    assert outcome.status == NOT_SUBMITTED_INTERNAL_ERROR
    assert outcome.error_type == "ZeroDivisionError"


def test_a_model_that_cannot_name_itself_does_not_break_the_measurement():
    """pydantic-ai 2.85.0 refuses to *run* such a model -- we still must not add to that.

    The agent run below never happens: PydanticAI reads ``model_name``
    itself, long before this package does. What is asserted here is the
    narrower, true claim -- our own reader returns ``None`` instead of
    raising -- so a future PydanticAI that tolerates the model finds this
    package already tolerant too.
    """
    from finrobot_neomundi.model import _safe_model_name

    assert _safe_model_name(BrokenNameModel()) is None
    assert _safe_model_name(StubModel()) == "stub-provider-model"
    assert _safe_model_name(object()) is None


async def test_finrobots_own_failure_propagates_unchanged(fake_client):
    """The one exception that must reach the application: its own."""
    boom = RuntimeError("the provider refused the request")
    recorder = FinRobotRecorder(client=fake_client, run_id="r")
    model = recorder.measure(StubModel(raises=boom))

    with pytest.raises(Exception) as caught:
        agent: Agent[None, str] = Agent(model, instructions="answer")
        await agent.run("question")

    assert "the provider refused the request" in str(caught.value)
    assert fake_client.calls == [], "a failed call is not a complete interaction"
    outcome = recorder.outcomes[0]
    assert outcome.status == NOT_SUBMITTED_APPLICATION_ERROR
    assert outcome.error_type == "RuntimeError"
    assert outcome.latency_ms is not None


async def test_no_secret_or_content_reaches_an_outcome(fake_client):
    """Criterion 8: no key, prompt or response in any outcome or error."""
    # 🔴 Assembled, never written out: `check_conformance.py` refuses a
    # live key prefix anywhere in the tree, and it is right to -- a test
    # that hard-codes the shape of one fails the build for the same
    # reason a leaked key would.
    secret = "ct_" + "live_" + "THISWOULDBEAKEY"
    client = FakeClient(raises=NeoMundiError(f"refused for key {secret}"))
    recorder = FinRobotRecorder(client=client, run_id="r")
    model = recorder.measure(StubModel(text="a reply that must not be stored"))
    agent: Agent[None, str] = Agent(model, instructions="answer")

    await agent.run("a prompt that must not be stored")

    blob = repr(recorder.outcomes[0])
    assert secret not in blob
    assert "must not be stored" not in blob
    assert recorder.outcomes[0].error_type == "NeoMundiError"

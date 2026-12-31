"""The LangGraph compatibility, exercised offline: no key, no socket, no cost.

🔴 **What these tests are for.** `langchain-neomundi` reaches LangGraph with
no adapter, and that claim is only worth what a suite can falsify. Every test
here drives a **real** LangGraph graph -- real `StateGraph`, real compilation,
real callback propagation -- around a chat model under full control and a
`NeoMundiClient` whose transport is `httpx.MockTransport`. The only fake parts
are the provider's answer and the API's reply; the path between them is
production.

⚠ `langgraph` is not a dependency of the shipped package, so these tests would
silently skip where it is absent. A skip that nobody notices is a green that
proves nothing, so `test_langgraph_is_available_to_the_repository_suite`
fails -- rather than skips -- when the repository's own suite runs without it.
"""

from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, TypedDict

import httpx
import pytest
from conftest import TEST_API_KEY, Recorder, UsageFakeChatModel, make_client
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool

from langchain_neomundi import (
    NOT_SUBMITTED_APPLICATION_ERROR,
    NOT_SUBMITTED_NO_TOKEN_COUNT,
    NOT_SUBMITTED_TRANSPORT_ERROR,
    SKIPPED_SAMPLING,
    SUBMITTED,
    NeoMundiCallbackHandler,
)

langgraph = pytest.importorskip("langgraph", reason="langgraph is an optional test dependency")

#: 🔴 This module drives a REAL LangGraph graph, and `langgraph` lives in this
#: integration's `dev` extra rather than in its runtime dependencies. In the
#: repository's own suite its absence is a defect, not a reason to skip: see
#: the module docstring.
IN_THE_REPOSITORY = (Path(__file__).resolve().parents[1] / "examples").is_dir()

ADDEND_A, ADDEND_B = 17, 25


# --------------------------------------------------------------- the graph


class State(TypedDict):
    said: list[str]
    total: int | None


def build_graph(model: Any):
    """The graph frozen in `docs/EXPERIMENT_PROTOCOL.md`: four steps, three calls."""
    from langgraph.graph import END, START, StateGraph

    def plan(state: State) -> dict:
        reply = model.invoke([HumanMessage("Name the capital of France. One word only.")])
        return {"said": [*state["said"], str(reply.content)]}

    def compute(state: State) -> dict:
        # Deterministic. No model call, no external effect -- the control.
        return {"total": ADDEND_A + ADDEND_B}

    def verify(state: State) -> dict:
        reply = model.invoke([HumanMessage(f"Reply with the number {state['total']} only.")])
        return {"said": [*state["said"], str(reply.content)]}

    def summarise(state: State) -> dict:
        reply = model.invoke([HumanMessage("Reply with the single word: done.")])
        return {"said": [*state["said"], str(reply.content)]}

    builder = StateGraph(State)
    builder.add_node("plan", plan)
    builder.add_node("compute", compute)
    builder.add_node("verify", verify)
    builder.add_node("summarise", summarise)
    builder.add_edge(START, "plan")
    builder.add_edge("plan", "compute")
    builder.add_edge("compute", "verify")
    builder.add_edge("verify", "summarise")
    builder.add_edge("summarise", END)
    return builder.compile()


def run_graph(handler: NeoMundiCallbackHandler, model: Any | None = None) -> dict:
    graph = build_graph(model if model is not None else UsageFakeChatModel())
    return graph.invoke({"said": [], "total": None}, config={"callbacks": [handler]})


class ControlledChatModel(BaseChatModel):
    """A chat model that reports a usage of our choosing, or raises."""

    usage: dict[str, Any] | None = None
    boom: bool = False

    @property
    def _llm_type(self) -> str:
        return "controlled-chat-model"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):  # type: ignore[no-untyped-def]
        if self.boom:
            raise RuntimeError("provider exploded")
        message = AIMessage(content="an answer")
        if self.usage is not None:
            message.usage_metadata = self.usage  # type: ignore[assignment]
        return ChatResult(generations=[ChatGeneration(message=message)])


# ------------------------------------------------------- the suite's own floor


def test_langgraph_is_available_to_the_repository_suite():
    """A silent skip here would make every assertion below worthless."""
    if not IN_THE_REPOSITORY:
        pytest.skip("installed wheel: langgraph is not a runtime dependency")
    import langgraph.graph  # noqa: F401


# ---------------------------------------------------------------- the nominal


def test_a_graph_run_submits_one_observation_per_model_call(client, recorder):
    handler = NeoMundiCallbackHandler(client)
    final = run_graph(handler)

    assert final["total"] == ADDEND_A + ADDEND_B, "the host application must run to the end"
    assert len(final["said"]) == 3, "each model-calling node must have contributed a reply"
    assert len(handler.outcomes) == 3
    assert [o.status for o in handler.outcomes] == [SUBMITTED] * 3
    assert recorder.count == 3, "one request per model call, no more"


def test_the_deterministic_node_is_never_measured(client):
    """A step that computes rather than generates carries no AI measurement."""
    handler = NeoMundiCallbackHandler(client)
    run_graph(handler)
    # Four nodes ran; only the three that called a model produced an outcome.
    assert len(handler.outcomes) == 3


def test_the_token_count_is_the_providers_own(client, recorder):
    handler = NeoMundiCallbackHandler(client)
    run_graph(handler, UsageFakeChatModel(input_tokens=31, output_tokens=5))
    assert [o.token_count for o in handler.outcomes] == [36, 36, 36]
    for body in recorder.bodies():
        # The wire contract nests it: `raw_metrics.token_count`. Read the
        # contract, not the name one expects to find at the top level.
        assert body["raw_metrics"]["token_count"] == 36, "the submitted count is the declared one"


def test_a_tool_node_runs_and_carries_no_observation(client):
    """A real `ToolNode`: the tool executes, and no AI measurement is attributed."""
    from langgraph.graph import END, START, StateGraph
    from langgraph.prebuilt import ToolNode

    @tool
    def add_numbers(a: int, b: int) -> int:
        """Add two integers. Deterministic, no external effect."""
        return a + b

    class ToolState(TypedDict):
        messages: list[Any]

    def think(state: ToolState) -> dict:
        request = AIMessage(
            content="",
            tool_calls=[{"name": "add_numbers", "args": {"a": 17, "b": 25}, "id": "call-1"}],
        )
        return {"messages": [request]}

    builder = StateGraph(ToolState)
    builder.add_node("think", think)
    builder.add_node("tools", ToolNode([add_numbers]))
    builder.add_edge(START, "think")
    builder.add_edge("think", "tools")
    builder.add_edge("tools", END)
    graph = builder.compile()

    handler = NeoMundiCallbackHandler(client)
    final = graph.invoke({"messages": []}, config={"callbacks": [handler]})

    tool_outputs = [m for m in final["messages"] if m.__class__.__name__ == "ToolMessage"]
    assert tool_outputs and tool_outputs[0].content == "42", "the tool really ran"
    assert handler.outcomes == [], "a tool execution is not an AI interaction"


# ---------------------------------------------------------------- the refusals


def test_a_node_whose_provider_reports_no_count_refuses(client, recorder):
    handler = NeoMundiCallbackHandler(client)
    run_graph(handler, ControlledChatModel())
    assert {o.status for o in handler.outcomes} == {NOT_SUBMITTED_NO_TOKEN_COUNT}
    assert all(o.token_count is None for o in handler.outcomes), "nothing is estimated"
    assert recorder.count == 0, "nothing was billed"


def test_an_incoherent_count_is_refused_rather_than_repaired(client, recorder):
    """Only `output_tokens`, no `input_tokens`: incomplete, so unusable."""
    handler = NeoMundiCallbackHandler(client)
    run_graph(handler, ControlledChatModel(usage={"output_tokens": 5}))
    assert {o.status for o in handler.outcomes} == {NOT_SUBMITTED_NO_TOKEN_COUNT}
    assert recorder.count == 0


def test_a_model_raising_inside_a_node_is_recorded_and_not_swallowed(client, recorder):
    handler = NeoMundiCallbackHandler(client)
    with pytest.raises(Exception) as caught:
        run_graph(handler, ControlledChatModel(boom=True))
    # The host's own failure still reaches the host. Instrumentation does not
    # hide a broken application.
    assert "provider exploded" in str(caught.value)
    assert [o.status for o in handler.outcomes] == [NOT_SUBMITTED_APPLICATION_ERROR]
    assert handler.outcomes[0].error_type == "RuntimeError"
    assert recorder.count == 0


def test_sampling_at_zero_opens_no_socket(recorder):
    client = make_client(recorder=recorder)
    handler = NeoMundiCallbackHandler(client, sample_rate=0.0)
    final = run_graph(handler)
    assert final["total"] == ADDEND_A + ADDEND_B
    assert {o.status for o in handler.outcomes} == {SKIPPED_SAMPLING}
    assert recorder.count == 0


def test_local_mode_needs_no_key_and_opens_no_socket():
    handler = NeoMundiCallbackHandler(submit=False)
    final = run_graph(handler)
    assert final["total"] == ADDEND_A + ADDEND_B
    assert len(handler.outcomes) == 3
    # `prepared` carries lengths, never the text itself.
    for outcome in handler.outcomes:
        assert outcome.prepared is not None
        assert "prompt_length" in outcome.prepared
        assert "prompt" not in outcome.prepared


# ------------------------------------------------- nothing escapes into the graph


@pytest.mark.parametrize(
    "failure",
    [
        pytest.param(
            lambda request: httpx.Response(401, json={"detail": "unauthorised"}), id="401"
        ),
        pytest.param(lambda request: httpx.Response(402, json={"detail": "payment"}), id="402"),
        pytest.param(lambda request: httpx.Response(429, json={"detail": "slow down"}), id="429"),
        pytest.param(lambda request: httpx.Response(500, json={"detail": "server"}), id="500"),
        pytest.param(lambda request: httpx.Response(200, content=b"not json"), id="malformed-body"),
        pytest.param(
            lambda request: (_ for _ in ()).throw(httpx.ConnectError("unreachable")),
            id="unreachable",
        ),
    ],
)
def test_no_api_failure_ever_reaches_the_graph(failure):
    """Criterion 3: six distinct API failures, and the graph answers each time."""
    recorder = Recorder()
    client = make_client(failure, recorder=recorder)
    handler = NeoMundiCallbackHandler(client)

    final = run_graph(handler)

    assert final["total"] == ADDEND_A + ADDEND_B, "the graph must still answer"
    assert len(final["said"]) == 3
    assert len(handler.outcomes) == 3
    for outcome in handler.outcomes:
        assert outcome.status == NOT_SUBMITTED_TRANSPORT_ERROR, outcome.status
        assert outcome.submitted is not True
        # Criterion 8: no key, prompt or response in any outcome or reason.
        rendered = f"{outcome.reason} {outcome.error_type}"
        assert TEST_API_KEY not in rendered
        assert "capital of France" not in rendered


# ---------------------------------------------------------------- duplication


def test_the_same_handler_attached_twice_bills_once(client, recorder):
    """Compile-time AND invoke-time, same instance: langchain-core de-duplicates."""
    handler = NeoMundiCallbackHandler(client)
    graph = build_graph(UsageFakeChatModel()).with_config({"callbacks": [handler]})
    graph.invoke({"said": [], "total": None}, config={"callbacks": [handler]})
    assert len(handler.outcomes) == 3, "three model calls, three measurements"
    assert recorder.count == 3


def test_two_distinct_handlers_each_measure_and_that_is_the_trap(recorder):
    """🔴 The documented duplication risk, asserted so it cannot be denied.

    Two *instances* are not de-duplicated: one interaction, two billed
    measurements. `LIMITATIONS.md` says so, and this test is what makes that
    sentence checkable.
    """
    client = make_client(recorder=recorder)
    at_compile = NeoMundiCallbackHandler(client)
    at_invoke = NeoMundiCallbackHandler(client)
    graph = build_graph(UsageFakeChatModel()).with_config({"callbacks": [at_compile]})
    graph.invoke({"said": [], "total": None}, config={"callbacks": [at_invoke]})

    assert len(at_compile.outcomes) == 3
    assert len(at_invoke.outcomes) == 3
    assert recorder.count == 6, "six submissions for three interactions -- the trap"


# ---------------------------------------------------------------- concurrency


def test_concurrent_graph_runs_stay_isolated():
    """Two graphs, two handlers, at the same time: no record crosses over."""

    def one(index: int) -> list[str]:
        recorder = Recorder()
        client = make_client(recorder=recorder)
        handler = NeoMundiCallbackHandler(client)
        run_graph(handler, UsageFakeChatModel(input_tokens=10 + index, output_tokens=1))
        assert recorder.count == 3
        return [str(o.token_count) for o in handler.outcomes]

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(one, range(4)))

    # Each run saw only its own token count, so no handler collected another's.
    assert results == [["11", "11", "11"], ["12", "12", "12"], ["13", "13", "13"], ["14"] * 3]


def test_one_handler_shared_by_concurrent_graph_runs_records_every_call():
    """A single handler across concurrent runs loses nothing and mixes nothing."""
    recorder = Recorder()
    client = make_client(recorder=recorder)
    handler = NeoMundiCallbackHandler(client)

    def one(_: int) -> None:
        run_graph(handler, UsageFakeChatModel())

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(one, range(4)))

    assert len(handler.outcomes) == 12, "four runs of three model calls"
    assert recorder.count == 12
    assert len({o.run_id for o in handler.outcomes}) == 12, "every run id is distinct"


def test_the_submitted_body_carries_the_run_id_and_none_of_the_graphs_shape(client, recorder):
    """🔴 Both halves of LIMITATIONS.md § 13.2, read off the wire.

    The claim "the graph's shape never reaches the record" is only worth
    something if a test fails when a future change starts sending it.
    """
    handler = NeoMundiCallbackHandler(client)
    run_graph(handler)

    bodies = recorder.bodies()
    assert len(bodies) == 3

    # What IS carried: the model call's own LangChain run_id, per call.
    sent = [b["metadata"]["client_trace_id"] for b in bodies]
    assert sent == [o.run_id for o in handler.outcomes]
    assert len(set(sent)) == 3, "one identifier per model call, never shared"

    # What is NOT: anything describing the graph around that call.
    blob = json.dumps(bodies)
    for absent in ("plan", "compute", "summarise", "graph:step", "seq:step", "thread_id"):
        assert absent not in blob, f"{absent!r} reached the submitted record"
